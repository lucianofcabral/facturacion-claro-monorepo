"""Tests de application/use_cases/catalogos.py con FakeUnitOfWork (sin Postgres).

Linea se cubre completo (crear/editar/eliminar + reglas de negocio) porque
es el caso más rico. Plan y Concepto solo se cubren en lo que agregan de
distinto (mismo patrón, no se repite todo).
"""

import pytest

from fact_claro_api.application.use_cases.catalogos import (
    CrearConceptoUseCase,
    CrearLineaUseCase,
    CrearPlanUseCase,
    EditarConceptoUseCase,
    EditarLineaUseCase,
    EditarPlanUseCase,
    EliminarConceptoUseCase,
    EliminarLineaUseCase,
    EliminarPlanUseCase,
)
from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import ConceptoCreate, LineaCreate, PlanCreate
from fact_claro_api.domain.dto.edit import ConceptoEdit, LineaEdit, PlanEdit
from fact_claro_api.domain.entities import EquipoEntity
from fact_claro_api.domain.exceptions import (
    ConceptoNoEliminableError,
    ConceptoNoEncontradoError,
    ConceptoYaExisteError,
    LineaCondicionInvalidaError,
    LineaNoEliminableError,
    LineaNoEncontradaError,
    LineaYaExisteError,
    PlanNoEliminableError,
    PlanNoEncontradoError,
    PlanYaExisteError,
)
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


class TestCrearLinea:
    def test_crea_linea_nueva(self, uow):
        resultado = CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))

        assert resultado.nro_linea == "1122334455"
        assert uow.committed is True

    def test_rechaza_linea_duplicada(self, uow):
        CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))

        with pytest.raises(LineaYaExisteError):
            CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))


class TestReglasLineaCondicion:
    """La combinación condición ESE + cobranza Segurometal está prohibida."""

    def test_rechaza_linea_ese_con_cobranza_segurometal(self, uow):
        uow.cobranzas.seed("SMG", "Segurometal")

        with pytest.raises(LineaCondicionInvalidaError):
            CrearLineaUseCase(uow).execute(
                LineaCreate(
                    nro_linea="1122334455",
                    condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES,
                    cobranza_id=1,
                )
            )

    def test_crea_linea_ese_con_cobranza_normal(self, uow):
        uow.cobranzas.seed("COB01", "Cobranza normal")

        resultado = CrearLineaUseCase(uow).execute(
            LineaCreate(
                nro_linea="1122334455",
                condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES,
                cobranza_id=1,
            )
        )

        assert resultado.nro_linea == "1122334455"

    def test_crea_linea_sm_con_cobranza_segurometal(self, uow):
        uow.cobranzas.seed("SMG", "Segurometal")

        resultado = CrearLineaUseCase(uow).execute(
            LineaCreate(
                nro_linea="1122334455",
                condicion=CondicionEnum.SM,
                cobranza_id=1,
            )
        )

        assert resultado.nro_linea == "1122334455"

    def test_crea_linea_ese_sin_cobranza(self, uow):
        resultado = CrearLineaUseCase(uow).execute(
            LineaCreate(
                nro_linea="1122334455",
                condicion=CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES,
            )
        )

        assert resultado.nro_linea == "1122334455"


class TestEditarLinea:
    def test_edita_linea_existente(self, uow):
        creada = CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))

        resultado = EditarLineaUseCase(uow).execute(
            LineaEdit(id=creada.id, propietario="Juan Perez")
        )

        assert resultado.propietario == "Juan Perez"

    def test_rechaza_editar_linea_inexistente(self, uow):
        with pytest.raises(LineaNoEncontradaError):
            EditarLineaUseCase(uow).execute(LineaEdit(id=999, propietario="Nadie"))


