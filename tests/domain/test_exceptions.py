"""Tests unitarios de domain/exceptions.py.

No se testea cada subclase (serían ~20 tests idénticos): se cubre
la jerarquía base y un representante por comportamiento distinto
(atributo simple, atributo compuesto, razón opcional).
"""

import pytest

from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CuotaEquipoNoEncontradaError,
    DomainError,
    EntidadNoEliminableError,
    EntidadNoEncontradaError,
    EntidadYaExisteError,
    LineaNoEliminableError,
    LineaYaExisteError,
    PlanNoEncontradoError,
)


class TestJerarquia:
    """Toda excepción de dominio debe heredar de DomainError."""

    @pytest.mark.parametrize(
        "excepcion",
        [
            LineaYaExisteError("1122334455"),
            PlanNoEncontradoError("PLAN001"),
            LineaNoEliminableError("1122334455"),
        ],
    )
    def test_hereda_de_domain_error(self, excepcion):
        assert isinstance(excepcion, DomainError)

    def test_ya_existe_hereda_de_entidad_ya_existe(self):
        assert isinstance(LineaYaExisteError("x"), EntidadYaExisteError)

    def test_no_encontrada_hereda_de_entidad_no_encontrada(self):
        assert isinstance(PlanNoEncontradoError("x"), EntidadNoEncontradaError)

    def test_no_eliminable_hereda_de_entidad_no_eliminable(self):
        assert isinstance(LineaNoEliminableError("x"), EntidadNoEliminableError)


class TestAtributosYMensaje:
    """La excepción debe exponer el dato de negocio como atributo,
    no solo enterrado en el mensaje de texto."""

    def test_atributo_simple(self):
        err = LineaYaExisteError("1122334455")

        assert err.nro_linea == "1122334455"
        assert "1122334455" in str(err)

    def test_atributo_compuesto(self):
        err = CicloNoEncontradoError(anio=2026, mes=1)

        assert err.anio == 2026
        assert err.mes == 1
        assert "2026/01" in str(err)

    def test_atributos_multiples(self):
        err = CuotaEquipoNoEncontradaError(equipo_id=5, ciclo_id=10)

        assert err.equipo_id == 5
        assert err.ciclo_id == 10

    def test_razon_opcional_se_incluye_en_mensaje(self):
        err = LineaNoEliminableError("1122334455", razon="tiene equipo asociado")

        assert "tiene equipo asociado" in str(err)

    def test_razon_opcional_ausente_no_rompe_mensaje(self):
        err = LineaNoEliminableError("1122334455")

        assert "1122334455" in str(err)
