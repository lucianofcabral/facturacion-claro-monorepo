"""Rutas de ciclos: listado paginado con totales y ciclos con cierre activo."""

from fastapi import APIRouter, Depends, Query

from fact_claro_api.application.use_cases.ciclos import (
    ListarCiclosConCierreActivo,
    ListarCiclosConTotalesUseCase,
)
from fact_claro_api.domain.dto.consultas import CicloConCierre
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.ciclos import PaginaCiclos
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(prefix="/ciclos", tags=["ciclos"])


@router.get("", response_model=PaginaCiclos)
def listar_ciclos(
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(12, ge=1, le=100),
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> PaginaCiclos:
    """Lista ciclos paginados con métricas de factura (documentos, líneas, cuotas, IVA)."""
    total, items = ListarCiclosConTotalesUseCase(uow, pagina, por_pagina).execute()
    return PaginaCiclos(total=total, items=items)


@router.get("/activos", response_model=list[CicloConCierre])
def listar_activos(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> list[CicloConCierre]:
    """Lista los ciclos con cierre vigente, ordenados del más reciente."""
    return ListarCiclosConCierreActivo(uow).execute()
