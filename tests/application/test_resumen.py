"""Tests del use case de resumen por línea de cobranzas (dataset del cierre
vigente) y su exportación a Excel."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from fact_claro_api.application.exportar_excel import exportar_resumen_excel
from fact_claro_api.application.use_cases.datasets import COLUMNAS_DATASET_GENERAL
from fact_claro_api.application.use_cases.resumen import (
    COLUMNAS_RESUMEN_LINEA,
    ResumenLineasCierreUseCase,
)
from fact_claro_api.domain.dto.consultas import ResumenLineaPreview
from fact_claro_api.domain.dto.create import DatasetCreate
from fact_claro_api.domain.entities import PlanillaEntity
from fact_claro_api.domain.exceptions import CierreVigenteNoEncontradoError, DomainError
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _fila_snapshot(
    nro_linea: str = "1122334455",
    cod_cobranza: str = "COB001",
    cobranza: str = "Cobranza 1",
    propietario: str | None = "Ana",
    usuario: str | None = "Juan",
    monto_total: float | None = 121.0,
    equipos: int | None = 2,
    cuota_total: float | None = 242.0,
) -> dict:
    return {
        "Nro Linea": nro_linea,
        "Cod Cobranza": cod_cobranza,
        "Cobranza": cobranza,
        "Condicion": "P",
        "Propietario": propietario,
        "Usuario": usuario,
        "Monto Neto": 100.0,
        "Monto Impuestos": 21.0,
        "Monto Total": monto_total,
        "Equipos": equipos,
        "Monto Cuota Neto": 200.0,
        "Monto Cuota Impuestos": 42.0,
        "Monto Cuota Total": cuota_total,
    }


def _seed_cierre_snapshot(uow, filas: list[dict]):
    """Seed: ciclo + cierre vigente + planilla "general" + snapshot persistido."""
    ciclo = uow.ciclos.seed(2026, 5)
    cierre = uow.cierres.seed(ciclo, vigente=True)
    planilla = uow.planillas.seed(
        PlanillaEntity(id=1, nombre="general", descripcion="Dataset general por linea")
    )
    uow.datasets.add(
        DatasetCreate(
            cierre_id=cierre.id,
            planilla_id=planilla.id,
            datos={"columnas": COLUMNAS_DATASET_GENERAL, "filas": filas},
        )
    )
    return ciclo, cierre, planilla


class TestResumenLineasCierre:
    def test_filtra_por_una_cobranza_y_proyecta_columnas(self, uow):
        _seed_cierre_snapshot(
            uow,
            [
                _fila_snapshot(),
                _fila_snapshot("9988776655", "COB002", "Cobranza 2"),
            ],
        )

        preview = ResumenLineasCierreUseCase(uow).execute(
            ciclo_id=1, cod_cobranzas=["COB001"]
        )

        assert preview.columnas == COLUMNAS_RESUMEN_LINEA
        assert preview.filas == [
            {
                "Nro Linea": "1122334455",
                "Propietario": "Ana",
                "Usuario": "Juan",
                "Cobranza": "Cobranza 1",
                "Monto Bruto": 121.0,
                "Cant. Cuotas Equipos": 2,
                "Importe Bruto Cuotas": 242.0,
            }
        ]

    def test_filtra_por_varias_cobranzas(self, uow):
        _seed_cierre_snapshot(
            uow,
            [
                _fila_snapshot(cod_cobranza="COB001"),
                _fila_snapshot("9988776655", "COB002", "Cobranza 2"),
                _fila_snapshot("2233445566", "COB003", "Cobranza 3"),
            ],
        )

        preview = ResumenLineasCierreUseCase(uow).execute(
            ciclo_id=1, cod_cobranzas=["COB001", "COB003"]
        )

        assert len(preview.filas) == 2
        assert {fila["Cobranza"] for fila in preview.filas} == {
            "Cobranza 1",
            "Cobranza 3",
        }
        assert all(
            fila.get("Nro Linea") in {"1122334455", "2233445566"}
            for fila in preview.filas
        )

    def test_preserva_orden_del_snapshot(self, uow):
        fila_cob2 = _fila_snapshot("9988776655", "COB002", "Cobranza 2")
        fila_cob1 = _fila_snapshot()
        _seed_cierre_snapshot(uow, [fila_cob2, fila_cob1])

        preview = ResumenLineasCierreUseCase(uow).execute(
            ciclo_id=1, cod_cobranzas=["COB001", "COB002"]
        )

        assert [fila["Nro Linea"] for fila in preview.filas] == [
            "9988776655",
            "1122334455",
        ]

    def test_valores_nulos_se_normalizan(self, uow):
        _seed_cierre_snapshot(
            uow,
            [
                _fila_snapshot(
                    propietario=None,
                    usuario=None,
                    monto_total=None,
                    equipos=None,
                    cuota_total=None,
                )
            ],
        )

        preview = ResumenLineasCierreUseCase(uow).execute(
            ciclo_id=1, cod_cobranzas=["COB001"]
        )

        assert preview.filas == [
            {
                "Nro Linea": "1122334455",
                "Propietario": "",
                "Usuario": "",
                "Cobranza": "Cobranza 1",
                "Monto Bruto": 0,
                "Cant. Cuotas Equipos": 0,
                "Importe Bruto Cuotas": 0,
            }
        ]

    def test_sin_cobranzas_seleccionadas_devuelve_vacio(self, uow):
        _seed_cierre_snapshot(uow, [_fila_snapshot()])

        preview = ResumenLineasCierreUseCase(uow).execute(ciclo_id=1, cod_cobranzas=[])

        assert preview.columnas == COLUMNAS_RESUMEN_LINEA
        assert preview.filas == []

    def test_sin_cierre_vigente_lanza_error(self, uow):
        uow.ciclos.seed(2026, 5)

        with pytest.raises(CierreVigenteNoEncontradoError):
            ResumenLineasCierreUseCase(uow).execute(
                ciclo_id=1, cod_cobranzas=["COB001"]
            )

    def test_sin_snapshot_persistido_lanza_error(self, uow):
        ciclo = uow.ciclos.seed(2026, 5)
        uow.cierres.seed(ciclo, vigente=True)
        uow.planillas.seed(
            PlanillaEntity(id=1, nombre="general", descripcion="Dataset general")
        )

        with pytest.raises(DomainError):
            ResumenLineasCierreUseCase(uow).execute(
                ciclo_id=1, cod_cobranzas=["COB001"]
            )

    def test_no_commitea_nada(self, uow):
        _seed_cierre_snapshot(uow, [_fila_snapshot()])

        ResumenLineasCierreUseCase(uow).execute(ciclo_id=1, cod_cobranzas=["COB001"])

        assert uow.commit_count == 0


class TestGetCobranzasSnapshot:
    def test_devuelve_pares_ordenados_y_sin_duplicados(self, uow):
        _seed_cierre_snapshot(
            uow,
            [
                _fila_snapshot(cod_cobranza="COB002", cobranza="Cobranza 2"),
                _fila_snapshot("9988776655", "COB001", "Cobranza 1"),
                _fila_snapshot("2233445566", "COB002", "Cobranza 2"),
            ],
        )

        pares = ResumenLineasCierreUseCase(uow).get_cobranzas_snapshot(ciclo_id=1)

        assert pares == [("COB001", "Cobranza 1"), ("COB002", "Cobranza 2")]


class TestExportarExcelResumen:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        preview = ResumenLineaPreview(
            columnas=COLUMNAS_RESUMEN_LINEA,
            filas=[
                {
                    "Nro Linea": "1122334455",
                    "Propietario": "Ana",
                    "Usuario": "Juan",
                    "Cobranza": "Cobranza 1",
                    "Monto Bruto": 121.0,
                    "Cant. Cuotas Equipos": 2,
                    "Importe Bruto Cuotas": 242.0,
                }
            ],
        )

        contenido = exportar_resumen_excel(preview, anio_mes=202605)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Resumen_Linea_202605"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_RESUMEN_LINEA
        assert ws.max_row == 2
        assert ws["A2"].value == "1122334455"
        assert ws["E2"].value == 121.0
        assert ws["F2"].value == 2
        assert ws["G2"].value == 242.0
