"""Tests de application/use_cases/consumos.py con FakeUnitOfWork (sin Postgres)."""

import pytest

from fact_claro_api.application.use_cases.consumos import (
    AsociarConsumoAEquipo,
    AsociarConsumosAEquipos,
    DesasociarConsumos,
    LineaConsumosUseCase,
    ListarConsumosParaAsociar,
)
from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.dto.create import EquipoCreate, LineaCreate
from fact_claro_api.domain.entities import (
    CicloEntity,
    ConceptoEntity,
    ConsumoLineaEntity,
    FacturaEntity,
    LineaEntity,
    PlanEntity,
)
from fact_claro_api.domain.exceptions import (
    ConsumoLineaNoEncontradoError,
    DomainError,
    EquipoNoEncontradoError,
    LineaNoEncontradaError,
)
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _crear_linea(uow: FakeUnitOfWork, nro_linea: str = "1122334455") -> LineaEntity:
    return uow.lineas.add(LineaCreate(nro_linea=nro_linea))


def _crear_equipo(
    uow: FakeUnitOfWork, linea: LineaEntity, *, id_serie: int = 1
) -> LineaEntity:
    equipo = uow.equipos.add(
        EquipoCreate(
            linea_id=linea.id,
            descripcion="iPhone 15",
            nro_serie=f"SERIE{id_serie}",
            aniomes_primera_cuota=202601,
        )
    )
    return equipo


_CONSUMO_NEXT_ID = 1000


def _crear_consumo(
    uow: FakeUnitOfWork,
    linea: LineaEntity,
    *,
    equipo_id: int | None = None,
    equipo_descripcion: str | None = None,
    monto_bruto: float = 121.0,
    anio: int = 2026,
    mes: int = 1,
    consumo_id: int | None = None,
    concepto: ConceptoEntity | None = None,
) -> ConsumoLineaEntity:
    global _CONSUMO_NEXT_ID
    if consumo_id is None:
        _CONSUMO_NEXT_ID += 1
        consumo_id = _CONSUMO_NEXT_ID
    ciclo = CicloEntity(
        id=anio * 100 + mes, anio=anio, mes=mes, anio_mes=anio * 100 + mes
    )
    factura = FacturaEntity(
        id=anio * 100 + mes,
        ciclo=ciclo,
        nro_factura=f"F{anio}{mes:02d}",
        tipo_factura=TipoFacturaEnum.CONSUMOS,
    )
    if concepto is None:
        concepto = ConceptoEntity(id=1, id_concepto="DAT001", concepto="Datos")
    consumo = ConsumoLineaEntity(
        id=consumo_id,
        factura=factura,
        linea=linea,
        concepto=concepto,
        plan=None,
        equipo_id=equipo_id,
        equipo_descripcion=equipo_descripcion,
        monto_bruto=monto_bruto,
    )
    return uow.consumo_lineas.seed(consumo)


