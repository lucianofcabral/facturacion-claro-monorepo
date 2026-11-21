"""Tests de application/use_cases/equipos.py con FakeUnitOfWork (sin Postgres)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from fact_claro_api.application.use_cases.equipos import (
    AgregarCuotaEquipoUseCase,
    CrearCuotasUseCase,
    EditarCuotaEquipoUseCase,
    EliminarCuotaEquipoUseCase,
    NuevoEquipoUseCase,
)
from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import (
    CuotaEquipoCreate,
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
