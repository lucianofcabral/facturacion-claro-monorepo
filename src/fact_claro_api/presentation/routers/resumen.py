"""Rutas de resumen por línea: preview de las cobranzas de un cierre vigente.

El resumen se construye con el snapshot persistido de la planilla "general"
del cierre vigente del ciclo; no se consultan las tablas de consumos en vivo.
"""

from fastapi import APIRouter, Depends, Query

from fact_claro_api.application.use_cases.resumen import ResumenLineasCierreUseCase
from fact_claro_api.domain.dto.consultas import ResumenLineaPreview
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.resumen import CobranzaSnapshot
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(prefix="/ciclos/{ciclo_id}/resumen", tags=["resumen"])


def _codigos_seleccionados(cod_cobranzas: list[str] | None) -> list[str]:
    """Normaliza el selector: admite el parámetro repetido y/o separado por comas."""
    codigos: list[str] = []
    for valor in cod_cobranzas or []:
        codigos.extend(parte.strip() for parte in valor.split(",") if parte.strip())
    return codigos


@router.get("", response_model=ResumenLineaPreview)
def resumen_por_linea(
    ciclo_id: int,
    cod_cobranzas: list[str] | None = Query(None),
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> ResumenLineaPreview:
    """Resume por línea las cobranzas seleccionadas del cierre vigente del ciclo.

    `cod_cobranzas` se puede repetir (`?cod_cobranzas=COB_01&cod_cobranzas=COB_02`)
    o venir separado por comas (`?cod_cobranzas=COB_01,COB_02`). Sin el
    parámetro no se selecciona ninguna cobranza y `filas` vuelve vacío.
    """
    return ResumenLineasCierreUseCase(uow).execute(
        ciclo_id, _codigos_seleccionados(cod_cobranzas)
    )


@router.get("/cobranzas", response_model=list[CobranzaSnapshot])
def resumen_cobranzas(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> list[CobranzaSnapshot]:
    """Lista las cobranzas del snapshot "general" del cierre vigente, ordenadas
    por código, para el selector de la UI."""
    pares = ResumenLineasCierreUseCase(uow).get_cobranzas_snapshot(ciclo_id)
    return [
        CobranzaSnapshot(cod_cobranza=cod, cobranza=descripcion)
        for cod, descripcion in pares
    ]
