"""Tests de los use cases de listado de catálogos con FakeUnitOfWork."""

import pytest

from fact_claro_api.application.use_cases.catalogos import (
    ListarCobranzasUseCase,
    ListarConceptosUseCase,
    ListarLineasUseCase,
    ListarPlanesUseCase,
)
from fact_claro_api.domain.dto.create import ConceptoCreate, LineaCreate, PlanCreate
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


class TestListarConceptos:
    def test_retorna_todos_los_conceptos(self, uow):
        uow.conceptos.add(ConceptoCreate(id_concepto="DAT001", descripcion="Datos"))
        uow.conceptos.add(ConceptoCreate(id_concepto="VOZ002", descripcion="Voz"))

        resultado = ListarConceptosUseCase(uow).execute()

        assert len(resultado) == 2
        assert {c.id_concepto for c in resultado} == {"DAT001", "VOZ002"}

    def test_retorna_lista_vacia_sin_registros(self, uow):
        assert ListarConceptosUseCase(uow).execute() == []


class TestListarPlanes:
    def test_retorna_todos_los_planes(self, uow):
        uow.planes.add(PlanCreate(id_plan="PLAN001"))
        uow.planes.add(PlanCreate(id_plan="PLAN002"))

        resultado = ListarPlanesUseCase(uow).execute()

        assert len(resultado) == 2
        assert {p.id_plan for p in resultado} == {"PLAN001", "PLAN002"}


class TestListarLineas:
    def test_retorna_todas_las_lineas(self, uow):
        uow.lineas.add(LineaCreate(nro_linea="1122334455"))
        uow.lineas.add(LineaCreate(nro_linea="9988776655"))

        resultado = ListarLineasUseCase(uow).execute()

        assert len(resultado) == 2
        assert {linea.nro_linea for linea in resultado} == {"1122334455", "9988776655"}


class TestListarCobranzas:
    def test_retorna_todas_las_cobranzas(self, uow):
        uow.cobranzas.seed("COB001", "Cobranza 1")
        uow.cobranzas.seed("COB002", "Cobranza 2")

        resultado = ListarCobranzasUseCase(uow).execute()

        assert len(resultado) == 2
        assert {c.cod_cobranza for c in resultado} == {"COB001", "COB002"}
