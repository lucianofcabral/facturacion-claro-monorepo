"""Rutas de equipos: listado, alta y edición.

El core ya tenía los use cases de equipos (``application/use_cases/equipos.py``)
pero no estaban expuestos por HTTP. Lectura reutiliza ``EquipoEntity`` como
modelo de respuesta; POST recibe el DTO create del dominio (``EquipoCreate``),
PUT recibe ``EquipoUpdateRequest`` sin ``id`` y arma el ``EquipoEdit``.
"""

from fastapi import APIRouter, Depends, status

from fact_claro_api.application.use_cases.equipos import (
    AgregarCuotaEquipoUseCase,
    EditarCuotaEquipoUseCase,
    EditarEquipoUseCase,
    EliminarCuotaEquipoUseCase,
    GuardarCuotasEquipoUseCase,
    ListarCuotasEquipoUseCase,
    ListarEquiposUseCase,
    NuevoEquipoUseCase,
    RecalcularCuotasEquipoUseCase,
)
from fact_claro_api.domain.dto.consultas import EquipoCuotaDetalle
from fact_claro_api.domain.dto.create import (
    CuotaEquipoGuardarItemCreate,
    EquipoCreate,
)
from fact_claro_api.domain.dto.edit import CuotaEquipoEdit, EquipoEdit
from fact_claro_api.domain.entities import (
    CuotaEquipoEntity,
    EquipoEntity,
    UsuarioEntity,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.equipos import (
    CuotaEquipoCreateRequest,
    CuotaEquipoGuardarItem,
    CuotaEquipoUpdateRequest,
    EquipoUpdateRequest,
)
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


@router.get("/{id}/cuotas", response_model=list[EquipoCuotaDetalle])
def cuotas_equipo(
    id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoCuotaDetalle]:
    """Cuotas del equipo con su estado de pago (``pagada`` = ciclo cerrado)."""
    return ListarCuotasEquipoUseCase(uow).execute(id)


@router.post(
    "/{id}/cuotas",
    response_model=CuotaEquipoEntity,
    status_code=status.HTTP_201_CREATED,
)
def crear_cuota_equipo(
    id: int,
    cuota: CuotaEquipoCreateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> CuotaEquipoEntity:
    """Agrega una cuota al equipo; cobranza/condición se derivan del equipo."""
    return AgregarCuotaEquipoUseCase(uow).execute(
        equipo_id=id,
        ciclo_id=cuota.ciclo_id,
        monto_cuota_neto=cuota.monto_cuota_neto,
        monto_cuota_impuestos=cuota.monto_cuota_impuestos,
        monto_cuota_bruto=cuota.monto_cuota_bruto,
    )


@router.put("/{id}/cuotas", response_model=list[EquipoCuotaDetalle])
def guardar_cuotas_equipo(
    id: int,
    cuotas: list[CuotaEquipoGuardarItem],
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoCuotaDetalle]:
    """S9: reemplaza TODAS las cuotas no pagadas del equipo ("Guardar").

    Las pagadas quedan intactas y la lista se renumera 1..N por periodo, en
    una sola transacción.
    """
    return GuardarCuotasEquipoUseCase(uow).execute(
        id,
        [
            CuotaEquipoGuardarItemCreate(
                ciclo_id=cuota.ciclo_id,
                monto_cuota_neto=cuota.monto_cuota_neto,
                monto_cuota_impuestos=cuota.monto_cuota_impuestos,
                monto_cuota_bruto=cuota.monto_cuota_bruto,
            )
            for cuota in cuotas
        ],
    )


@router.post("/{id}/cuotas/recalcular", response_model=list[EquipoCuotaDetalle])
def recalcular_cuotas_equipo(
    id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoCuotaDetalle]:
    """Reparte el total del equipo entre las cuotas no pagadas (S8)."""
    return RecalcularCuotasEquipoUseCase(uow).execute(id)


@router.put("/{id}/cuotas/{ciclo_id}", response_model=CuotaEquipoEntity)
def editar_cuota_equipo(
    id: int,
    ciclo_id: int,
    cuota: CuotaEquipoUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> CuotaEquipoEntity:
    """Edita los montos de una cuota; el ``nro_cuota`` lo pinea el use case."""
    return EditarCuotaEquipoUseCase(uow).execute(
        CuotaEquipoEdit(
            equipo_id=id,
            ciclo_id=ciclo_id,
            nro_cuota=0,
            **cuota.model_dump(exclude_unset=True, exclude_none=True),
        )
    )


@router.delete("/{id}/cuotas/{ciclo_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_cuota_equipo(
    id: int,
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> None:
    """Elimina la cuota del equipo en ese ciclo (renumera 1..N)."""
    EliminarCuotaEquipoUseCase(uow).execute(id, ciclo_id)