class TestEliminarLinea:
    def test_elimina_linea_sin_dependencias(self, uow):
        creada = CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))

        EliminarLineaUseCase(uow).execute("1122334455")

        assert uow.lineas.get_x_id(creada.id) is None

    def test_eliminar_linea_inexistente_es_no_op(self, uow):
        # No lanza excepción: es idempotente.
        EliminarLineaUseCase(uow).execute("1122334455")

    def test_rechaza_eliminar_linea_con_equipos_asociados(self, uow):
        linea = CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))
        uow.equipos.set_directo(
            EquipoEntity(
                id=1,
                linea=linea,
                descripcion="Equipo de prueba",
                aniomes_primera_cuota=202601,
            )
        )

        with pytest.raises(LineaNoEliminableError):
            EliminarLineaUseCase(uow).execute("1122334455")

    def test_rechaza_eliminar_linea_con_consumos_asociados(self, uow):
        CrearLineaUseCase(uow).execute(LineaCreate(nro_linea="1122334455"))
        uow.consumo_lineas.relaciones["1122334455"] = ["consumo-fake"]

        with pytest.raises(LineaNoEliminableError):
            EliminarLineaUseCase(uow).execute("1122334455")


class TestPlan:
    """Mismo patrón que Linea: solo se valida que el flujo funcione end-to-end."""

    def test_crear_editar_eliminar_plan(self, uow):
        creado = CrearPlanUseCase(uow).execute(PlanCreate(id_plan="PLAN0001"))
        assert creado.id_plan == "PLAN0001"

        editado = EditarPlanUseCase(uow).execute(
            PlanEdit(id=creado.id, descripcion="Plan actualizado")
        )
        assert editado.descripcion == "Plan actualizado"

        EliminarPlanUseCase(uow).execute("PLAN0001")
        assert uow.planes.get_x_id(creado.id) is None

    def test_rechaza_plan_duplicado(self, uow):
        CrearPlanUseCase(uow).execute(PlanCreate(id_plan="PLAN0001"))

        with pytest.raises(PlanYaExisteError):
            CrearPlanUseCase(uow).execute(PlanCreate(id_plan="PLAN0001"))

    def test_rechaza_editar_plan_inexistente(self, uow):
        with pytest.raises(PlanNoEncontradoError):
            EditarPlanUseCase(uow).execute(PlanEdit(id=999))

    def test_rechaza_eliminar_plan_con_consumos_asociados(self, uow):
        CrearPlanUseCase(uow).execute(PlanCreate(id_plan="PLAN0001"))
        uow.consumo_lineas.relaciones["PLAN0001"] = ["consumo-fake"]

        with pytest.raises(PlanNoEliminableError):
            EliminarPlanUseCase(uow).execute("PLAN0001")


class TestConcepto:
    """Mismo patrón que Linea/Plan: solo se valida el flujo end-to-end."""

    def test_crear_editar_eliminar_concepto(self, uow):
        creado = CrearConceptoUseCase(uow).execute(ConceptoCreate(id_concepto="DAT001"))
        assert creado.id_concepto == "DAT001"

        editado = EditarConceptoUseCase(uow).execute(
            ConceptoEdit(id=creado.id, descripcion="Datos")
        )
        assert editado.concepto == "Datos"

        EliminarConceptoUseCase(uow).execute("DAT001")
        assert uow.conceptos.get_x_id(creado.id) is None

    def test_crear_concepto_conserva_extra_factura(self, uow):
        creado = CrearConceptoUseCase(uow).execute(
            ConceptoCreate(id_concepto="DAT002", extra_factura=True)
        )

        assert creado.extra_factura is True
        assert uow.conceptos.get_x_keys(id_concepto="DAT002").extra_factura is True

    def test_rechaza_concepto_duplicado(self, uow):
        CrearConceptoUseCase(uow).execute(ConceptoCreate(id_concepto="DAT001"))

        with pytest.raises(ConceptoYaExisteError):
            CrearConceptoUseCase(uow).execute(ConceptoCreate(id_concepto="DAT001"))

    def test_rechaza_editar_concepto_inexistente(self, uow):
        with pytest.raises(ConceptoNoEncontradoError):
            EditarConceptoUseCase(uow).execute(ConceptoEdit(id=999))

    def test_rechaza_eliminar_concepto_con_consumos_asociados(self, uow):
        CrearConceptoUseCase(uow).execute(ConceptoCreate(id_concepto="DAT001"))
        uow.consumo_lineas.relaciones["DAT001"] = ["consumo-fake"]

        with pytest.raises(ConceptoNoEliminableError):
            EliminarConceptoUseCase(uow).execute("DAT001")