class TestAsociarConsumoAEquipo:
    def test_asocia_consumo_a_equipo(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        consumo = _crear_consumo(uow, linea)

        AsociarConsumoAEquipo(uow).execute(consumo.id, equipo.id)

        assert uow.consumo_lineas.get_x_id(consumo.id).equipo_id == equipo.id

    def test_desasocia_consumo(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        consumo = _crear_consumo(uow, linea, equipo_id=equipo.id)

        AsociarConsumoAEquipo(uow).execute(consumo.id, None)

        assert uow.consumo_lineas.get_x_id(consumo.id).equipo_id is None

    def test_consumo_inexistente_lanza_error(self, uow):
        with pytest.raises(ConsumoLineaNoEncontradoError):
            AsociarConsumoAEquipo(uow).execute(999, None)

    def test_equipo_inexistente_lanza_error(self, uow):
        linea = _crear_linea(uow)
        consumo = _crear_consumo(uow, linea)

        with pytest.raises(EquipoNoEncontradoError):
            AsociarConsumoAEquipo(uow).execute(consumo.id, 999)

    def test_equipo_de_otra_linea_lanza_error(self, uow):
        linea = _crear_linea(uow)
        otra_linea = _crear_linea(uow, "9988776655")
        equipo = _crear_equipo(uow, otra_linea, id_serie=2)
        consumo = _crear_consumo(uow, linea)

        with pytest.raises(DomainError):
            AsociarConsumoAEquipo(uow).execute(consumo.id, equipo.id)


class TestAsociarConsumosAEquipos:
    def test_asocia_varios_consumos_de_la_misma_linea(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        c1 = _crear_consumo(uow, linea, consumo_id=800)
        c2 = _crear_consumo(uow, linea, consumo_id=801)
        c3 = _crear_consumo(uow, linea, consumo_id=802)

        AsociarConsumosAEquipos(uow).execute([c1.id, c2.id, c3.id], equipo.id)

        assert uow.commit_count == 1
        for consumo_id in (800, 801, 802):
            assert uow.consumo_lineas.get_x_id(consumo_id).equipo_id == equipo.id

    def test_consumo_de_otra_linea_no_asocia_ninguno(self, uow):
        linea = _crear_linea(uow)
        otra_linea = _crear_linea(uow, "9988776655")
        equipo = _crear_equipo(uow, linea)
        c_ok = _crear_consumo(uow, linea, consumo_id=810)
        c_otra = _crear_consumo(uow, otra_linea, consumo_id=811)

        with pytest.raises(DomainError):
            AsociarConsumosAEquipos(uow).execute([c_ok.id, c_otra.id], equipo.id)

        assert uow.consumo_lineas.get_x_id(810).equipo_id is None
        assert uow.consumo_lineas.get_x_id(811).equipo_id is None
        assert uow.commit_count == 0

    def test_consumo_inexistente_lanza_error(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        c_ok = _crear_consumo(uow, linea, consumo_id=820)

        with pytest.raises(ConsumoLineaNoEncontradoError):
            AsociarConsumosAEquipos(uow).execute([c_ok.id, 999], equipo.id)

        assert uow.consumo_lineas.get_x_id(820).equipo_id is None

    def test_equipo_inexistente_lanza_error(self, uow):
        linea = _crear_linea(uow)
        c1 = _crear_consumo(uow, linea, consumo_id=830)

        with pytest.raises(EquipoNoEncontradoError):
            AsociarConsumosAEquipos(uow).execute([c1.id], 999)


class TestDesasociarConsumos:
    def test_desasocia_varios_consumos(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        c1 = _crear_consumo(uow, linea, equipo_id=equipo.id, consumo_id=840)
        c2 = _crear_consumo(uow, linea, equipo_id=equipo.id, consumo_id=841)

        DesasociarConsumos(uow).execute([c1.id, c2.id])

        assert uow.commit_count == 1
        assert uow.consumo_lineas.get_x_id(840).equipo_id is None
        assert uow.consumo_lineas.get_x_id(841).equipo_id is None

    def test_consumo_inexistente_no_desasocia_ninguno(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        c1 = _crear_consumo(uow, linea, equipo_id=equipo.id, consumo_id=850)

        with pytest.raises(ConsumoLineaNoEncontradoError):
            DesasociarConsumos(uow).execute([c1.id, 999])

        assert uow.consumo_lineas.get_x_id(850).equipo_id == equipo.id


class TestListarConsumosParaAsociar:
    def test_filtro_like_por_nro_linea(self, uow):
        linea_a = _crear_linea(uow, "1111111111")
        linea_b = _crear_linea(uow, "2222222222")
        _crear_consumo(uow, linea_a, consumo_id=700)
        _crear_consumo(uow, linea_a, consumo_id=701)
        _crear_consumo(uow, linea_b, consumo_id=702)

        resultado = ListarConsumosParaAsociar(uow).execute(nro_linea_like="111")

        assert {c.id for c in resultado} == {700, 701}
        assert all(c.nro_linea == "1111111111" for c in resultado)

    def test_filtro_like_por_concepto(self, uow):
        linea = _crear_linea(uow)
        concepto_voz = ConceptoEntity(id=2, id_concepto="VOZ001", concepto="Voz")
        _crear_consumo(uow, linea, consumo_id=710)
        _crear_consumo(uow, linea, concepto=concepto_voz, consumo_id=711)
        _crear_consumo(uow, linea, concepto=concepto_voz, consumo_id=712)

        resultado = ListarConsumosParaAsociar(uow).execute(concepto_like="voz")

        assert {c.id for c in resultado} == {711, 712}

    def test_excluye_consumos_asociados(self, uow):
        linea = _crear_linea(uow, "1111111111")
        equipo = _crear_equipo(uow, linea)
        _crear_consumo(uow, linea, monto_bruto=100.0, consumo_id=100)
        _crear_consumo(
            uow, linea, monto_bruto=250.0, consumo_id=600, equipo_id=equipo.id
        )

        resultado = ListarConsumosParaAsociar(uow).execute()

        ids = {c.id for c in resultado}
        assert 100 in ids
        assert 600 not in ids  # asociado, siempre fuera
        assert all(c.anio == 2026 and c.mes == 1 for c in resultado)

    def test_execute_paginado_pagina_y_total(self, uow):
        linea = _crear_linea(uow, "1111111111")
        equipo = _crear_equipo(uow, linea)
        for i in range(25):
            _crear_consumo(uow, linea, monto_bruto=100.0, consumo_id=1000 + i)
        _crear_consumo(
            uow, linea, monto_bruto=200.0, consumo_id=9999, equipo_id=equipo.id
        )

        pagina = ListarConsumosParaAsociar(uow).execute_paginado(page=1, page_size=10)

        assert pagina.total == 25  # el asociado queda fuera
        assert len(pagina.filas) == 10
        assert [c.id for c in pagina.filas] == list(range(1000, 1010))

        ultima = ListarConsumosParaAsociar(uow).execute_paginado(page=3, page_size=10)
        assert ultima.total == 25
        assert [c.id for c in ultima.filas] == list(range(1020, 1025))

    def test_solo_equipo_lista_asociados(self, uow):
        linea = _crear_linea(uow, "1111111111")
        equipo = _crear_equipo(uow, linea)
        _crear_consumo(uow, linea, consumo_id=900)  # sin equipo
        _crear_consumo(
            uow,
            linea,
            equipo_id=equipo.id,
            equipo_descripcion="iPhone 15",
            consumo_id=901,
        )
        _crear_consumo(
            uow,
            linea,
            equipo_id=equipo.id,
            equipo_descripcion="iPhone 15",
            consumo_id=902,
        )

        resultado = ListarConsumosParaAsociar(uow).execute(solo_equipo=True)

        assert {c.id for c in resultado} == {901, 902}
        assert all(c.equipo_id == equipo.id for c in resultado)

    def test_candidato_expone_id_concepto_y_equipo(self, uow):
        linea = _crear_linea(uow)
        equipo = _crear_equipo(uow, linea)
        _crear_consumo(
            uow,
            linea,
            equipo_id=equipo.id,
            equipo_descripcion="iPhone 15",
            consumo_id=910,
        )

        candidato = ListarConsumosParaAsociar(uow).execute(solo_equipo=True)[0]

        assert candidato.id_concepto == "DAT001"
        assert candidato.concepto == "Datos"
        assert candidato.equipo_descripcion == "iPhone 15"


class TestLineaConsumos:
    def _consumo(self, uow, linea, ciclo, plan, concepto, neto, impuestos, bruto, id_):
        factura = FacturaEntity(
            id=id_,
            ciclo=ciclo,
            nro_factura=f"F{id_:05d}",
            tipo_factura=TipoFacturaEnum.CONSUMOS,
        )
        return uow.consumo_lineas.seed(
            ConsumoLineaEntity(
                id=id_,
                factura=factura,
                linea=linea,
                concepto=concepto,
                plan=plan,
                equipo_id=None,
                cantidad=1.0,
                monto_neto=neto,
                monto_impuestos=impuestos,
                monto_bruto=bruto,
            )
        )

    def test_resumen_consolida_por_ciclo_y_plan(self, uow):
        linea = uow.lineas.seed("1122334455")
        ciclo1 = uow.ciclos.seed(2026, 10)
        ciclo2 = uow.ciclos.seed(2026, 11)
        plan_a = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
        plan_b = PlanEntity(id=2, id_plan="P002", descripcion="Plan B")
        c1 = ConceptoEntity(id=1, id_concepto="C01", concepto="Concepto 1")
        c2 = ConceptoEntity(id=2, id_concepto="C02", concepto="Concepto 2")
        self._consumo(uow, linea, ciclo1, plan_a, c1, 10.0, 2.0, 12.0, 1)
        self._consumo(uow, linea, ciclo1, plan_a, c2, 5.0, 1.0, 6.0, 2)
        self._consumo(uow, linea, ciclo1, plan_b, c1, 100.0, 21.0, 121.0, 3)
        self._consumo(uow, linea, ciclo2, plan_a, c1, 1000.0, 210.0, 1210.0, 4)

        resumen = LineaConsumosUseCase(uow).resumen("1122334455")

        assert len(resumen) == 3
        por_clave = {(r.ciclo, r.id_plan): r for r in resumen}
        g1 = por_clave[(202610, "P001")]
        assert g1.plan == "Plan A"
        assert g1.neto == 15.0
        assert g1.impuestos == 3.0
        assert g1.bruto == 18.0
        assert por_clave[(202610, "P002")].bruto == 121.0
        assert por_clave[(202611, "P001")].bruto == 1210.0

    def test_detalle_desglosa_por_concepto(self, uow):
        linea = uow.lineas.seed("1122334455")
        ciclo1 = uow.ciclos.seed(2026, 10)
        ciclo2 = uow.ciclos.seed(2026, 11)
        plan_a = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
        c1 = ConceptoEntity(id=1, id_concepto="C01", concepto="Concepto 1")
        c2 = ConceptoEntity(id=2, id_concepto="C02", concepto="Concepto 2")
        self._consumo(uow, linea, ciclo1, plan_a, c1, 10.0, 2.0, 12.0, 1)
        self._consumo(uow, linea, ciclo1, plan_a, c2, 5.0, 1.0, 6.0, 2)
        self._consumo(uow, linea, ciclo2, plan_a, c1, 100.0, 21.0, 121.0, 3)

        detalle = LineaConsumosUseCase(uow).detalle("1122334455")

        assert len(detalle) == 3
        assert {(d.ciclo, d.id_concepto) for d in detalle} == {
            (202610, "C01"),
            (202610, "C02"),
            (202611, "C01"),
        }

    def test_detalle_filtra_por_ciclo(self, uow):
        linea = uow.lineas.seed("1122334455")
        ciclo1 = uow.ciclos.seed(2026, 10)
        ciclo2 = uow.ciclos.seed(2026, 11)
        plan_a = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
        c1 = ConceptoEntity(id=1, id_concepto="C01", concepto="Concepto 1")
        self._consumo(uow, linea, ciclo1, plan_a, c1, 10.0, 2.0, 12.0, 1)
        self._consumo(uow, linea, ciclo2, plan_a, c1, 100.0, 21.0, 121.0, 3)

        detalle = LineaConsumosUseCase(uow).detalle("1122334455", ciclo_id=ciclo1.id)

        assert len(detalle) == 1
        assert detalle[0].ciclo == 202610
        assert detalle[0].bruto == 12.0

    def test_linea_inexistente(self, uow):
        with pytest.raises(LineaNoEncontradaError):
            LineaConsumosUseCase(uow).resumen("9999999999")
