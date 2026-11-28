"""Tests de GenerarAsientoPdfUseCase con FakeUnitOfWork (sin Postgres)."""

import hashlib
import re
from datetime import date

import pytest

from fact_claro_api.application.generar_asiento_pdf import generar_asiento_pdf
from fact_claro_api.application.use_cases.asiento import GenerarAsientoPdfUseCase
from fact_claro_api.application.use_cases.datasets import CerrarCicloUseCase
from fact_claro_api.domain.dto.create import DocumentoCreate
from fact_claro_api.domain.entities import CicloEntity
from tests.application.fakes import FakeUnitOfWork

# Huella del PDF renderizado con `_raw_asiento()`, el ciclo de enero 2026 y
# fecha de documento 05/02/2026. Fija el layout: cualquier cambio de estilos,
# anchos o textos la modifica.
_HUELLA_LAYOUT_ASIENTO = (
    "2ed54071418399fa149c606b4174d0729d78276dc9738789c93413e5776797d5"
)


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _raw_asiento() -> dict:
    return {
        "neto_consumos": 100,
        "imint": 10,
        "iva21_neto": 1000,
        "iva27_neto": 1000,
        "iva10_5_neto": 0,
        "iibb": 5,
        "sm_cuotas_imp": 21,
        "sm_lineas_imp": 42,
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


class TestLayoutAsientoPdf:
    def test_layout_renderizado_es_estable(self):
        valores = GenerarAsientoPdfUseCase._calcular_valores(_raw_asiento())

        pdf = generar_asiento_pdf(valores, _ciclo_enero_2026(), date(2026, 2, 5))

        assert pdf.startswith(b"%PDF")
        assert _huella_pdf(pdf) == _HUELLA_LAYOUT_ASIENTO


class TestGenerarAsientoPdf:
    def test_genera_pdf_y_persiste_documento(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        cierre = uow.cierres.seed(ciclo)
        uow.datasets.seed_asiento(_raw_asiento())

        documento = GenerarAsientoPdfUseCase(uow).execute(ciclo.id)

        assert documento.nombre == "asiento_202601.pdf"
        assert documento.tipo == "pdf"
        assert documento.cierre_id == cierre.id
        assert documento.ciclo_id == ciclo.id
        assert documento.contenido.startswith(b"%PDF")
        assert documento.tamanio == len(documento.contenido)
        assert documento.mime == "application/pdf"
        assert uow.commit_count == 1

    def test_deriva_totales(self, uow):
        valores = GenerarAsientoPdfUseCase._calcular_valores(_raw_asiento())

        assert valores.servicios_telefonos == 110
        assert valores.iva21 == 210
        assert valores.iva27 == 270
        assert valores.iva10_5 == 0
        assert valores.iibb == 5
        assert valores.total_iva == 480
        assert valores.sm_equipos == 21
        assert valores.sm_lineas == 42
        assert valores.sm_total == 63
        assert valores.no_computable == 417
        assert valores.haber == 595

    def test_deriva_totales_con_fila_vacia(self, uow):
        valores = GenerarAsientoPdfUseCase._calcular_valores({})

        assert valores.servicios_telefonos == 0
        assert valores.total_iva == 0
        assert valores.no_computable == 0
        assert valores.haber == 0

    def test_sin_ciclo_lanza_error(self, uow):
        with pytest.raises(Exception):
            GenerarAsientoPdfUseCase(uow).execute(ciclo_id=999)

    def test_sin_cierre_vigente_lanza_error(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)

        with pytest.raises(ValueError, match="cierre vigente"):
            GenerarAsientoPdfUseCase(uow).execute(ciclo.id)

    def test_reemplaza_asiento_previo_del_mismo_cierre(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        cierre = uow.cierres.seed(ciclo)
        uow.documentos.add(
            DocumentoCreate(
                document_hash="a" * 64,
                ciclo_id=ciclo.id,
                cierre_id=cierre.id,
                tipo="pdf",
                nombre="asiento_202601.pdf",
                tamanio=5,
                contenido=b"viejo",
                mime="application/pdf",
            )
        )
        uow.datasets.seed_asiento(_raw_asiento())

        GenerarAsientoPdfUseCase(uow).execute(ciclo.id)

        documentos = uow.documentos.get_x_cierre(cierre.id)
        assert len(documentos) == 1
        assert documentos[0].nombre == "asiento_202601.pdf"
        assert documentos[0].contenido.startswith(b"%PDF")


class TestCerrarCicloPersisteAsiento:
    def test_cerrar_ciclo_persiste_asiento(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.datasets.seed([])
        uow.datasets.seed_cobranza([])

        nuevo = CerrarCicloUseCase(uow).execute(ciclo.id)

        documentos = uow.documentos.get_x_cierre(nuevo.id)
        asientos = [d for d in documentos if d.nombre == "asiento_202601.pdf"]
        assert len(asientos) == 1
        assert asientos[0].cierre_id == nuevo.id
        assert asientos[0].tipo == "pdf"
