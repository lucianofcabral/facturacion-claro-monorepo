from datetime import date, datetime

from sqlalchemy import inspect

from fact_claro_api.domain.entities import (
    CargoCicloEntity,
    CicloEntity,
    CierreEntity,
    CobranzaEntity,
    ConceptoEntity,
    ConsumoLineaEntity,
    CuotaEquipoEntity,
    DatasetEntity,
    DocumentoEntity,
    EquipoEntity,
    FacturaEntity,
    LineaEntity,
    PlanEntity,
    PlanillaEntity,
)
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CargoCicloOrm,
    CicloOrm,
    CierreOrm,
    CobranzaOrm,
    ConceptoOrm,
    ConsumoLineaOrm,
    CuotaEquipoOrm,
    DatasetOrm,
    DocumentoOrm,
    EquipoOrm,
    FacturaOrm,
    LineaOrm,
    PlanillaOrm,
    PlanOrm,
)


def to_ciclo_entity(ciclo: CicloOrm) -> CicloEntity:
    return CicloEntity(
        id=ciclo.id,
        anio=ciclo.anio,
        mes=ciclo.mes,
        anio_mes=ciclo.anio_mes,
        nombre_corto=ciclo.nombre_corto,
        nombre_largo=ciclo.nombre_largo,
        fecha_inicio=ciclo.fecha_inicio,
        fecha_fin=ciclo.fecha_fin,
    )


def to_factura_entity(factura: FacturaOrm) -> FacturaEntity:
    return FacturaEntity(
        id=factura.id,
        ciclo=to_ciclo_entity(factura.ciclo),
        nro_factura=factura.nro_factura,
        tipo_factura=factura.tipo_factura,
        fecha_emision=factura.fecha_emision,
        fecha_vencimiento=factura.fecha_vencimiento,
    )


def to_plan_entity(plan: PlanOrm) -> PlanEntity:
    return PlanEntity(
        id=plan.id,
        id_plan=plan.id_plan,
        descripcion=plan.descripcion,
        tipo_plan=plan.tipo_plan,
        active=plan.active,
    )


def to_cobranza_entity(cobranza: CobranzaOrm) -> CobranzaEntity:
    return CobranzaEntity(
        id=cobranza.id,
        cod_cobranza=cobranza.cod_cobranza,
        cobranza=cobranza.descripcion,
    )


def to_linea_entity(linea: LineaOrm) -> LineaEntity:
    return LineaEntity(
        id=linea.id,
        nro_linea=linea.nro_linea,
        cobranza=to_cobranza_entity(linea.cobranza) if linea.cobranza else None,
        condicion=linea.condicion.value if linea.condicion else None,
        propietario=linea.propietario,
        usuario=linea.usuario,
        obs=linea.obs,
        suspendida=linea.suspendida,
        active=linea.active,
    )


def to_equipo_entity(equipo: EquipoOrm) -> EquipoEntity:
    return EquipoEntity(
        id=equipo.id,
        linea=to_linea_entity(equipo.linea) if equipo.linea else None,
        descripcion=equipo.descripcion,
        nro_serie=equipo.nro_serie,
        cobranza=to_cobranza_entity(equipo.cobranza) if equipo.cobranza else None,
        condicion=equipo.condicion.value if equipo.condicion else None,
        aniomes_primera_cuota=equipo.aniomes_primera_cuota,
        aniomes_ultima_cuota=equipo.aniomes_ultima_cuota,
        cant_cuotas=equipo.cant_cuotas,
        valor_equipo_neto=equipo.valor_equipo_neto,
        valor_equipo_impuestos=equipo.valor_equipo_impuestos,
        valor_equipo_bruto=equipo.valor_equipo_bruto,
    )


def to_cuota_equipo_entity(cuota: CuotaEquipoOrm) -> CuotaEquipoEntity:
    return CuotaEquipoEntity(
        equipo=to_equipo_entity(cuota.equipo),
        ciclo=to_ciclo_entity(cuota.ciclo),
        nro_cuota=cuota.nro_cuota,
        condicion=cuota.condicion.value if cuota.condicion else None,
        monto_cuota_neto=cuota.monto_cuota_neto,
        monto_cuota_impuestos=cuota.monto_cuota_impuestos,
        monto_cuota_bruto=cuota.monto_cuota_bruto,
    )


def to_concepto_entity(concepto: ConceptoOrm) -> ConceptoEntity:
    return ConceptoEntity(
        id=concepto.id,
        id_concepto=concepto.id_concepto,
        concepto=concepto.descripcion,
        tipo_concepto=concepto.tipo_concepto,
        extra_factura=concepto.extra_factura,
    )


def to_consumo_linea_entity(consumo: ConsumoLineaOrm) -> ConsumoLineaEntity:
    return ConsumoLineaEntity(
        id=consumo.id,
        factura=to_factura_entity(consumo.factura),
        linea=to_linea_entity(consumo.linea),
        concepto=to_concepto_entity(consumo.concepto),
        plan=to_plan_entity(consumo.plan) if consumo.plan is not None else None,
        equipo_id=consumo.equipo_id,
        equipo_descripcion=(
            consumo.equipo.descripcion if consumo.equipo is not None else None
        ),
        cantidad=consumo.cantidad,
        monto_neto=consumo.monto_neto,
        monto_impuestos=consumo.monto_impuestos,
        monto_bruto=consumo.monto_bruto,
    )


def to_cargo_ciclo_entity(cargo: CargoCicloOrm) -> CargoCicloEntity:
    return CargoCicloEntity(
        id=cargo.id,
        concepto=to_concepto_entity(cargo.concepto),
        factura=to_factura_entity(cargo.factura),
        cantidad=cargo.cantidad,
        monto_neto=cargo.monto_neto,
        monto_impuestos=cargo.monto_impuestos,
        monto_bruto=cargo.monto_bruto,
        # CargoCicloOrm no tiene columna extra_factura: no se puede mapear
        extra_factura=None,
    )


def to_documento_entity(documento: DocumentoOrm) -> DocumentoEntity:
    # El ``contenido`` (bytea) puede estar deferido en los listados: si no se
    # cargó, devolvemos ``None`` para evitar un lazy-load por documento (N+1).
    contenido = (
        None if "contenido" in inspect(documento).unloaded else documento.contenido
    )
    return DocumentoEntity(
        document_hash=documento.document_hash,
        ciclo_id=documento.ciclo_id,
        cierre_id=documento.cierre_id,
        tipo=documento.tipo,
        nombre=documento.nombre,
        contenido=contenido,
        tamanio=documento.tamanio,
        mime=documento.mime,
        descripcion=documento.descripcion,
        creado=documento.creado,
    )


def to_cierre_entity(cierre: CierreOrm) -> CierreEntity:
    fecha = cierre.fecha_cierre
    fecha_cierre = (
        fecha.date()
        if isinstance(fecha, datetime)
        else (fecha if isinstance(fecha, date) else None)
    )
    return CierreEntity(
        id=cierre.id,
        ciclo=to_ciclo_entity(cierre.ciclo),
        fecha_cierre=fecha_cierre,
        vigente=cierre.vigente,
    )


def to_planilla_entity(planilla: PlanillaOrm) -> PlanillaEntity:
    return PlanillaEntity(
        id=planilla.id,
        nombre=planilla.nombre,
        descripcion=planilla.descripcion,
    )


def to_dataset_entity(dataset: DatasetOrm) -> DatasetEntity:
    return DatasetEntity(
        cierre=to_cierre_entity(dataset.cierre),
        planilla=to_planilla_entity(dataset.planilla),
        datos=dataset.datos if dataset.datos is not None else {},
    )
