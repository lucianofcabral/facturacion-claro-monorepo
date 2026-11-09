"""Tests de application/use_cases/documentos.py con FakeUnitOfWork (sin Postgres)."""

import pytest

from fact_claro_api.application.use_cases.documentos import SubirDocumentoUseCase
from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CierreNoEncontradoError,
)
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    uow = FakeUnitOfWork()
    uow.ciclos.seed(2026, 1)
    return uow


class TestSubirDocumento:
    def test_sube_documento_desde_bytes(self, uow):
        resultado = SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"contenido-pdf", nombre="factura.pdf"
        )

        assert resultado.nombre == "factura.pdf"
        assert resultado.tipo == "pdf"
        assert resultado.tamanio == len(b"contenido-pdf")
        assert resultado.contenido == b"contenido-pdf"
        assert uow.committed is True

    def test_es_idempotente_por_contenido(self, uow):
        primero = SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"mismo-contenido", nombre="a.pdf"
        )
        segundo = SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"mismo-contenido", nombre="b.pdf"
        )

        # Mismo hash -> mismo documento, no se duplica ni se pisa el nombre.
        assert primero.document_hash == segundo.document_hash
        assert segundo.nombre == "a.pdf"
        assert len(uow.documentos._por_hash) == 1

    def test_rechaza_si_no_existe_el_ciclo(self, uow):
        with pytest.raises(CicloNoEncontradoError):
            SubirDocumentoUseCase(uow).execute(
                anio=2099, mes=12, contenido=b"x", nombre="a.pdf"
            )

    def test_rechaza_si_no_se_pasa_ni_contenido_ni_path(self, uow):
        with pytest.raises(ValueError):
            SubirDocumentoUseCase(uow).execute(anio=2026, mes=1)

    def test_rechaza_si_se_pasan_ambos(self, uow):
        with pytest.raises(ValueError):
            SubirDocumentoUseCase(uow).execute(
                anio=2026, mes=1, contenido=b"x", path="/tmp/algo.pdf"
            )

    def test_sube_documento_desde_path(self, uow, tmp_path):
        archivo = tmp_path / "factura.pdf"
        archivo.write_bytes(b"contenido-real")

        resultado = SubirDocumentoUseCase(uow).execute(anio=2026, mes=1, path=archivo)

        assert resultado.nombre == "factura.pdf"
        assert resultado.contenido == b"contenido-real"
        assert resultado.tamanio == len(b"contenido-real")


class TestSubirDocumentoConCierre:
    def test_asocia_documento_al_cierre(self, uow):
        ciclo = uow.ciclos.get_x_keys(2026, 1)
        cierre = uow.cierres.seed(ciclo)

        resultado = SubirDocumentoUseCase(uow).execute(
            anio=2026,
            mes=1,
            contenido=b"pdf-de-cierre",
            nombre="cierre.pdf",
            cierre_id=cierre.id,
        )

        assert resultado.cierre_id == cierre.id
        assert uow.documentos.get_x_cierre(cierre.id) == [resultado]

    def test_deja_cierre_en_none_si_no_se_pasa(self, uow):
        resultado = SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"pdf-sin-cierre", nombre="a.pdf"
        )

        assert resultado.cierre_id is None

    def test_rechaza_cierre_inexistente(self, uow):
        with pytest.raises(CierreNoEncontradoError):
            SubirDocumentoUseCase(uow).execute(
                anio=2026, mes=1, contenido=b"x", nombre="a.pdf", cierre_id=999
            )

    def test_rechaza_cierre_de_otro_ciclo(self, uow):
        uow.ciclos.seed(2026, 2)
        cierre_otro_ciclo = uow.cierres.seed(uow.ciclos.get_x_keys(2026, 2))

        with pytest.raises(ValueError, match="pertenece al ciclo"):
            SubirDocumentoUseCase(uow).execute(
                anio=2026,
                mes=1,
                contenido=b"x",
                nombre="a.pdf",
                cierre_id=cierre_otro_ciclo.id,
            )

    def test_es_idempotente_con_cierre(self, uow):
        cierre = uow.cierres.seed(uow.ciclos.get_x_keys(2026, 1))
        primero = SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"mismo", nombre="a.pdf", cierre_id=cierre.id
        )
        segundo = SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"mismo", nombre="b.pdf", cierre_id=cierre.id
        )

        assert primero.document_hash == segundo.document_hash
        assert segundo.cierre_id == cierre.id
        assert len(uow.documentos._por_hash) == 1


class TestFakeCicloGetDocumentos:
    def test_devuelve_solo_los_documentos_del_ciclo_pedido(self, uow):
        uow.ciclos.seed(2026, 1)
        uow.ciclos.seed(2026, 2)
        SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=1, contenido=b"a", nombre="a.pdf"
        )
        SubirDocumentoUseCase(uow).execute(
            anio=2026, mes=2, contenido=b"b", nombre="b.pdf"
        )

        docs_c1 = uow.ciclos.get_documentos(2026, 1)
        docs_c2 = uow.ciclos.get_documentos(2026, 2)

        assert [d.nombre for d in docs_c1] == ["a.pdf"]
        assert [d.nombre for d in docs_c2] == ["b.pdf"]
        assert all(d.ciclo_id == docs_c1[0].ciclo_id for d in docs_c1)

    def test_devuelve_vacio_si_no_hay_ciclo_ni_documentos(self, uow):
        assert uow.ciclos.get_documentos(2026, 1) == []
