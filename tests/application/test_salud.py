"""Tests de SaludDatosUseCase con FakeUnitOfWork (sin Postgres)."""

import pytest

from fact_claro_api.application.use_cases.salud_datos import SaludDatosUseCase
from fact_claro_api.domain.domain_enums import CondicionEnum, TipoConceptoEnum
from fact_claro_api.domain.dto.create import ConceptoCreate, PlanCreate
from tests.application.fakes import FakeUnitOfWork

NOMBRES_ESPERADOS = [
    "Conceptos sin descripción",
    "Conceptos sin tipo",
    "Planes sin descripción",
    "Líneas sin cobranza",
    "Líneas sin condición",
    "Equipos sin cobranza",
    "Equipos sin condición",
]


@pytest.fixture
def uow():
    return FakeUnitOfWork()


class TestSaludDatos:
    def test_ok_cuando_nada_falta(self, uow):
        uow.conceptos.add(
            ConceptoCreate(
                id_concepto="DAT001",
                descripcion="Datos",
                tipo_concepto=TipoConceptoEnum.CONSUMO,
            )
        )
        uow.planes.add(PlanCreate(id_plan="PLAN001", descripcion="Plan 1"))
        cobranza = uow.cobranzas.seed("COB001")
        linea = uow.lineas.seed(
            nro_linea="1100000001",
            cobranza=cobranza,
            condicion=CondicionEnum.SM,
        )
        uow.equipos.seed(
            linea=linea,
            cobranza=cobranza,
            condicion=CondicionEnum.SM,
            nro_serie="SER001",
        )

        resultado = SaludDatosUseCase(uow).execute()

        assert [c.nombre for c in resultado] == NOMBRES_ESPERADOS
        for chequeo in resultado:
            assert chequeo.count == 0
            assert chequeo.estado == "ok"
            assert chequeo.items == []

    def test_alerta_con_counts_e_items_correctos(self, uow):
        uow.conceptos.add(
            ConceptoCreate(
                id_concepto="DAT001",
                descripcion="Datos",
                tipo_concepto=TipoConceptoEnum.CONSUMO,
            )
        )
        uow.conceptos.add(ConceptoCreate(id_concepto="DAT002"))
        uow.planes.add(PlanCreate(id_plan="PLAN001", descripcion="Plan 1"))
        uow.planes.add(PlanCreate(id_plan="PLAN002"))

        cobranza = uow.cobranzas.seed("COB001")
        uow.lineas.seed(
            nro_linea="1100000001",
            cobranza=cobranza,
            condicion=CondicionEnum.SM,
        )
        linea_sin_cobranza = uow.lineas.seed(
            nro_linea="2200000002",
            condicion=CondicionEnum.SM,
        )
        uow.lineas.seed(
            nro_linea="3300000003",
            cobranza=cobranza,
        )
        linea_ok = uow.lineas.seed(
            nro_linea="5500000005",
            cobranza=cobranza,
            condicion=CondicionEnum.SM,
        )

        uow.equipos.seed(
            linea=linea_sin_cobranza,
            condicion=CondicionEnum.SM,
            nro_serie="SER001",
        )
        uow.equipos.seed(
            linea=linea_ok,
            cobranza=cobranza,
            nro_serie="SER002",
        )

        resultado = SaludDatosUseCase(uow).execute()
        (
            conceptos,
            conceptos_sin_tipo,
            planes,
            lineas_sin_cob,
            lineas_sin_cond,
            equipos_sin_cob,
            equipos_sin_cond,
        ) = resultado

        assert conceptos.count == 1
        assert conceptos.items == ["DAT002"]
        assert conceptos.estado == "alerta"

        assert conceptos_sin_tipo.count == 1
        assert conceptos_sin_tipo.items == ["DAT002"]
        assert conceptos_sin_tipo.estado == "alerta"

        assert planes.count == 1
        assert planes.items == ["PLAN002"]
        assert planes.estado == "alerta"

        assert lineas_sin_cob.count == 1
        assert lineas_sin_cob.items == ["2200000002"]
        assert lineas_sin_cob.estado == "alerta"

        assert lineas_sin_cond.count == 1
        assert lineas_sin_cond.items == ["3300000003"]
        assert lineas_sin_cond.estado == "alerta"

        assert equipos_sin_cob.count == 1
        assert equipos_sin_cob.items == ["SER001"]
        assert equipos_sin_cob.estado == "alerta"

        assert equipos_sin_cond.count == 1
        assert equipos_sin_cond.items == ["SER002"]
        assert equipos_sin_cond.estado == "alerta"

    def test_equipo_sin_serie_usa_id_como_item(self, uow):
        linea = uow.lineas.seed(nro_linea="1100000001")
        equipo = uow.equipos.seed(linea=linea, nro_serie=None)

        resultado = SaludDatosUseCase(uow).execute()
        equipos_sin_cob = resultado[5]

        assert equipos_sin_cob.count == 1
        assert equipos_sin_cob.items == [str(equipo.id)]

    def test_estado_ok_solo_cuando_no_hay_alertas(self, uow):
        uow.conceptos.add(
            ConceptoCreate(
                id_concepto="DAT001",
                descripcion="Datos",
                tipo_concepto=TipoConceptoEnum.CONSUMO,
            )
        )

        resultado = SaludDatosUseCase(uow).execute()

        assert [c.estado for c in resultado] == [
            "ok",
            "ok",
            "ok",
            "ok",
            "ok",
            "ok",
            "ok",
        ]

    def test_items_vacios_cuando_count_es_cero(self, uow):
        resultado = SaludDatosUseCase(uow).execute()

        for chequeo in resultado:
            assert chequeo.items == []
