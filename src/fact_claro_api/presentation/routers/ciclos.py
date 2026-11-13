"""Rutas de ciclos: listado paginado con totales, ciclos con cierre activo e
importación del CSV (.gz) de un ciclo."""

import dataclasses

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from fact_claro_api.application.use_cases.ciclos import (
    ListarCiclosConCierreActivo,
    ListarCiclosConTotalesUseCase,
)
from fact_claro_api.application.use_cases.importar_ciclo import ImportarCicloUseCase
from fact_claro_api.domain.dto.consultas import CicloConCierre
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.ciclos import (
    ImportarCicloResponse,
    PaginaCiclos,
)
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


@router.post("/importar", response_model=ImportarCicloResponse)
async def importar_ciclo(
    archivo: UploadFile = File(...),
    forzar_reemplazo: bool = Query(False),
    uow: UnitOfWorkPort = Depends(get_uow),
    usuario: UsuarioEntity = Depends(get_current_user),
) -> ImportarCicloResponse:
    """Importa el CSV (.gz) de un ciclo.

    El ciclo sale de las fechas del archivo. Si el ciclo ya tiene datos, solo
    un admin con `forzar_reemplazo=true` puede reemplazarlos.
    """
    if forzar_reemplazo and usuario.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Solo administradores pueden reemplazar un ciclo",
        )
    bytes_archivo = await archivo.read()
    resultado = ImportarCicloUseCase(uow).execute(bytes_archivo, forzar_reemplazo)
    return ImportarCicloResponse(**dataclasses.asdict(resultado))
