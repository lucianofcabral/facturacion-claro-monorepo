"""Tests de GenerarFacturaPdfUseCase con FakeUnitOfWork (sin Postgres)."""

import hashlib
import re
from datetime import date
from decimal import Decimal

import pytest
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Table

from fact_claro_api.application import pdf_comun
from fact_claro_api.application.generar_factura_pdf import generar_factura_pdf
from fact_claro_api.application.use_cases.datasets import CerrarCicloUseCase
from fact_claro_api.application.use_cases.factura import GenerarFacturaPdfUseCase
from fact_claro_api.domain.dto.create import DocumentoCreate
from fact_claro_api.domain.entities import CicloEntity
from tests.application.fakes import FakeUnitOfWork

# Huella del PDF renderizado con `_raw_factura()` y el ciclo de enero 2026.
# Fija el layout: cualquier cambio de estilos, anchos o textos la modifica.
_HUELLA_LAYOUT_FACTURA = (
    "8e5c8764b52b7c3fe1f448ed5d0d8aae8ca73e5201f85cc6e63ac04323c0fa48"
)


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


def _ciclo_enero_2026() -> CicloEntity:
    return CicloEntity(
        id=1,
        anio=2026,
        mes=1,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 1, 31),
    )


def _huella_pdf(contenido: bytes) -> str:
    """Huella estable del PDF: ignora la fecha de creación y el /ID del trailer."""
    cuerpo = contenido.split(b"trailer")[0]
    cuerpo = re.sub(rb"/CreationDate \([^)]*\)", b"/CreationDate ()", cuerpo)
    cuerpo = re.sub(rb"/ModDate \([^)]*\)", b"/ModDate ()", cuerpo)
    return hashlib.sha256(cuerpo).hexdigest()


class TestLayoutFacturaPdf:
    def test_layout_renderizado_es_estable(self):
        valores = GenerarFacturaPdfUseCase._calcular_valores(
            _raw_factura(), no_computable=Decimal("100")
        )

        pdf = generar_factura_pdf(valores, _ciclo_enero_2026())

        assert pdf.startswith(b"%PDF")
        assert _huella_pdf(pdf) == _HUELLA_LAYOUT_FACTURA


class TestPdfComun:
    """Helpers compartidos por los dos renderers de PDF."""

    @pytest.mark.parametrize(
        ("valor", "esperado"),
        [
            (Decimal("5446980.27"), "5.446.980,27"),
            (Decimal("0"), "0,00"),
            (Decimal("1234.5"), "1.234,50"),
            (Decimal("-1234.5"), "-1.234,50"),
            (Decimal("0.004"), "0,00"),
            (Decimal("0.006"), "0,01"),
        ],
    )
    def test_moneda_formatea_es_ar(self, valor, esperado):
        assert pdf_comun.moneda(valor) == esperado

    def test_parrafo_envuelve_el_texto_con_el_estilo_recibido(self):
        estilo = ParagraphStyle("EstiloTest", fontName="Helvetica", fontSize=9)

        parrafo = pdf_comun.parrafo("hola", estilo)

        assert isinstance(parrafo, Paragraph)
        assert parrafo.text == "hola"
        assert parrafo.style is estilo

    def test_tabla_convierte_anchos_a_puntos_y_repite_encabezado(self):
        estilo = ParagraphStyle("EstiloTest")

        tabla = pdf_comun.tabla(
            [[pdf_comun.parrafo("a", estilo), pdf_comun.parrafo("b", estilo)]],
            [10, 20],
            [("GRID", (0, 0), (-1, -1), 0.4, colors.grey)],
        )

        assert isinstance(tabla, Table)
        assert tabla.repeatRows == 1
        assert tabla._colWidths == [10 * mm, 20 * mm]

    def test_cada_generador_conserva_su_formato_de_fecha(self):
        from fact_claro_api.application.generar_asiento_pdf import _fecha_periodo
        from fact_claro_api.application.generar_factura_pdf import _mes_anio

        dia = date(2025, 7, 2)

        assert _mes_anio(dia) == "jul. 2025"
        assert _fecha_periodo(dia) == "02 jul. 2025"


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
