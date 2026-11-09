"""Tests de GenerarFacturaPdfUseCase con FakeUnitOfWork (sin Postgres)."""

from decimal import Decimal

import pytest

from fact_claro_api.application.use_cases.datasets import CerrarCicloUseCase
from fact_claro_api.application.use_cases.factura import GenerarFacturaPdfUseCase
from fact_claro_api.domain.dto.create import DocumentoCreate
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _raw_factura() -> dict:
    return {
        "nro_factura": "910476",
        "consumo_movil": 5000,
        "consumo_fijo": 300,
        "cargo_neto": -7500,
        "cargo_imp": -1575,
        "cargo_bruto": -9075,
        "iva27_neto": 1000,
        "iva21_neto": 1000,
        "iva10_5_neto": 0,
        "imint": 100,
        "cuota_equipos_bruto": 900,
        "cuota_equipos_neto": 850,
        "cuota_equipos_imp": 50,
        "cuota_smm_bruto": 600,
        "cuota_smm_neto": 550,
        "cuota_smm_imp": 50,
        "total_s_factura": -720,
    }


class TestGenerarFacturaPdf:
    def test_genera_pdf_y_persiste_documento(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        cierre = uow.cierres.seed(ciclo)
        uow.datasets.seed_asiento({"neto_consumos": 100})
        uow.datasets.seed_factura(_raw_factura())

        documento = GenerarFacturaPdfUseCase(uow).execute(ciclo.id)

        assert documento.nombre == "factura_202601.pdf"
        assert documento.tipo == "pdf"
        assert documento.cierre_id == cierre.id
        assert documento.ciclo_id == ciclo.id
        assert documento.contenido.startswith(b"%PDF")
        assert documento.tamanio == len(documento.contenido)
        assert documento.mime == "application/pdf"
        assert uow.commit_count == 1

    def test_deriva_totales(self, uow):
        valores = GenerarFacturaPdfUseCase._calcular_valores(
            _raw_factura(), no_computable=Decimal("100")
        )

        assert valores.nro_factura == "910476"
        assert valores.consumo_neto == 5300
        assert valores.cargo_neto == -7500
        assert valores.total_sin_imp == -2200
        assert valores.iva27 == 270
        assert valores.iva21 == 210
        assert valores.iva10_5 == 0
        assert valores.imint == 100
        assert valores.impuestos == 580
        assert valores.total_factura == -1620
        assert valores.cuota_equipos == 900
        assert valores.cuota_smm == 600
        assert valores.cuota_otros == 300
        assert valores.total_final == -720
        assert valores.no_computable == 100

    def test_deriva_totales_con_fila_vacia(self, uow):
        valores = GenerarFacturaPdfUseCase._calcular_valores(
            {}, no_computable=Decimal("0")
        )

        assert valores.consumo_neto == 0
        assert valores.total_sin_imp == 0
        assert valores.impuestos == 0
        assert valores.total_factura == 0
        assert valores.total_final == 0
        assert valores.cuota_otros == 0

    def test_sin_ciclo_lanza_error(self, uow):
        with pytest.raises(Exception):
            GenerarFacturaPdfUseCase(uow).execute(ciclo_id=999)

    def test_sin_cierre_vigente_lanza_error(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)

        with pytest.raises(ValueError, match="cierre vigente"):
            GenerarFacturaPdfUseCase(uow).execute(ciclo.id)

    def test_reemplaza_factura_previa_del_mismo_cierre(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        cierre = uow.cierres.seed(ciclo)
        uow.documentos.add(
            DocumentoCreate(
                document_hash="b" * 64,
                ciclo_id=ciclo.id,
                cierre_id=cierre.id,
                tipo="pdf",
                nombre="factura_202601.pdf",
                tamanio=5,
                contenido=b"viejo",
                mime="application/pdf",
            )
        )
        uow.datasets.seed_asiento({"neto_consumos": 100})
        uow.datasets.seed_factura(_raw_factura())

        GenerarFacturaPdfUseCase(uow).execute(ciclo.id)

        documentos = uow.documentos.get_x_cierre(cierre.id)
        assert len(documentos) == 1
        assert documentos[0].nombre == "factura_202601.pdf"
        assert documentos[0].contenido.startswith(b"%PDF")


class TestCerrarCicloPersisteFactura:
    def test_cerrar_ciclo_persiste_asiento_y_factura(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.datasets.seed([])
        uow.datasets.seed_cobranza([])

        nuevo = CerrarCicloUseCase(uow).execute(ciclo.id)

        documentos = uow.documentos.get_x_cierre(nuevo.id)
        nombres = {d.nombre for d in documentos}
        assert nombres == {"asiento_202601.pdf", "factura_202601.pdf"}
        assert all(d.tipo == "pdf" for d in documentos)
