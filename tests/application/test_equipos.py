"""Tests de application/use_cases/equipos.py con FakeUnitOfWork (sin Postgres)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from fact_claro_api.application.use_cases.equipos import (
    AgregarCuotaEquipoUseCase,
    CrearCuotasUseCase,
    EditarCuotaEquipoUseCase,
    EliminarCuotaEquipoUseCase,
    GuardarCuotasEquipoUseCase,
    ListarCuotasEquipoUseCase,
    ListarEquiposResumenUseCase,
    NuevoEquipoUseCase,
    RecalcularCuotasEquipoUseCase,
)
from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import (
    CuotaEquipoCreate,
    CuotaEquipoGuardarItemCreate,
    CuotaEquipoMontoCreate,
    EquipoCreate,
    LineaCreate,
)
from fact_claro_api.domain.dto.edit import CuotaEquipoEdit
from fact_claro_api.domain.entities import (
    CicloEntity,
    CobranzaEntity,
    EquipoEntity,
    LineaEntity,
)
from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CuotaEquipoCicloCerradoError,
    CuotaEquipoCondicionInvalidaError,
    CuotaEquipoNoEncontradaError,
    CuotaEquipoRestanteNegativoError,
    CuotaEquipoSinCuotasNoPagadasError,
    CuotaEquipoYaExistenError,
    EquipoCondicionInvalidaError,
    EquipoIncompletoParaCuotasError,
    EquipoNoEncontradoError,
)
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


EQUIPO_ID = 10


def _seed_equipo(
    uow: FakeUnitOfWork, *, condicion: CondicionEnum = CondicionEnum.NO_EXISTE
) -> EquipoEntity:
    """Equipo id=10 con cobranza y condición, listo para operar cuotas."""
    equipo = EquipoEntity(
        id=EQUIPO_ID,
        linea=LineaEntity(id=1, nro_linea="1122334455"),
        descripcion="iPhone 15",
        cobranza=CobranzaEntity(id=1, cod_cobranza="COB01"),
        condicion=condicion,
        aniomes_primera_cuota=202601,
    )
    uow.equipos.set_directo(equipo)
    return equipo


def _seed_ciclos(uow: FakeUnitOfWork, ams: list[int]) -> dict[int, CicloEntity]:
    return {am: uow.ciclos.seed(am // 100, am % 100) for am in ams}


def _cuotas_ordenadas(uow: FakeUnitOfWork, equipo_id: int) -> list:
    return sorted(
        uow.cuota_equipos.get_cuotas(equipo_id=equipo_id),
        key=lambda c: c.ciclo.anio * 100 + c.ciclo.mes,
    )


def _monto(valor: float) -> Decimal:
    """Monto a 2 decimales desde el float del fake (sin ruido binario)."""
    return Decimal(str(valor)).quantize(Decimal("0.01"))


def _seed_cuota(
    uow: FakeUnitOfWork,
    ciclo_id: int,
    nro_cuota: int,
    *,
    neto: str = "100.00",
    impuestos: str = "21.00",
    bruto: str = "121.00",
) -> None:
    uow.cuota_equipos.add(
        CuotaEquipoCreate(
            equipo_id=EQUIPO_ID,
            ciclo_id=ciclo_id,
            cobranza_id=1,
            condicion=CondicionEnum.NO_EXISTE,
            nro_cuota=nro_cuota,
            monto_cuota_neto=Decimal(neto),
            monto_cuota_impuestos=Decimal(impuestos),
            monto_cuota_bruto=Decimal(bruto),
        )
    )


class _CicloRepoSpy:
    """Fake de ciclos que registra los lookups usados por el use case.

    Sirve para probar que la resolución de ciclos es un único lookup batch y
    no un N+1 (una consulta por cuota). El resto de los métodos los resuelve
    el fake real.
    """

    def __init__(self, repo):
        self._repo = repo
        self.calls_x_id: list[int] = []
        self.calls_x_keys: list[tuple[int, int]] = []
        self.calls_x_ids: list[list[int]] = []
        self.calls_x_keys_batch: list[list[tuple[int, int]]] = []

    def __getattr__(self, nombre):
        return getattr(self._repo, nombre)

    def get_x_id(self, id: int):
        self.calls_x_id.append(id)
        return self._repo.get_x_id(id)

    def get_x_keys(self, anio: int, mes: int):
        self.calls_x_keys.append((anio, mes))
        return self._repo.get_x_keys(anio=anio, mes=mes)

    def get_x_ids(self, ids: list[int]):
        self.calls_x_ids.append(list(ids))
        return self._repo.get_x_ids(ids)

    def get_x_keys_batch(self, keys: list[tuple[int, int]]):
        self.calls_x_keys_batch.append(list(keys))
        return self._repo.get_x_keys_batch(keys)


class TestNuevoEquipo:
    def test_crea_equipo_con_linea_y_primera_cuota_solamente(self, uow):
        # Seed linea para que exista
        uow.lineas.add(LineaCreate(nro_linea="1122334455"))

        resultado = NuevoEquipoUseCase(uow).execute(
            EquipoCreate(
                linea_id=1, descripcion="iPhone 15", aniomes_primera_cuota=202601
            )
        )

        assert resultado.descripcion == "iPhone 15"
        assert resultado.aniomes_primera_cuota == 202601
        # Las cuotas se generan después, en otro use case.
        assert resultado.cant_cuotas is None
        assert resultado.aniomes_ultima_cuota is None
        assert uow.committed is True

    def test_rechaza_equipo_con_condicion_ese(self, uow):
        # model_construct saltea la validación del DTO para llegar al
        # use case: el validator de EquipoCreate ya bloquea la ESE al
        # construir el DTO (cubierto en TestReglasCondicionDtos).
        uow.lineas.add(LineaCreate(nro_linea="1122334455"))
        equipo = EquipoCreate.model_construct(
            linea_id=1,
            descripcion="iPhone 15",
            aniomes_primera_cuota=202601,
            condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES,
        )

        with pytest.raises(EquipoCondicionInvalidaError):
            NuevoEquipoUseCase(uow).execute(equipo)


class TestNuevoEquipoConCuotasUniformes:
    """S3/S4/S5/S6: el alta genera N cuotas, uniformes o editadas."""

    def _seed_linea_cobranza(self, uow) -> tuple[int, int]:
        cobranza = uow.cobranzas.seed("COB01", "Cobranza 1")
        linea = uow.lineas.add(LineaCreate(nro_linea="1122334455"))
        return linea.id, cobranza.id

    def _equipo_create(
        self, linea_id: int, cobranza_id: int, **overrides
    ) -> EquipoCreate:
        base = {
            "linea_id": linea_id,
            "descripcion": "iPhone 15",
            "cobranza_id": cobranza_id,
            "condicion": CondicionEnum.SM,
            "aniomes_primera_cuota": 202601,
            "valor_equipo_neto": 300.0,
            "valor_equipo_impuestos": 63.0,
            "valor_equipo_bruto": 363.0,
            "cant_cuotas": 3,
        }
        base.update(overrides)
        return EquipoCreate(**base)

    def test_genera_n_cuotas_uniformes_en_ciclos_consecutivos(self, uow):
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        for mes in (1, 2, 3):
            uow.ciclos.seed(2026, mes)

        creado = NuevoEquipoUseCase(uow).execute(
            self._equipo_create(linea_id, cobranza_id)
        )

        cuotas = sorted(
            uow.cuota_equipos.get_cuotas(equipo_id=creado.id),
            key=lambda c: c.ciclo.anio * 100 + c.ciclo.mes,
        )
        assert [c.nro_cuota for c in cuotas] == [1, 2, 3]
        assert [c.ciclo.anio * 100 + c.ciclo.mes for c in cuotas] == [
            202601,
            202602,
            202603,
        ]
        assert [c.monto_cuota_neto for c in cuotas] == [100.0, 100.0, 100.0]
        assert [c.monto_cuota_impuestos for c in cuotas] == [21.0, 21.0, 21.0]
        assert [c.monto_cuota_bruto for c in cuotas] == [121.0, 121.0, 121.0]
        # Cobranza y condición se derivan del equipo, no del input de la cuota.
        assert all(c.equipo.cobranza.id == cobranza_id for c in cuotas)
        # Agregados del equipo y una sola transacción confirmada.
        assert creado.cant_cuotas == 3
        assert creado.aniomes_ultima_cuota == 202603
        assert uow.commit_count == 1

    def test_division_no_exacta_ajusta_la_primera_cuota(self, uow):
        """S4: no divisible ya no bloquea; la cuota 1 absorbe la diferencia."""
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        for mes in (1, 2, 3):
            uow.ciclos.seed(2026, mes)

        creado = NuevoEquipoUseCase(uow).execute(
            self._equipo_create(
                linea_id,
                cobranza_id,
                valor_equipo_neto=100.0,
                valor_equipo_impuestos=21.01,
                valor_equipo_bruto=121.01,
            )
        )

        cuotas = _cuotas_ordenadas(uow, creado.id)
        assert [c.nro_cuota for c in cuotas] == [1, 2, 3]
        assert [_monto(c.monto_cuota_neto) for c in cuotas] == [
            Decimal("33.34"),
            Decimal("33.33"),
            Decimal("33.33"),
        ]
        assert [_monto(c.monto_cuota_impuestos) for c in cuotas] == [
            Decimal("7.01"),
            Decimal("7.00"),
            Decimal("7.00"),
        ]
        assert [_monto(c.monto_cuota_bruto) for c in cuotas] == [
            Decimal("40.35"),
            Decimal("40.33"),
            Decimal("40.33"),
        ]
        # La suma de cada concepto cuadra exacto con el total (S4).
        assert sum(_monto(c.monto_cuota_neto) for c in cuotas) == Decimal("100.00")
        assert sum(_monto(c.monto_cuota_impuestos) for c in cuotas) == Decimal("21.01")
        assert sum(_monto(c.monto_cuota_bruto) for c in cuotas) == Decimal("121.01")
        assert creado.cant_cuotas == 3
        assert creado.aniomes_ultima_cuota == 202603
        assert uow.commit_count == 1

    def test_cuotas_editadas_se_guardan_sin_recalcular(self, uow):
        """S6: si llegan las cuotas editadas, se usan esos montos tal cual."""
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        for mes in (1, 2, 3):
            uow.ciclos.seed(2026, mes)
        montos = [
            (Decimal("90.00"), Decimal("18.90"), Decimal("108.90")),
            (Decimal("105.00"), Decimal("22.05"), Decimal("127.05")),
            (Decimal("105.00"), Decimal("22.05"), Decimal("127.05")),
        ]

        creado = NuevoEquipoUseCase(uow).execute(
            self._equipo_create(
                linea_id,
                cobranza_id,
                cuotas=[
                    CuotaEquipoMontoCreate(
                        monto_cuota_neto=neto,
                        monto_cuota_impuestos=impuestos,
                        monto_cuota_bruto=bruto,
                    )
                    for neto, impuestos, bruto in montos
                ],
            )
        )

        cuotas = _cuotas_ordenadas(uow, creado.id)
        assert [c.nro_cuota for c in cuotas] == [1, 2, 3]
        assert [c.ciclo.anio * 100 + c.ciclo.mes for c in cuotas] == [
            202601,
            202602,
            202603,
        ]
        assert [
            (_monto(c.monto_cuota_neto), _monto(c.monto_cuota_bruto)) for c in cuotas
        ] == [(m[0], m[2]) for m in montos]
        assert [
            _monto(c.monto_cuota_impuestos) for c in cuotas
        ] == [m[1] for m in montos]
        assert creado.cant_cuotas == 3
        assert creado.aniomes_ultima_cuota == 202603
        assert uow.commit_count == 1

    def test_cuotas_editadas_definen_la_cantidad(self, uow):
        """Con `cuotas`, N = len(cuotas) y `cant_cuotas` del body se ignora."""
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        for mes in (1, 2):
            uow.ciclos.seed(2026, mes)

        creado = NuevoEquipoUseCase(uow).execute(
            self._equipo_create(
                linea_id,
                cobranza_id,
                cant_cuotas=5,
                cuotas=[
                    CuotaEquipoMontoCreate(
                        monto_cuota_neto=Decimal("50.00"),
                        monto_cuota_impuestos=Decimal("10.50"),
                        monto_cuota_bruto=Decimal("60.50"),
                    )
                    for _ in range(2)
                ],
            )
        )

        assert len(_cuotas_ordenadas(uow, creado.id)) == 2
        assert creado.cant_cuotas == 2
        assert creado.aniomes_ultima_cuota == 202602

    def test_cuotas_vacias_caen_en_la_generacion_uniforme(self, uow):
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        for mes in (1, 2, 3):
            uow.ciclos.seed(2026, mes)

        creado = NuevoEquipoUseCase(uow).execute(
            self._equipo_create(linea_id, cobranza_id, cuotas=[])
        )

        cuotas = _cuotas_ordenadas(uow, creado.id)
        assert [c.nro_cuota for c in cuotas] == [1, 2, 3]
        assert [_monto(c.monto_cuota_neto) for c in cuotas] == [Decimal("100.00")] * 3
        assert [_monto(c.monto_cuota_bruto) for c in cuotas] == [Decimal("121.00")] * 3
        assert creado.cant_cuotas == 3

    def test_sin_cant_cuotas_no_genera_cuotas(self, uow):
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)

        creado = NuevoEquipoUseCase(uow).execute(
            self._equipo_create(linea_id, cobranza_id, cant_cuotas=None)
        )

        assert uow.cuota_equipos.get_cuotas(equipo_id=creado.id) == []
        assert creado.cant_cuotas is None
        assert creado.aniomes_ultima_cuota is None
        assert uow.committed is True

    def test_falta_ciclo_futuro_falla_sin_crear_equipo(self, uow):
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        uow.ciclos.seed(2026, 1)

        with pytest.raises(ValueError) as exc:
            NuevoEquipoUseCase(uow).execute(self._equipo_create(linea_id, cobranza_id))

        assert str(exc.value) == "No existe ciclo para aniomes_cuota=202602"
        assert uow.equipos.get_equipos() == []
        assert uow.committed is False

    def test_resuelve_los_ciclos_consecutivos_en_un_solo_batch(self, uow):
        linea_id, cobranza_id = self._seed_linea_cobranza(uow)
        _seed_ciclos(uow, [202601, 202602, 202603])
        spy = _CicloRepoSpy(uow.ciclos)
        uow.ciclos = spy

        NuevoEquipoUseCase(uow).execute(
            self._equipo_create(linea_id, cobranza_id, cant_cuotas=3)
        )

        # Una sola consulta por los tres ciclos consecutivos.
        assert spy.calls_x_keys == []
        assert spy.calls_x_keys_batch == [[(2026, 1), (2026, 2), (2026, 3)]]

    def test_cant_cuotas_menor_a_uno_es_invalido(self):
        with pytest.raises(ValidationError):
            EquipoCreate(
                linea_id=1,
                descripcion="iPhone 15",
                aniomes_primera_cuota=202601,
                cant_cuotas=0,
            )


class TestCrearCuotas:
    def _equipo_completo(self, uow, **overrides) -> EquipoEntity:
        base = {
            "id": 1,
            "linea": LineaEntity(id=1, nro_linea="1122334455"),
            "descripcion": "iPhone 15",
            "cobranza": CobranzaEntity(id=1, cod_cobranza="COB01"),
            "condicion": CondicionEnum.SM,
            "aniomes_primera_cuota": 202601,
            "cant_cuotas": 3,
        }
        base.update(overrides)
        equipo = EquipoEntity(**base)
        uow.equipos.set_directo(equipo)
        for mes in (1, 2, 3):
            uow.ciclos.seed(2026, mes)
        return equipo

    def test_crea_cuotas_para_equipo_completo(self, uow):
        self._equipo_completo(uow)

        equipo_actualizado = CrearCuotasUseCase(uow).execute(
            equipo_id=1,
            cant_cuotas=3,
            monto_cuota_bruto=100.0,
            monto_cuota_neto=80.0,
            monto_cuota_impuestos=20.0,
        )

        assert len(uow.cuota_equipos.get_cuotas(equipo_id=1)) == 3
        assert uow.committed is True
        # Ahora sí quedan seteados en el equipo, tras crear las cuotas.
        assert equipo_actualizado.cant_cuotas == 3
        assert equipo_actualizado.aniomes_ultima_cuota == 202603

    def test_rechaza_equipo_inexistente(self, uow):
        with pytest.raises(EquipoNoEncontradoError):
            CrearCuotasUseCase(uow).execute(
                equipo_id=999,
                cant_cuotas=3,
                monto_cuota_bruto=100.0,
                monto_cuota_neto=80.0,
                monto_cuota_impuestos=20.0,
            )

    def test_rechaza_si_ya_tiene_cuotas(self, uow):
        self._equipo_completo(uow)
        CrearCuotasUseCase(uow).execute(
            equipo_id=1,
            cant_cuotas=1,
            monto_cuota_bruto=100.0,
            monto_cuota_neto=80.0,
            monto_cuota_impuestos=20.0,
        )

        with pytest.raises(CuotaEquipoYaExistenError):
            CrearCuotasUseCase(uow).execute(
                equipo_id=1,
                cant_cuotas=1,
                monto_cuota_bruto=100.0,
                monto_cuota_neto=80.0,
                monto_cuota_impuestos=20.0,
            )

    def test_rechaza_equipo_sin_cobranza_o_condicion(self, uow):
        self._equipo_completo(uow, cobranza=None)

        with pytest.raises(EquipoIncompletoParaCuotasError):
            CrearCuotasUseCase(uow).execute(
                equipo_id=1,
                cant_cuotas=3,
                monto_cuota_bruto=100.0,
                monto_cuota_neto=80.0,
                monto_cuota_impuestos=20.0,
            )

    def test_rechaza_cuotas_para_equipo_con_condicion_ese(self, uow):
        self._equipo_completo(uow, condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES)

        with pytest.raises(CuotaEquipoCondicionInvalidaError):
            CrearCuotasUseCase(uow).execute(
                equipo_id=1,
                cant_cuotas=3,
                monto_cuota_bruto=100.0,
                monto_cuota_neto=80.0,
                monto_cuota_impuestos=20.0,
            )


class TestReglasCondicionDtos:
    """Los DTOs de equipo/cuota rechazan la condición ESE en validación."""

    def test_equipo_create_rechaza_condicion_ese(self):
        with pytest.raises(ValidationError):
            EquipoCreate(
                linea_id=1,
                descripcion="iPhone 15",
                aniomes_primera_cuota=202601,
                condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES,
            )

    def test_cuota_equipo_create_rechaza_condicion_ese(self):
        with pytest.raises(ValidationError):
            CuotaEquipoCreate(
                equipo_id=1,
                ciclo_id=1,
                cobranza_id=1,
                condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES,
                nro_cuota=1,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )


class TestEditarCuotaEquipo:
    """CE-1: editar montos de una cuota existente sin tocar su PK."""

    def _equipo_con_cuota(self, uow: FakeUnitOfWork) -> int:
        _seed_equipo(uow)
        ciclo = uow.ciclos.seed(2026, 2)
        _seed_cuota(uow, ciclo.id, nro_cuota=2)
        return ciclo.id

    def test_actualiza_montos_sin_cambiar_pk(self, uow):
        ciclo_id = self._equipo_con_cuota(uow)

        resultado = EditarCuotaEquipoUseCase(uow).execute(
            CuotaEquipoEdit(
                equipo_id=EQUIPO_ID,
                ciclo_id=ciclo_id,
                nro_cuota=1,  # nro desincronizado a propósito: se pinea del persistido
                monto_cuota_neto=150.0,
                monto_cuota_impuestos=31.5,
                monto_cuota_bruto=181.5,
            )
        )

        assert resultado.nro_cuota == 2
        assert resultado.ciclo.id == ciclo_id
        assert resultado.monto_cuota_neto == 150.0
        assert resultado.monto_cuota_impuestos == 31.5
        assert resultado.monto_cuota_bruto == 181.5
        persistida = uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclo_id)
        assert persistida is not None
        assert persistida.nro_cuota == 2
        assert persistida.monto_cuota_neto == 150.0
        assert uow.committed is True

    def test_resincroniza_agregados_del_equipo(self, uow):
        ciclo_id = self._equipo_con_cuota(uow)

        EditarCuotaEquipoUseCase(uow).execute(
            CuotaEquipoEdit(
                equipo_id=EQUIPO_ID,
                ciclo_id=ciclo_id,
                nro_cuota=2,
                monto_cuota_neto=150.0,
                monto_cuota_impuestos=31.5,
                monto_cuota_bruto=181.5,
            )
        )

        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo is not None
        assert equipo.cant_cuotas == 1
        assert equipo.aniomes_ultima_cuota == 202602

    def test_cuota_inexistente_error(self, uow):
        _seed_equipo(uow)

        with pytest.raises(CuotaEquipoNoEncontradaError):
            EditarCuotaEquipoUseCase(uow).execute(
                CuotaEquipoEdit(
                    equipo_id=EQUIPO_ID,
                    ciclo_id=202699,
                    nro_cuota=1,
                    monto_cuota_neto=150.0,
                    monto_cuota_impuestos=31.5,
                    monto_cuota_bruto=181.5,
                )
            )

    def test_ciclo_cerrado_error(self, uow):
        ciclo_id = self._equipo_con_cuota(uow)
        uow.cierres.seed(uow.ciclos.get_x_id(ciclo_id), vigente=True)

        with pytest.raises(CuotaEquipoCicloCerradoError):
            EditarCuotaEquipoUseCase(uow).execute(
                CuotaEquipoEdit(
                    equipo_id=EQUIPO_ID,
                    ciclo_id=ciclo_id,
                    nro_cuota=2,
                    monto_cuota_neto=150.0,
                    monto_cuota_impuestos=31.5,
                    monto_cuota_bruto=181.5,
                )
            )


class TestListarCuotasEquipo:
    """Lectura de cuotas: `pagada` por cierre vigente y orden (ciclo, nro)."""

    def test_lista_ordenada_con_pagada_y_cant_cuotas_del_equipo(self, uow):
        _seed_equipo(uow)
        # `cant_cuotas` sale del equipo, no de la cantidad de cuotas cargadas.
        uow.equipos.set_directo(
            uow.equipos.get_x_id(EQUIPO_ID).model_copy(update={"cant_cuotas": 2})
        )
        ciclos = _seed_ciclos(uow, [202603, 202601, 202602])
        _seed_cuota(uow, ciclos[202603].id, 3)
        _seed_cuota(uow, ciclos[202601].id, 1)
        _seed_cuota(uow, ciclos[202602].id, 2)
        uow.cierres.seed(ciclos[202602], vigente=True)

        detalle = ListarCuotasEquipoUseCase(uow).execute(EQUIPO_ID)

        assert [c.ciclo for c in detalle] == [202601, 202602, 202603]
        assert [c.nro_cuota for c in detalle] == [1, 2, 3]
        assert [c.pagada for c in detalle] == [False, True, False]
        assert [c.cant_cuotas for c in detalle] == [2, 2, 2]
        assert [c.neto for c in detalle] == [100.0, 100.0, 100.0]


class TestRecalcularCuotasEquipo:
    """S8: reparte el total del equipo entre las cuotas NO pagadas."""

    def _equipo_con_totales(
        self,
        uow: FakeUnitOfWork,
        *,
        neto: float,
        impuestos: float,
        bruto: float,
    ) -> EquipoEntity:
        equipo = EquipoEntity(
            id=EQUIPO_ID,
            linea=LineaEntity(id=1, nro_linea="1122334455"),
            descripcion="iPhone 15",
            cobranza=CobranzaEntity(id=1, cod_cobranza="COB01"),
            condicion=CondicionEnum.NO_EXISTE,
            aniomes_primera_cuota=202601,
            cant_cuotas=3,
            aniomes_ultima_cuota=202603,
            valor_equipo_neto=neto,
            valor_equipo_impuestos=impuestos,
            valor_equipo_bruto=bruto,
        )
        uow.equipos.set_directo(equipo)
        return equipo

    def _seed_tres_cuotas(self, uow: FakeUnitOfWork) -> dict[int, CicloEntity]:
        ciclos = _seed_ciclos(uow, [202601, 202602, 202603])
        for nro, am in ((1, 202601), (2, 202602), (3, 202603)):
            _seed_cuota(uow, ciclos[am].id, nro)
        return ciclos

    def test_recalcula_las_no_pagadas_y_deja_intacta_la_pagada(self, uow):
        self._equipo_con_totales(uow, neto=300.01, impuestos=63.00, bruto=363.01)
        ciclos = self._seed_tres_cuotas(uow)
        uow.cierres.seed(ciclos[202601], vigente=True)

        detalle = RecalcularCuotasEquipoUseCase(uow).execute(EQUIPO_ID)

        # Misma forma y orden que ListarCuotasEquipoUseCase.
        assert [c.ciclo for c in detalle] == [202601, 202602, 202603]
        assert [c.nro_cuota for c in detalle] == [1, 2, 3]
        assert [c.pagada for c in detalle] == [True, False, False]
        assert [c.cant_cuotas for c in detalle] == [3, 3, 3]
        por_nro = {c.nro_cuota: c for c in detalle}
        # La pagada no se toca (ni montos ni nro_cuota).
        assert (por_nro[1].neto, por_nro[1].impuestos, por_nro[1].bruto) == (
            100.0,
            21.0,
            121.0,
        )
        # restante = total - pagadas, repartido entre las 2 no pagadas.
        assert (por_nro[2].neto, por_nro[2].impuestos, por_nro[2].bruto) == (
            100.01,
            21.0,
            121.01,
        )
        assert (por_nro[3].neto, por_nro[3].impuestos, por_nro[3].bruto) == (
            100.0,
            21.0,
            121.0,
        )
        no_pagadas = _cuotas_ordenadas(uow, EQUIPO_ID)[1:]
        assert sum(_monto(c.monto_cuota_neto) for c in no_pagadas) == Decimal("200.01")
        assert sum(
            _monto(c.monto_cuota_impuestos) for c in no_pagadas
        ) == Decimal("42.00")
        assert sum(_monto(c.monto_cuota_bruto) for c in no_pagadas) == Decimal("242.01")
        # Una sola transacción y los agregados del equipo no cambian.
        assert uow.commit_count == 1
        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo.cant_cuotas == 3
        assert equipo.aniomes_ultima_cuota == 202603

    def test_primera_no_pagada_absorbe_el_resto(self, uow):
        self._equipo_con_totales(uow, neto=250.01, impuestos=52.50, bruto=302.51)
        ciclos = self._seed_tres_cuotas(uow)
        # La pagada es la del medio: la primera NO pagada sigue siendo 202601.
        uow.cierres.seed(ciclos[202602], vigente=True)

        detalle = RecalcularCuotasEquipoUseCase(uow).execute(EQUIPO_ID)

        por_nro = {c.nro_cuota: c for c in detalle}
        assert (por_nro[1].neto, por_nro[1].impuestos, por_nro[1].bruto) == (
            75.01,
            15.75,
            90.76,
        )
        assert (por_nro[3].neto, por_nro[3].impuestos, por_nro[3].bruto) == (
            75.0,
            15.75,
            90.75,
        )
        assert (por_nro[2].neto, por_nro[2].impuestos, por_nro[2].bruto) == (
            100.0,
            21.0,
            121.0,
        )
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202602].id).nro_cuota == 2

    def test_restante_negativo_error_sin_tocar_nada(self, uow):
        self._equipo_con_totales(uow, neto=50.00, impuestos=10.50, bruto=60.50)
        ciclos = _seed_ciclos(uow, [202601, 202602])
        _seed_cuota(uow, ciclos[202601].id, 1)
        _seed_cuota(uow, ciclos[202602].id, 2)
        uow.cierres.seed(ciclos[202601], vigente=True)

        with pytest.raises(CuotaEquipoRestanteNegativoError):
            RecalcularCuotasEquipoUseCase(uow).execute(EQUIPO_ID)

        assert [
            (_monto(c.monto_cuota_neto), _monto(c.monto_cuota_bruto))
            for c in _cuotas_ordenadas(uow, EQUIPO_ID)
        ] == [(Decimal("100.00"), Decimal("121.00"))] * 2
        assert uow.committed is False

    def test_sin_cuotas_no_pagadas_error(self, uow):
        self._equipo_con_totales(uow, neto=100.00, impuestos=21.00, bruto=121.00)
        ciclos = _seed_ciclos(uow, [202601])
        _seed_cuota(uow, ciclos[202601].id, 1)
        uow.cierres.seed(ciclos[202601], vigente=True)

        with pytest.raises(CuotaEquipoSinCuotasNoPagadasError):
            RecalcularCuotasEquipoUseCase(uow).execute(EQUIPO_ID)

        assert uow.committed is False

    def test_equipo_inexistente_error(self, uow):
        with pytest.raises(EquipoNoEncontradoError):
            RecalcularCuotasEquipoUseCase(uow).execute(999)


class TestAgregarCuotaEquipo:
    """CE-2: alta de una cuota con renumeración contigua."""

    def _agregar(
        self,
        uow: FakeUnitOfWork,
        ciclo_id: int,
        *,
        neto: str = "200.00",
        impuestos: str = "42.00",
        bruto: str = "242.00",
    ):
        return AgregarCuotaEquipoUseCase(uow).execute(
            equipo_id=EQUIPO_ID,
            ciclo_id=ciclo_id,
            monto_cuota_neto=Decimal(neto),
            monto_cuota_impuestos=Decimal(impuestos),
            monto_cuota_bruto=Decimal(bruto),
        )

    def test_agrega_en_ciclo_posterior_con_nro_contiguo(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202601, 202602, 202603])
        _seed_cuota(uow, ciclos[202601].id, 1)
        _seed_cuota(uow, ciclos[202602].id, 2)

        resultado = self._agregar(uow, ciclos[202603].id)

        assert resultado.nro_cuota == 3
        assert resultado.monto_cuota_bruto == 242.0
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202603].id).nro_cuota == 3
        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo.cant_cuotas == 3
        assert equipo.aniomes_ultima_cuota == 202603
        assert uow.committed is True

    def test_agrega_en_ciclo_anterior_renumera(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202601, 202602, 202603])
        _seed_cuota(uow, ciclos[202602].id, 1)
        _seed_cuota(uow, ciclos[202603].id, 2)

        resultado = self._agregar(uow, ciclos[202601].id)

        assert resultado.nro_cuota == 1
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202601].id).nro_cuota == 1
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202602].id).nro_cuota == 2
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202603].id).nro_cuota == 3

    def test_ciclo_desconocido_error(self, uow):
        _seed_equipo(uow)

        with pytest.raises(CicloNoEncontradoError):
            self._agregar(uow, 209999)

    def test_ciclo_duplicado_error(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202602])
        _seed_cuota(uow, ciclos[202602].id, 1)

        with pytest.raises(CuotaEquipoYaExistenError):
            self._agregar(uow, ciclos[202602].id)

    def test_monto_negativo_error(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202603])

        with pytest.raises(ValueError):
            self._agregar(uow, ciclos[202603].id, neto="-10.00")

    def test_condicion_ese_error(self, uow):
        _seed_equipo(uow, condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES)
        ciclos = _seed_ciclos(uow, [202603])

        with pytest.raises(CuotaEquipoCondicionInvalidaError):
            self._agregar(uow, ciclos[202603].id)

    def test_ciclo_cerrado_error(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202603])
        uow.cierres.seed(ciclos[202603], vigente=True)

        with pytest.raises(CuotaEquipoCicloCerradoError):
            self._agregar(uow, ciclos[202603].id)


class TestEliminarCuotaEquipo:
    """CE-3: baja de una cuota con renumeración ascendente."""

    def test_elimina_cuota_intermedia_renumera_ascendente(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202601, 202602, 202603])
        _seed_cuota(uow, ciclos[202601].id, 1)
        _seed_cuota(uow, ciclos[202602].id, 2)
        _seed_cuota(uow, ciclos[202603].id, 3)

        EliminarCuotaEquipoUseCase(uow).execute(EQUIPO_ID, ciclos[202602].id)

        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202602].id) is None
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202601].id).nro_cuota == 1
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202603].id).nro_cuota == 2
        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo.cant_cuotas == 2
        assert equipo.aniomes_ultima_cuota == 202603
        assert uow.committed is True

    def test_elimina_ultima_cuota_limpia_agregados(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202601])
        _seed_cuota(uow, ciclos[202601].id, 1)

        EliminarCuotaEquipoUseCase(uow).execute(EQUIPO_ID, ciclos[202601].id)

        assert uow.cuota_equipos.get_cuotas(equipo_id=EQUIPO_ID) == []
        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo.cant_cuotas is None
        assert equipo.aniomes_ultima_cuota is None

    def test_cuota_inexistente_error(self, uow):
        _seed_equipo(uow)

        with pytest.raises(CuotaEquipoNoEncontradaError):
            EliminarCuotaEquipoUseCase(uow).execute(EQUIPO_ID, 202699)

    def test_ciclo_cerrado_error(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202601])
        _seed_cuota(uow, ciclos[202601].id, 1)
        uow.cierres.seed(ciclos[202601], vigente=True)

        with pytest.raises(CuotaEquipoCicloCerradoError):
            EliminarCuotaEquipoUseCase(uow).execute(EQUIPO_ID, ciclos[202601].id)


def _item_guardar(
    ciclo_id: int,
    *,
    neto: str = "100.00",
    impuestos: str = "21.00",
    bruto: str = "121.00",
) -> CuotaEquipoGuardarItemCreate:
    """Item del "Guardar" del formulario de cuotas (S9)."""
    return CuotaEquipoGuardarItemCreate(
        ciclo_id=ciclo_id,
        monto_cuota_neto=Decimal(neto),
        monto_cuota_impuestos=Decimal(impuestos),
        monto_cuota_bruto=Decimal(bruto),
    )


class TestGuardarCuotasEquipo:
    """S9: el "Guardar" del form reemplaza TODAS las cuotas no pagadas.

    Las pagadas (ciclo con cierre vigente) quedan intactas y la numeración
    final es 1..N por orden de periodo, en una sola transacción.
    """

    AMS = (202601, 202602, 202603, 202604, 202605, 202607)

    def _equipo_con_dos_pagadas_y_dos_no(
        self, uow: FakeUnitOfWork
    ) -> dict[int, CicloEntity]:
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, list(self.AMS))
        for am, nro in ((202601, 1), (202602, 2), (202603, 3), (202604, 4)):
            _seed_cuota(uow, ciclos[am].id, nro)
        # Pagadas: 202601 y 202602.
        uow.cierres.seed(ciclos[202601], vigente=True)
        uow.cierres.seed(ciclos[202602], vigente=True)
        return ciclos

    def _estado_cuotas(self, uow: FakeUnitOfWork) -> list[tuple]:
        return [
            (
                c.ciclo.id,
                c.nro_cuota,
                _monto(c.monto_cuota_neto),
                _monto(c.monto_cuota_impuestos),
                _monto(c.monto_cuota_bruto),
            )
            for c in _cuotas_ordenadas(uow, EQUIPO_ID)
        ]

    def test_reemplaza_no_pagadas_y_renumera_todo_por_periodo(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)

        detalle = GuardarCuotasEquipoUseCase(uow).execute(
            EQUIPO_ID,
            [
                _item_guardar(ciclos[202607].id),
                _item_guardar(ciclos[202603].id),
                _item_guardar(ciclos[202605].id),
            ],
        )

        cuotas = _cuotas_ordenadas(uow, EQUIPO_ID)
        assert [c.ciclo.anio * 100 + c.ciclo.mes for c in cuotas] == [
            202601,
            202602,
            202603,
            202605,
            202607,
        ]
        assert [c.nro_cuota for c in cuotas] == [1, 2, 3, 4, 5]
        # La 202604 (no pagada) se fue: sólo quedan las dos pagadas + las nuevas.
        assert [c.ciclo.id for c in cuotas[:2]] == [
            ciclos[202601].id,
            ciclos[202602].id,
        ]
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202604].id) is None
        # Detalle devuelto: misma forma que ListarCuotasEquipoUseCase.
        assert [c.ciclo for c in detalle] == [202601, 202602, 202603, 202605, 202607]
        assert [c.nro_cuota for c in detalle] == [1, 2, 3, 4, 5]
        assert [c.pagada for c in detalle] == [True, True, False, False, False]
        assert [c.cant_cuotas for c in detalle] == [5] * 5
        # Agregados sincronizados y una sola transacción.
        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo.cant_cuotas == 5
        assert equipo.aniomes_ultima_cuota == 202607
        assert uow.commit_count == 1

    def test_pagadas_quedan_intactas_y_montos_exactos_sin_recalcular(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)

        GuardarCuotasEquipoUseCase(uow).execute(
            EQUIPO_ID,
            [
                _item_guardar(
                    ciclos[202603].id, neto="90.01", impuestos="18.9", bruto="108.91"
                ),
                _item_guardar(
                    ciclos[202605].id, neto="111.11", impuestos="2.22", bruto="113.33"
                ),
                _item_guardar(
                    ciclos[202607].id, neto="0.00", impuestos="0.00", bruto="0.00"
                ),
            ],
        )

        por_am = {
            c.ciclo.anio * 100 + c.ciclo.mes: c
            for c in _cuotas_ordenadas(uow, EQUIPO_ID)
        }
        # Pagadas: montos originales, sin recalcular nada.
        for am in (202601, 202602):
            assert (
                _monto(por_am[am].monto_cuota_neto),
                _monto(por_am[am].monto_cuota_impuestos),
                _monto(por_am[am].monto_cuota_bruto),
            ) == (Decimal("100.00"), Decimal("21.00"), Decimal("121.00"))
        # Nuevas: montos tal cual vinieron (no son uniformes).
        assert (
            _monto(por_am[202603].monto_cuota_neto),
            _monto(por_am[202603].monto_cuota_impuestos),
            _monto(por_am[202603].monto_cuota_bruto),
        ) == (Decimal("90.01"), Decimal("18.90"), Decimal("108.91"))
        assert (
            _monto(por_am[202605].monto_cuota_neto),
            _monto(por_am[202605].monto_cuota_impuestos),
            _monto(por_am[202605].monto_cuota_bruto),
        ) == (Decimal("111.11"), Decimal("2.22"), Decimal("113.33"))
        assert (
            _monto(por_am[202607].monto_cuota_neto),
            _monto(por_am[202607].monto_cuota_bruto),
        ) == (Decimal("0.00"), Decimal("0.00"))

    def test_lista_vacia_borra_las_no_pagadas(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)

        detalle = GuardarCuotasEquipoUseCase(uow).execute(EQUIPO_ID, [])

        assert [c.ciclo for c in detalle] == [202601, 202602]
        assert [c.nro_cuota for c in detalle] == [1, 2]
        assert [c.pagada for c in detalle] == [True, True]
        equipo = uow.equipos.get_x_id(EQUIPO_ID)
        assert equipo.cant_cuotas == 2
        assert equipo.aniomes_ultima_cuota == 202602
        assert uow.cuota_equipos.get_x_id(EQUIPO_ID, ciclos[202603].id) is None
        assert uow.commit_count == 1

    def test_ciclo_cerrado_en_el_body_error_sin_tocar_nada(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)
        antes = self._estado_cuotas(uow)

        with pytest.raises(CuotaEquipoCicloCerradoError):
            GuardarCuotasEquipoUseCase(uow).execute(
                EQUIPO_ID, [_item_guardar(ciclos[202601].id)]
            )

        assert self._estado_cuotas(uow) == antes
        assert uow.committed is False

    def test_resuelve_los_ciclos_en_un_solo_batch(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)
        spy = _CicloRepoSpy(uow.ciclos)
        uow.ciclos = spy
        ids = [ciclos[202607].id, ciclos[202603].id, ciclos[202605].id]

        GuardarCuotasEquipoUseCase(uow).execute(
            EQUIPO_ID, [_item_guardar(ciclo_id) for ciclo_id in ids]
        )

        assert spy.calls_x_id == []
        assert spy.calls_x_ids == [ids]

    def test_el_orden_de_validacion_por_item_no_cambia(self, uow):
        # Ciclo inexistente ANTES de uno cerrado: gana el inexistente, igual
        # que resolviendo los ciclos cuota por cuota en el orden de la lista.
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)
        antes = self._estado_cuotas(uow)

        with pytest.raises(CicloNoEncontradoError):
            GuardarCuotasEquipoUseCase(uow).execute(
                EQUIPO_ID,
                [_item_guardar(209999), _item_guardar(ciclos[202601].id)],
            )

        assert self._estado_cuotas(uow) == antes
        assert uow.committed is False

    def test_ciclo_duplicado_error_sin_tocar_nada(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)
        antes = self._estado_cuotas(uow)

        with pytest.raises(ValueError) as exc:
            GuardarCuotasEquipoUseCase(uow).execute(
                EQUIPO_ID,
                [
                    _item_guardar(ciclos[202603].id),
                    _item_guardar(ciclos[202603].id),
                ],
            )

        assert str(exc.value) == (
            f"El ciclo id={ciclos[202603].id} está repetido en la lista de cuotas"
        )
        assert self._estado_cuotas(uow) == antes
        assert uow.committed is False

    def test_monto_negativo_error_sin_tocar_nada(self, uow):
        ciclos = self._equipo_con_dos_pagadas_y_dos_no(uow)
        antes = self._estado_cuotas(uow)

        with pytest.raises(ValueError) as exc:
            GuardarCuotasEquipoUseCase(uow).execute(
                EQUIPO_ID, [_item_guardar(ciclos[202603].id, neto="-0.01")]
            )

        assert str(exc.value) == "Los montos de la cuota no pueden ser negativos"
        assert self._estado_cuotas(uow) == antes
        assert uow.committed is False

    def test_ciclo_inexistente_error_sin_tocar_nada(self, uow):
        self._equipo_con_dos_pagadas_y_dos_no(uow)
        antes = self._estado_cuotas(uow)

        with pytest.raises(CicloNoEncontradoError):
            GuardarCuotasEquipoUseCase(uow).execute(EQUIPO_ID, [_item_guardar(209999)])

        assert self._estado_cuotas(uow) == antes
        assert uow.committed is False

    def test_equipo_inexistente_error(self, uow):
        with pytest.raises(EquipoNoEncontradoError):
            GuardarCuotasEquipoUseCase(uow).execute(999, [])

    def test_equipo_sin_cobranza_error(self, uow):
        uow.equipos.set_directo(
            EquipoEntity(
                id=EQUIPO_ID,
                linea=LineaEntity(id=1, nro_linea="1122334455"),
                descripcion="iPhone 15",
                condicion=CondicionEnum.NO_EXISTE,
                aniomes_primera_cuota=202601,
            )
        )
        ciclos = _seed_ciclos(uow, [202601])

        with pytest.raises(EquipoIncompletoParaCuotasError):
            GuardarCuotasEquipoUseCase(uow).execute(
                EQUIPO_ID, [_item_guardar(ciclos[202601].id)]
            )

        assert uow.cuota_equipos.get_cuotas(equipo_id=EQUIPO_ID) == []
        assert uow.committed is False

    def test_condicion_ese_error(self, uow):
        _seed_equipo(uow, condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES)
        ciclos = _seed_ciclos(uow, [202601])

        with pytest.raises(CuotaEquipoCondicionInvalidaError):
            GuardarCuotasEquipoUseCase(uow).execute(
                EQUIPO_ID, [_item_guardar(ciclos[202601].id)]
            )

        assert uow.cuota_equipos.get_cuotas(equipo_id=EQUIPO_ID) == []
        assert uow.committed is False


class TestListarEquiposResumenUseCase:
    def test_resumen_con_nro_linea_y_valores(self, uow):
        uow.equipos.set_directo(
            EquipoEntity(
                id=20,
                linea=LineaEntity(id=2, nro_linea="1122334455"),
                descripcion="iPhone 15",
                aniomes_primera_cuota=202601,
                valor_equipo_bruto=500.0,
            )
        )

        resumenes = ListarEquiposResumenUseCase(uow).execute()

        assert len(resumenes) == 1
        r = resumenes[0]
        assert r.nro_linea == "1122334455"
        assert r.descripcion == "iPhone 15"
        assert r.aniomes_primera_cuota == 202601
        assert r.valor_bruto == 500.0
        assert r.valor_cuota_bruto is None

    def test_valor_cuota_bruto_del_primer_ciclo(self, uow):
        _seed_equipo(uow)
        ciclos = _seed_ciclos(uow, [202601])
        _seed_cuota(uow, ciclos[202601].id, nro_cuota=1, bruto="150.00")

        resumen = ListarEquiposResumenUseCase(uow).execute()[0]

        assert resumen.valor_cuota_bruto == 150.0

    def test_filtra_por_nro_linea_like(self, uow):
        uow.equipos.set_directo(
            EquipoEntity(
                id=30,
                linea=LineaEntity(id=3, nro_linea="1111111111"),
                descripcion="Equipo A",
                aniomes_primera_cuota=202601,
            )
        )
        uow.equipos.set_directo(
            EquipoEntity(
                id=31,
                linea=LineaEntity(id=4, nro_linea="2222222222"),
                descripcion="Equipo B",
                aniomes_primera_cuota=202601,
            )
        )

        resumenes = ListarEquiposResumenUseCase(uow).execute(nro_linea_like="111")

        assert [r.id for r in resumenes] == [30]
