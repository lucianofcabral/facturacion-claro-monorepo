"""Use case que genera el asiento contable de un cierre como PDF y lo
persiste como documento del cierre (reemplazando un asiento previo)."""

import hashlib
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from fact_claro_api.application.generar_asiento_pdf import generar_asiento_pdf
from fact_claro_api.domain.dto.consultas import AsientoValores
from fact_claro_api.domain.dto.create import DocumentoCreate
from fact_claro_api.domain.entities import CicloEntity, DocumentoEntity
from fact_claro_api.domain.exceptions import EntidadNoEncontradaError
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

_CENTESIMOS = Decimal("0.01")


class GenerarAsientoPdfUseCase:
    """Genera el asiento del cierre de un ciclo, lo renderiza a PDF y lo
    persiste como documento del cierre.

    `_ejecutar_en` no commitea: la transacción la confirma `execute` o el
    use case que lo invoque dentro de su propia transacción.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DocumentoEntity:
        with self.uow as uow:
            documento = self._ejecutar_en(uow, ciclo_id)
            uow.commit()
            return documento

    def _ejecutar_en(self, uow: UnitOfWorkPort, ciclo_id: int) -> DocumentoEntity:
        ciclo = uow.ciclos.get_x_id(ciclo_id)
        if ciclo is None:
            raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
        cierre = uow.cierres.get_cierre_vigente(ciclo_id)
        if cierre is None:
            raise ValueError("El ciclo no tiene un cierre vigente")

        raw = uow.datasets.get_asiento_valores(ciclo_id)
        valores = self._calcular_valores(raw)
        fecha_documento = self._fecha_documento(cierre.fecha_cierre, ciclo)
        pdf_bytes = generar_asiento_pdf(valores, ciclo, fecha_documento)

        nombre = f"asiento_{ciclo.anio_mes or (ciclo.anio * 100 + ciclo.mes)}.pdf"
        for d in uow.documentos.get_x_cierre(cierre.id):
            if d.nombre == nombre:
                uow.documentos.delete_x_hash(d.document_hash)

        document_hash = hashlib.sha256(pdf_bytes).hexdigest()
        return uow.documentos.add(
            DocumentoCreate(
                document_hash=document_hash,
                ciclo_id=ciclo.id,
                cierre_id=cierre.id,
                tipo="pdf",
                nombre=nombre,
                tamanio=len(pdf_bytes),
                contenido=pdf_bytes,
                mime="application/pdf",
                descripcion="Asiento contable del cierre",
            )
        )

    @staticmethod
    def _calcular_valores(raw: dict) -> AsientoValores:
        """Deriva los totales del asiento desde la fila cruda de la query.

        Claves faltantes (o None) se tratan como 0 para tolerar datasets
        vacíos. Cada DEBE se redondea a 2 decimales; el HABER se deriva de
        los DEBE ya redondeados para que el asiento cuadre.
        """

        def _monto(clave: str) -> Decimal:
            return Decimal(str(raw.get(clave, 0) or 0))

        def _redondear(valor: Decimal) -> Decimal:
            return valor.quantize(_CENTESIMOS, rounding=ROUND_HALF_UP)

        servicios = _redondear(_monto("neto_consumos") + _monto("imint"))
        iva27 = _redondear(_monto("iva27_neto") * Decimal("0.27"))
        iva21 = _redondear(_monto("iva21_neto") * Decimal("0.21"))
        iva10_5 = _redondear(_monto("iva10_5_neto") * Decimal("0.105"))
        total_iva = _redondear(iva27 + iva21 + iva10_5)
        sm_equipos = _redondear(_monto("sm_cuotas_imp"))
        sm_lineas = _redondear(_monto("sm_lineas_imp"))
        sm_total = _redondear(sm_equipos + sm_lineas)
        iibb = _redondear(_monto("iibb"))
        no_computable = _redondear(total_iva - sm_total)
        haber = _redondear(servicios + total_iva + iibb)
        return AsientoValores(
            servicios_telefonos=servicios,
            iva27=iva27,
            iva21=iva21,
            iva10_5=iva10_5,
            iibb=iibb,
            total_iva=total_iva,
            sm_equipos=sm_equipos,
            sm_lineas=sm_lineas,
            sm_total=sm_total,
            no_computable=no_computable,
            haber=haber,
        )

    @staticmethod
    def _fecha_documento(
        fecha_cierre: date | datetime | None, ciclo: CicloEntity
    ) -> date:
        """Regla de negocio: día 8 del mes de la fecha de cierre."""
        if fecha_cierre is None:
            fecha = ciclo.fecha_fin or date.today()
        elif isinstance(fecha_cierre, datetime):
            fecha = fecha_cierre.date()
        else:
            fecha = fecha_cierre
        return fecha.replace(day=8)
