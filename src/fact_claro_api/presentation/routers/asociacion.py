"""Rutas de asociación manual de consumos con equipos.

Expone los use cases ya existentes (`ListarConsumosParaAsociar`,
`AsociarConsumosAEquipos`, `DesasociarConsumos`) y el listado de equipos en
formato resumen, para la pantalla de asociación de consumos con equipos.
"""

from typing import Literal

from fastapi import APIRouter, Depends, status

from fact_claro_api.application.use_cases.consumos import (
    AsociarConsumosAEquipos,
    DesasociarConsumos,
    ListarConsumosParaAsociar,
)
from fact_claro_api.application.use_cases.equipos import ListarEquiposResumenUseCase
from fact_claro_api.domain.dto.consultas import EquipoResumen, PaginaConsumos
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.asociacion import (
    AsociarConsumosRequest,
    DesasociarConsumosRequest,
)
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(prefix="/asociacion", tags=["asociacion"])


@router.get("/consumos", response_model=PaginaConsumos)
def listar_consumos(
    nro_linea: str | None = None,
    concepto: str | None = None,
    anio: int | None = None,
    mes: int | None = None,
    estado: Literal["sin_equipo", "con_equipo"] = "sin_equipo",
    page: int = 1,
    page_size: int = 20,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> PaginaConsumos:
    """Página de consumos para asociar/desasociar.

    ``estado="sin_equipo"`` (default) lista candidatos a asociar; con
    ``estado="con_equipo"`` lista los ya asociados (para desasociar).
    """
    return ListarConsumosParaAsociar(uow).execute_paginado(
        nro_linea_like=nro_linea,
        concepto_like=concepto,
        anio=anio,
        mes=mes,
        solo_equipo=estado == "con_equipo",
        page=page,
        page_size=page_size,
    )


@router.get("/equipos", response_model=list[EquipoResumen])
def listar_equipos_resumen(
    nro_linea: str | None = None,
    descripcion: str | None = None,
    aniomes_primera_cuota: int | None = None,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoResumen]:
    """Equipos en formato resumen (nro de línea, primera cuota y valores)."""
    return ListarEquiposResumenUseCase(uow).execute(
        nro_linea_like=nro_linea,
        descripcion_like=descripcion,
        aniomes_primera_cuota=aniomes_primera_cuota,
    )


@router.post("/asociar", status_code=status.HTTP_204_NO_CONTENT)
def asociar_consumos(
    body: AsociarConsumosRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> None:
    """Asocia varios consumos a un equipo (valida misma línea)."""
    AsociarConsumosAEquipos(uow).execute(body.consumo_ids, body.equipo_id)


@router.post("/desasociar", status_code=status.HTTP_204_NO_CONTENT)
def desasociar_consumos(
    body: DesasociarConsumosRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> None:
    """Desasocia varios consumos (equipo_id pasa a NULL)."""
    DesasociarConsumos(uow).execute(body.consumo_ids)
