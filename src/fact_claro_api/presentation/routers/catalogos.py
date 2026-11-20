"""Rutas de catálogos (datos maestros): lectura y escritura.

Un catálogo es una tabla de referencia (conceptos, planes, cobranzas, líneas).
Los endpoints de lectura reutilizan las entidades de dominio como modelo de
respuesta: ya son Pydantic y no exponen secretos. La escritura reusa los use
cases de `application/`: POST recibe el DTO create del dominio (ya validado) y
devuelve 201 con la entidad creada, PUT recibe un `*UpdateRequest` sin `id`
(la ruta arma el `*Edit` con el id del path) y devuelve 200 con la entidad
actualizada, DELETE opera por clave de negocio y devuelve 204. Cobranza no
expone DELETE: su use case de eliminación no existe en este repo.
"""

from fastapi import APIRouter, Depends, Query, status

from fact_claro_api.application.use_cases.catalogos import (
    CrearConceptoUseCase,
    CrearLineaUseCase,
    CrearPlanUseCase,
    EditarConceptoUseCase,
    EditarLineaUseCase,
    EditarPlanUseCase,
    EliminarConceptoUseCase,
    EliminarLineaUseCase,
    EliminarPlanUseCase,
    ListarCobranzasUseCase,
    ListarConceptosUseCase,
    ListarLineasUseCase,
    ListarPlanesUseCase,
)
from fact_claro_api.application.use_cases.cobranzas import (
    CobranzaDetalleUseCase,
    CrearCobranzaUseCase,
    EditarCobranzaUseCase,
)
from fact_claro_api.application.use_cases.consumos import LineaConsumosUseCase
from fact_claro_api.domain.dto.consultas import (
    CobranzaCuotaDetalle,
    CobranzaLineaDetalle,
    ConsumoLineaDetalle,
    ConsumoLineaResumen,
    EquipoDetalle,
)
from fact_claro_api.domain.dto.create import (
    CobranzaCreate,
    ConceptoCreate,
    LineaCreate,
    PlanCreate,
)
from fact_claro_api.domain.dto.edit import (
    CobranzaEdit,
    ConceptoEdit,
    LineaEdit,
    PlanEdit,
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
from fact_claro_api.presentation.schemas.catalogos import (
    CobranzaUpdateRequest,
    ConceptoUpdateRequest,
    LineaUpdateRequest,
    PlanUpdateRequest,
)
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(tags=["catalogos"])


@router.get("/conceptos", response_model=list[ConceptoEntity])
def listar_conceptos(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[ConceptoEntity]:
    return ListarConceptosUseCase(uow).execute()


@router.post(
    "/conceptos", response_model=ConceptoEntity, status_code=status.HTTP_201_CREATED
)
def crear_concepto(
    concepto_nuevo: ConceptoCreate,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> ConceptoEntity:
    return CrearConceptoUseCase(uow).execute(concepto_nuevo)


@router.put("/conceptos/{id}", response_model=ConceptoEntity)
def editar_concepto(
    id: int,
    cambio: ConceptoUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> ConceptoEntity:
    return EditarConceptoUseCase(uow).execute(
        ConceptoEdit(id=id, **cambio.model_dump(exclude_unset=True))
    )


@router.delete("/conceptos/{id_concepto}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_concepto(
    id_concepto: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> None:
    EliminarConceptoUseCase(uow).execute(id_concepto)


@router.get("/planes", response_model=list[PlanEntity])
def listar_planes(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[PlanEntity]:
    return ListarPlanesUseCase(uow).execute()


@router.post(
    "/planes", response_model=PlanEntity, status_code=status.HTTP_201_CREATED
)
def crear_plan(
    plan_nuevo: PlanCreate,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> PlanEntity:
    return CrearPlanUseCase(uow).execute(plan_nuevo)


@router.put("/planes/{id}", response_model=PlanEntity)
def editar_plan(
    id: int,
    cambio: PlanUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> PlanEntity:
    return EditarPlanUseCase(uow).execute(
        PlanEdit(id=id, **cambio.model_dump(exclude_unset=True))
    )


@router.delete("/planes/{id_plan}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_plan(
    id_plan: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> None:
    EliminarPlanUseCase(uow).execute(id_plan)


@router.get("/cobranzas", response_model=list[CobranzaEntity])
def listar_cobranzas(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[CobranzaEntity]:
    return ListarCobranzasUseCase(uow).execute()


@router.post(
    "/cobranzas", response_model=CobranzaEntity, status_code=status.HTTP_201_CREATED
)
def crear_cobranza(
    cobranza_nueva: CobranzaCreate,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> CobranzaEntity:
    return CrearCobranzaUseCase(uow).execute(cobranza_nueva)


@router.put("/cobranzas/{id}", response_model=CobranzaEntity)
def editar_cobranza(
    id: int,
    cambio: CobranzaUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> CobranzaEntity:
    return EditarCobranzaUseCase(uow).execute(
        CobranzaEdit(id=id, **cambio.model_dump(exclude_unset=True))
    )


@router.get(
    "/cobranzas/{cod_cobranza}/lineas", response_model=list[CobranzaLineaDetalle]
)
def cobranza_lineas(
    cod_cobranza: str,
    ciclo_id: int = Query(..., ge=1),
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[CobranzaLineaDetalle]:
    """Líneas de la cobranza con consumo en el ciclo (suma neto/impuestos/bruto)."""
    return CobranzaDetalleUseCase(uow).lineas(cod_cobranza, ciclo_id)


@router.get(
    "/cobranzas/{cod_cobranza}/equipos", response_model=list[EquipoDetalle]
)
def cobranza_equipos(
    cod_cobranza: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoDetalle]:
    """Equipos de la cobranza (sin nro_serie)."""
    return CobranzaDetalleUseCase(uow).equipos(cod_cobranza)


@router.get(
    "/lineas/{nro_linea}/equipos", response_model=list[EquipoDetalle]
)
def linea_equipos(
    nro_linea: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[EquipoDetalle]:
    """Equipos de una línea (sin nro_serie)."""
    return CobranzaDetalleUseCase(uow).equipos_por_linea(nro_linea)


@router.get(
    "/lineas/{nro_linea}/consumos/resumen", response_model=list[ConsumoLineaResumen]
)
def linea_consumos_resumen(
    nro_linea: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[ConsumoLineaResumen]:
    """Consumo de la línea consolidado por ciclo y plan."""
    return LineaConsumosUseCase(uow).resumen(nro_linea)


@router.get(
    "/lineas/{nro_linea}/consumos/detalle", response_model=list[ConsumoLineaDetalle]
)
def linea_consumos_detalle(
    nro_linea: str,
    ciclo_id: int | None = Query(None, ge=1),
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[ConsumoLineaDetalle]:
    """Consumo de la línea desglosado por concepto (opcional: un solo ciclo)."""
    return LineaConsumosUseCase(uow).detalle(nro_linea, ciclo_id)


@router.get(
    "/cobranzas/{cod_cobranza}/cuotas", response_model=list[CobranzaCuotaDetalle]
)
def cobranza_cuotas(
    cod_cobranza: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[CobranzaCuotaDetalle]:
    """Cuotas de equipos de la cobranza."""
    return CobranzaDetalleUseCase(uow).cuotas(cod_cobranza)


@router.get("/lineas", response_model=list[LineaEntity])
def listar_lineas(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> list[LineaEntity]:
    return ListarLineasUseCase(uow).execute()


@router.post(
    "/lineas", response_model=LineaEntity, status_code=status.HTTP_201_CREATED
)
def crear_linea(
    linea_nueva: LineaCreate,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> LineaEntity:
    return CrearLineaUseCase(uow).execute(linea_nueva)


@router.put("/lineas/{id}", response_model=LineaEntity)
def editar_linea(
    id: int,
    cambio: LineaUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> LineaEntity:
    return EditarLineaUseCase(uow).execute(
        LineaEdit(id=id, **cambio.model_dump(exclude_unset=True))
    )


@router.delete("/lineas/{nro_linea}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_linea(
    nro_linea: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_user),
) -> None:
    EliminarLineaUseCase(uow).execute(nro_linea)
