"""Rutas de equipos: listado, alta y edición.

El core ya tenía los use cases de equipos (``application/use_cases/equipos.py``)
pero no estaban expuestos por HTTP. Lectura reutiliza ``EquipoEntity`` como
modelo de respuesta; POST recibe el DTO create del dominio (``EquipoCreate``),
PUT recibe ``EquipoUpdateRequest`` sin ``id`` y arma el ``EquipoEdit``.
"""

from fastapi import APIRouter, Depends, status

from fact_claro_api.application.use_cases.equipos import (
    EditarEquipoUseCase,
    ListarEquiposUseCase,
    NuevoEquipoUseCase,
)
from fact_claro_api.domain.dto.create import EquipoCreate
from fact_claro_api.domain.dto.edit import EquipoEdit
from fact_claro_api.domain.entities import EquipoEntity, UsuarioEntity
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.equipos import EquipoUpdateRequest
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(prefix="/equipos", tags=["equipos"])


@router.get("", response_model=list[EquipoEntity])
def listar_equipos(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoEntity]:
    return ListarEquiposUseCase(uow).execute()


@router.post("", response_model=EquipoEntity, status_code=status.HTTP_201_CREATED)
def crear_equipo(
    equipo_nuevo: EquipoCreate,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> EquipoEntity:
    return NuevoEquipoUseCase(uow).execute(equipo_nuevo)


@router.put("/{id}", response_model=EquipoEntity)
def editar_equipo(
    id: int,
    cambio: EquipoUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> EquipoEntity:
    return EditarEquipoUseCase(uow).execute(
        EquipoEdit(id=id, **cambio.model_dump(exclude_unset=True))
    )
