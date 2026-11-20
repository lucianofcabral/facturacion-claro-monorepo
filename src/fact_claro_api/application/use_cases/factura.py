"""Use case que genera la factura de Claro de un cierre como PDF y la
persiste como documento del cierre (reemplazando una factura previa)."""

import hashlib
from decimal import ROUND_HALF_UP, Decimal

from fact_claro_api.application.generar_factura_pdf import generar_factura_pdf
from fact_claro_api.application.use_cases.asiento import GenerarAsientoPdfUseCase
from fact_claro_api.domain.dto.consultas import FacturaValores
from fact_claro_api.domain.dto.create import DocumentoCreate
from fact_claro_api.domain.entities import DocumentoEntity
from fact_claro_api.domain.exceptions import EntidadNoEncontradaError
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

_CENTESIMOS = Decimal("0.01")


class GenerarFacturaPdfUseCase:
    """Genera la factura del cierre de un ciclo, la renderiza a PDF y la
    persiste como documento del cierre.

    `_ejecutar_en` no commitea: la transacción la confirma `execute` o el
    use case que lo invoque dentro de su propia transacción. El IVA no
    computable se toma del asiento del mismo ciclo.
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

        asiento = GenerarAsientoPdfUseCase._calcular_valores(
            uow.datasets.get_asiento_valores(ciclo_id)
        )
        raw = uow.datasets.get_factura_valores(ciclo_id)
        valores = self._calcular_valores(raw, asiento.no_computable)
        pdf_bytes = generar_factura_pdf(valores, ciclo)

        nombre = f"factura_{ciclo.anio_mes or (ciclo.anio * 100 + ciclo.mes)}.pdf"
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
                descripcion="Factura de Claro del cierre",
            )
        )

    @staticmethod
    def _calcular_valores(raw: dict, no_computable: Decimal) -> FacturaValores:
        """Deriva los totales de la factura desde la fila cruda de la query.

        Claves faltantes (o None) se tratan como 0 para tolerar datasets
        vacíos. Cada componente se redondea a 2 decimales. `total_final` se
        toma directamente de `total_s_factura` (la suma bruta de la query),
        en lugar de derivarse de los componentes neto.
        """

        def _monto(clave: str) -> Decimal:
            return Decimal(str(raw.get(clave, 0) or 0))

        def _redondear(valor: Decimal) -> Decimal:
            return valor.quantize(_CENTESIMOS, rounding=ROUND_HALF_UP)

        consumo_movil = _redondear(_monto("consumo_movil"))
        consumo_fijo = _redondear(_monto("consumo_fijo"))
        consumo_neto = _redondear(consumo_movil + consumo_fijo)
        cargo_neto = _redondear(_monto("cargo_neto"))
        cargo_imp = _redondear(_monto("cargo_imp"))
        cargo_bruto = _redondear(_monto("cargo_bruto"))
        iva27 = _redondear(_monto("iva27_neto") * Decimal("0.27"))
        iva21 = _redondear(_monto("iva21_neto") * Decimal("0.21"))
        iva10_5 = _redondear(_monto("iva10_5_neto") * Decimal("0.105"))
        imint = _redondear(_monto("imint"))
        cuota_equipos = _redondear(_monto("cuota_equipos_bruto"))
        cuota_equipos_neto = _redondear(_monto("cuota_equipos_neto"))
        cuota_equipos_imp = _redondear(_monto("cuota_equipos_imp"))
        cuota_smm = _redondear(_monto("cuota_smm_bruto"))
        cuota_smm_neto = _redondear(_monto("cuota_smm_neto"))
        cuota_smm_imp = _redondear(_monto("cuota_smm_imp"))
        consumo_sm_neto = _redondear(_monto("consumo_sm_neto"))
        consumo_sm_imp = _redondear(_monto("consumo_sm_imp"))
        consumo_sm_bruto = _redondear(_monto("consumo_sm_bruto"))
        consumo_otro_neto = _redondear(_monto("consumo_otro_neto"))
        consumo_otro_imp = _redondear(_monto("consumo_otro_imp"))
        consumo_otro_bruto = _redondear(_monto("consumo_otro_bruto"))

        total_sin_imp = _redondear(consumo_neto + cargo_neto)
        impuestos = _redondear(iva27 + iva21 + iva10_5 + imint)
        total_factura = _redondear(total_sin_imp + impuestos)
        total_final = _redondear(_monto("total_s_factura"))
        cuota_otros = _redondear(cuota_equipos - cuota_smm)
        cuota_otros_neto = _redondear(cuota_equipos_neto - cuota_smm_neto)
        cuota_otros_imp = _redondear(cuota_equipos_imp - cuota_smm_imp)

        return FacturaValores(
            nro_factura=str(raw.get("nro_factura") or ""),
            consumo_movil=consumo_movil,
            consumo_fijo=consumo_fijo,
            consumo_neto=consumo_neto,
            cargo_neto=cargo_neto,
            cargo_imp=cargo_imp,
            cargo_bruto=cargo_bruto,
            total_sin_imp=total_sin_imp,
            iva27=iva27,
            iva21=iva21,
            iva10_5=iva10_5,
            imint=imint,
            impuestos=impuestos,
            total_factura=total_factura,
            cuota_equipos=cuota_equipos,
            cuota_equipos_neto=cuota_equipos_neto,
            cuota_equipos_imp=cuota_equipos_imp,
            cuota_smm=cuota_smm,
            cuota_smm_neto=cuota_smm_neto,
            cuota_smm_imp=cuota_smm_imp,
            cuota_otros=cuota_otros,
            cuota_otros_neto=cuota_otros_neto,
            cuota_otros_imp=cuota_otros_imp,
            consumo_sm_neto=consumo_sm_neto,
            consumo_sm_imp=consumo_sm_imp,
            consumo_sm_bruto=consumo_sm_bruto,
            consumo_otro_neto=consumo_otro_neto,
            consumo_otro_imp=consumo_otro_imp,
            consumo_otro_bruto=consumo_otro_bruto,
            total_final=total_final,
            no_computable=no_computable,
        )
