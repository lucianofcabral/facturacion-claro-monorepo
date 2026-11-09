"""Rutas de catálogos (datos maestros) — solo lectura.

Un catálogo es una tabla de referencia (conceptos, planes, cobranzas, líneas).
Estos endpoints reutilizan las entidades de dominio como modelo de respuesta:
ya son Pydantic y no exponen secretos. La escritura (create/edit/delete) vendrá
en un paso siguiente con schemas de request propios.
"""

from fastapi import APIRouter, Depends

from fact_claro_api.application.use_cases.catalogos import (
    ListarCobranzasUseCase,
    ListarConceptosUseCase,
    ListarLineasUseCase,
    ListarPlanesUseCase,
)
from fact_claro_api.domain.entities import (
    CobranzaEntity,
    ConceptoEntity,
    LineaEntity,
    PlanEntity,
    UsuarioEntity,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(tags=["catalogos"])


@router.get("/conceptos", response_model=list[ConceptoEntity])
def listar_conceptos(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[ConceptoEntity]:
    return ListarConceptosUseCase(uow).execute()


@router.get("/planes", response_model=list[PlanEntity])
def listar_planes(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[PlanEntity]:
    return ListarPlanesUseCase(uow).execute()


@router.get("/cobranzas", response_model=list[CobranzaEntity])
def listar_cobranzas(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[CobranzaEntity]:
    return ListarCobranzasUseCase(uow).execute()


@router.get("/lineas", response_model=list[LineaEntity])
def listar_lineas(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[LineaEntity]:
    return ListarLineasUseCase(uow).execute()
