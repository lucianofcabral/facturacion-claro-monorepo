"""Tests de ImportesCicloUseCase con FakeUnitOfWork (sin Postgres).

Cubren la pestaña "Importes" del hub: el use case devuelve los dos desgloses
del ciclo (factura y asiento) calculados con los mismos métodos que los PDF,
sin exigir cierre vigente ni escribir nada.
"""

from decimal import Decimal

import pytest

from fact_claro_api.application.use_cases.importes import ImportesCicloUseCase
from fact_claro_api.domain.dto.consultas import AsientoValores, FacturaValores
from fact_claro_api.domain.exceptions import EntidadNoEncontradaError
from tests.application.fakes import FakeUnitOfWork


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


class TestImportesCicloUseCase:
    def test_devuelve_los_dos_desgloses_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.datasets.seed_asiento(_raw_asiento())
        uow.datasets.seed_factura(_raw_factura())

        importes = ImportesCicloUseCase(uow).execute(ciclo.id)

        assert isinstance(importes.factura, FacturaValores)
        assert isinstance(importes.asiento, AsientoValores)

    def test_calcula_los_valores_de_la_factura(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.datasets.seed_asiento(_raw_asiento())
        uow.datasets.seed_factura(_raw_factura())

        factura = ImportesCicloUseCase(uow).execute(ciclo.id).factura

        assert factura.nro_factura == "910476"
        assert factura.consumo_movil == Decimal("5000.00")
        assert factura.consumo_fijo == Decimal("300.00")
        assert factura.consumo_neto == Decimal("5300.00")
        assert factura.cargo_neto == Decimal("-7500.00")
        assert factura.cargo_imp == Decimal("-1575.00")
        assert factura.cargo_bruto == Decimal("-9075.00")
        assert factura.total_sin_imp == Decimal("-2200.00")
        assert factura.iva27 == Decimal("270.00")
        assert factura.iva21 == Decimal("210.00")
        assert factura.iva10_5 == Decimal("0.00")
        assert factura.imint == Decimal("100.00")
        assert factura.impuestos == Decimal("580.00")
        assert factura.total_factura == Decimal("-1620.00")
        assert factura.cuota_equipos == Decimal("900.00")
        assert factura.cuota_equipos_neto == Decimal("850.00")
        assert factura.cuota_equipos_imp == Decimal("50.00")
        assert factura.cuota_smm == Decimal("600.00")
        assert factura.cuota_smm_neto == Decimal("550.00")
        assert factura.cuota_smm_imp == Decimal("50.00")
        assert factura.cuota_otros == Decimal("300.00")
        assert factura.cuota_otros_neto == Decimal("300.00")
        assert factura.cuota_otros_imp == Decimal("0.00")
        assert factura.total_final == Decimal("-720.00")

    def test_calcula_los_valores_del_asiento(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.datasets.seed_asiento(_raw_asiento())
        uow.datasets.seed_factura(_raw_factura())

        asiento = ImportesCicloUseCase(uow).execute(ciclo.id).asiento

        assert asiento.servicios_telefonos == Decimal("110.00")
        assert asiento.iva27 == Decimal("270.00")
        assert asiento.iva21 == Decimal("210.00")
        assert asiento.iva10_5 == Decimal("0.00")
        assert asiento.iibb == Decimal("5.00")
        assert asiento.total_iva == Decimal("480.00")
        assert asiento.sm_equipos == Decimal("21.00")
        assert asiento.sm_lineas == Decimal("42.00")
        assert asiento.sm_total == Decimal("63.00")
        assert asiento.no_computable == Decimal("417.00")
        assert asiento.haber == Decimal("595.00")

    def test_el_no_computable_de_la_factura_sale_del_asiento_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        # Asiento con SM alto: el no computable es 210 - 100 = 110.
        uow.datasets.seed_asiento({"iva21_neto": 1000, "sm_cuotas_imp": 100})
        uow.datasets.seed_factura(_raw_factura())

        importes = ImportesCicloUseCase(uow).execute(ciclo.id)

        assert importes.asiento.no_computable == Decimal("110.00")
        assert importes.factura.no_computable == Decimal("110.00")
        assert importes.factura.no_computable == importes.asiento.no_computable

    def test_no_requiere_cierre_vigente(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.datasets.seed_asiento(_raw_asiento())
        uow.datasets.seed_factura(_raw_factura())

        importes = ImportesCicloUseCase(uow).execute(ciclo.id)

        assert importes.asiento.total_iva == Decimal("480.00")
        assert importes.factura.total_final == Decimal("-720.00")

    def test_es_lectura_pura_no_escribe_ni_commitea(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        cierre = uow.cierres.seed(ciclo)
        uow.datasets.seed_asiento(_raw_asiento())
        uow.datasets.seed_factura(_raw_factura())

        ImportesCicloUseCase(uow).execute(ciclo.id)

        assert uow.commit_count == 0
        assert uow.documentos.get_x_cierre(cierre.id) == []

    def test_ciclo_sin_datasets_devuelve_todo_en_cero(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)

        importes = ImportesCicloUseCase(uow).execute(ciclo.id)

        assert importes.factura.nro_factura == ""
        assert importes.factura.total_final == Decimal("0.00")
        assert importes.factura.no_computable == Decimal("0.00")
        assert importes.asiento.total_iva == Decimal("0.00")
        assert importes.asiento.haber == Decimal("0.00")

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError):
            ImportesCicloUseCase(uow).execute(999)
