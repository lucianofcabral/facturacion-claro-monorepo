"""Tests de use cases de datasets (preview + cierre de ciclo) y exportación a Excel."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from fact_claro_api.application.exportar_excel import (
    exportar_dataset_cobranza_excel,
    exportar_dataset_concejo_excel,
    exportar_dataset_empleados_excel,
    exportar_dataset_general_excel,
    exportar_dataset_productores_otros_excel,
    exportar_dataset_segurometal_excel,
)
from fact_claro_api.application.use_cases.datasets import (
    COLUMNAS_DATASET_COBRANZA,
    COLUMNAS_DATASET_CONCEJO,
    COLUMNAS_DATASET_EMPLEADOS,
    COLUMNAS_DATASET_GENERAL,
    COLUMNAS_DATASET_PRODUCTORES_OTROS,
    COLUMNAS_DATASET_SEGUROMETAL,
    CerrarCicloUseCase,
    GenerarDatasetCobranzaUseCase,
    GenerarDatasetConcejoUseCase,
    GenerarDatasetEmpleadosUseCase,
    GenerarDatasetGeneralUseCase,
    GenerarDatasetProductoresOtrosUseCase,
    GenerarDatasetSegurometalUseCase,
)
from fact_claro_api.domain.dto.consultas import (
    DatasetCobranzaPreview,
    DatasetConcejoPreview,
    DatasetEmpleadosPreview,
    DatasetGeneralPreview,
    DatasetProductoresOtrosPreview,
    DatasetSegurometalPreview,
)
from fact_claro_api.domain.entities import PlanillaEntity
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _fila(
    nro_linea: str = "1122334455",
    cod_cobranza: str = "COB001",
    monto_total: float = 121.0,
    equipos: int = 1,
) -> dict:
    return {
        "Nro Linea": nro_linea,
        "Cod Cobranza": cod_cobranza,
        "Cobranza": "Cobranza 1",
        "Condicion": "P",
        "Propietario": None,
        "Usuario": None,
        "Monto Neto": 100.0,
        "Monto Impuestos": 21.0,
        "Monto Total": monto_total,
        "Equipos": equipos,
        "Monto Cuota Neto": 0,
        "Monto Cuota Impuestos": 0,
        "Monto Cuota Total": 0,
    }


def _fila_cobranza(
    cod_cobranza: str = "COB001",
    condicion: str = "Empleados",
    lineas: int = 1,
    equipos: int = 0,
    consumos_total: float = 121.0,
) -> dict:
    return {
        "Cód. Cobranza": cod_cobranza,
        "Cobranza": "Cobranza 1",
        "Condición": condicion,
        "Lineas": lineas,
        "Consumos Neto": 100.0,
        "Consumos Imp": 21.0,
        "Consumos Total": consumos_total,
        "Equipos": equipos,
        "Cuota Neto": 0,
        "Cuota Imp.": 0,
        "Cuota Total": 0,
    }


def _fila_productores_otros(
    cod_cobranza: str = "COB001",
    condicion: str = "Productores",
    lineas: int = 1,
    equipos: int = 0,
    consumos_total: float = 121.0,
) -> dict:
    return {
        "Cód. Cobranza": cod_cobranza,
        "Cobranza": "Cobranza 1",
        "Condición": condicion,
        "Lineas": lineas,
        "Consumos Neto": 100.0,
        "Consumos Imp": 21.0,
        "Consumos Total": consumos_total,
        "Equipos": equipos,
        "Cuota Neto": 0,
        "Cuota Imp.": 0,
        "Cuota Total": 0,
    }


def _fila_concejo(
    cod_cobranza: str = "COB001",
    condicion: str = "Concejo",
    lineas: int = 1,
    equipos: int = 0,
    consumos_total: float = 121.0,
) -> dict:
    return {
        "Cód. Cobranza": cod_cobranza,
        "Cobranza": "Cobranza 1",
        "Condición": condicion,
        "Lineas": lineas,
        "Consumos Neto": 100.0,
        "Consumos Imp": 21.0,
        "Consumos Total": consumos_total,
        "Equipos": equipos,
        "Cuota Neto": 0,
        "Cuota Imp.": 0,
        "Cuota Total": 0,
    }


def _fila_empleado(
    cod_cobranza: str = "COB001",
    condicion: str = "Empleados",
    lineas: int = 1,
    equipos: int = 0,
    consumos_total: float = 121.0,
) -> dict:
    return {
        "Cód. Cobranza": cod_cobranza,
        "Cobranza": "Cobranza 1",
        "Condición": condicion,
        "Lineas": lineas,
        "Consumos Neto": 100.0,
        "Consumos Imp": 21.0,
        "Consumos Total": consumos_total,
        "Equipos": equipos,
        "Cuota Neto": 0,
        "Cuota Imp.": 0,
        "Cuota Total": 0,
    }


def _fila_segurometal(
    nro_linea: str = "1122334455",
    cod_cobranza: str = "SM",
    monto_total: float = 121.0,
    equipos: int = 1,
) -> dict:
    return {
        "Nro Linea": nro_linea,
        "Cod Cobranza": cod_cobranza,
        "Cobranza": "Segurometal",
        "Condicion": "Segurometal",
        "Propietario": None,
        "Usuario": None,
        "Monto Neto": 100.0,
        "Monto Impuestos": 21.0,
        "Monto Total": monto_total,
        "Equipos": equipos,
        "Monto Cuota Neto": 0,
        "Monto Cuota Impuestos": 0,
        "Monto Cuota Total": 0,
    }


class TestGenerarDatasetGeneral:
    def test_construye_preview_sin_persistir(self, uow):
        filas = [_fila(), _fila("9988776655", "COB002")]
        uow.datasets.seed(filas)

        preview = GenerarDatasetGeneralUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_GENERAL
        assert preview.filas == filas
        assert uow.commit_count == 0
        assert uow.datasets.get_datasets() == []

    def test_ciclo_sin_datos_devuelve_preview_vacio(self, uow):
        uow.datasets.seed([])

        preview = GenerarDatasetGeneralUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_GENERAL
        assert preview.filas == []


class TestGenerarDatasetCobranza:
    def test_construye_preview_sin_persistir(self, uow):
        filas = [
            _fila_cobranza(),
            _fila_cobranza("COB002", condicion="SM"),
        ]
        uow.datasets.seed_cobranza(filas)

        preview = GenerarDatasetCobranzaUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_COBRANZA
        assert preview.filas == filas
        assert uow.commit_count == 0
        assert uow.datasets.get_datasets() == []

    def test_ciclo_sin_datos_devuelve_preview_vacio(self, uow):
        uow.datasets.seed_cobranza([])

        preview = GenerarDatasetCobranzaUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_COBRANZA
        assert preview.filas == []


class TestGenerarDatasetProductoresOtros:
    def test_construye_preview_sin_persistir(self, uow):
        filas = [
            _fila_productores_otros(),
            _fila_productores_otros("COB002", condicion="Otros"),
        ]
        uow.datasets.seed_productores_otros(filas)

        preview = GenerarDatasetProductoresOtrosUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_PRODUCTORES_OTROS
        assert preview.filas == filas
        assert uow.commit_count == 0
        assert uow.datasets.get_datasets() == []

    def test_ciclo_sin_datos_devuelve_preview_vacio(self, uow):
        uow.datasets.seed_productores_otros([])

        preview = GenerarDatasetProductoresOtrosUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_PRODUCTORES_OTROS
        assert preview.filas == []


class TestGenerarDatasetConcejo:
    def test_construye_preview_sin_persistir(self, uow):
        filas = [
            _fila_concejo(),
            _fila_concejo("COB002", condicion="Concejo"),
        ]
        uow.datasets.seed_concejo(filas)

        preview = GenerarDatasetConcejoUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_CONCEJO
        assert preview.filas == filas
        assert uow.commit_count == 0
        assert uow.datasets.get_datasets() == []

    def test_ciclo_sin_datos_devuelve_preview_vacio(self, uow):
        uow.datasets.seed_concejo([])

        preview = GenerarDatasetConcejoUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_CONCEJO
        assert preview.filas == []


class TestGenerarDatasetEmpleados:
    def test_construye_preview_sin_persistir(self, uow):
        filas = [
            _fila_empleado(),
            _fila_empleado("COB002", condicion="Empleados"),
        ]
        uow.datasets.seed_empleados(filas)

        preview = GenerarDatasetEmpleadosUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_EMPLEADOS
        assert preview.filas == filas
        assert uow.commit_count == 0
        assert uow.datasets.get_datasets() == []

    def test_ciclo_sin_datos_devuelve_preview_vacio(self, uow):
        uow.datasets.seed_empleados([])

        preview = GenerarDatasetEmpleadosUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_EMPLEADOS
        assert preview.filas == []


class TestGenerarDatasetSegurometal:
    def test_construye_preview_sin_persistir(self, uow):
        filas = [
            _fila_segurometal(),
            _fila_segurometal("9988776655"),
        ]
        uow.datasets.seed_segurometal(filas)

        preview = GenerarDatasetSegurometalUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_SEGUROMETAL
        assert preview.filas == filas
        assert uow.commit_count == 0
        assert uow.datasets.get_datasets() == []

    def test_ciclo_sin_datos_devuelve_preview_vacio(self, uow):
        uow.datasets.seed_segurometal([])

        preview = GenerarDatasetSegurometalUseCase(uow).execute(ciclo_id=1)

        assert preview.columnas == COLUMNAS_DATASET_SEGUROMETAL
        assert preview.filas == []


class TestCerrarCiclo:
    def test_desmarca_cierre_previo_y_persiste_los_seis_datasets(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        previo = uow.cierres.seed(ciclo, vigente=True)
        uow.planillas.seed(
            PlanillaEntity(id=1, nombre="general", descripcion="Dataset general")
        )
        filas_general = [_fila()]
        filas_cobranza = [_fila_cobranza()]
        filas_concejo = [_fila_concejo()]
        filas_empleados = [_fila_empleado()]
        filas_segurometal = [_fila_segurometal()]
        filas_productores_otros = [_fila_productores_otros()]
        uow.datasets.seed(filas_general)
        uow.datasets.seed_cobranza(filas_cobranza)
        uow.datasets.seed_concejo(filas_concejo)
        uow.datasets.seed_empleados(filas_empleados)
        uow.datasets.seed_segurometal(filas_segurometal)
        uow.datasets.seed_productores_otros(filas_productores_otros)

        nuevo = CerrarCicloUseCase(uow).execute(ciclo.id)

        assert uow.cierres.get_cierre_x_id(previo.id).vigente is False
        vigente = uow.cierres.get_cierre_vigente(ciclo.id)
        assert vigente is not None
        assert vigente.id == nuevo.id
        assert nuevo.vigente is True

        datasets = uow.datasets.get_datasets()
        assert len(datasets) == 6

        general = next(d for d in datasets if d.planilla.nombre == "general")
        assert general.cierre.id == nuevo.id
        assert general.datos["columnas"] == COLUMNAS_DATASET_GENERAL
        assert general.datos["filas"] == filas_general

        cobranza = next(d for d in datasets if d.planilla.nombre == "cobranza")
        assert cobranza.cierre.id == nuevo.id
        assert cobranza.datos["columnas"] == COLUMNAS_DATASET_COBRANZA
        assert cobranza.datos["filas"] == filas_cobranza

        concejo = next(d for d in datasets if d.planilla.nombre == "concejo")
        assert concejo.cierre.id == nuevo.id
        assert concejo.datos["columnas"] == COLUMNAS_DATASET_CONCEJO
        assert concejo.datos["filas"] == filas_concejo

        empleados = next(d for d in datasets if d.planilla.nombre == "empleados")
        assert empleados.cierre.id == nuevo.id
        assert empleados.datos["columnas"] == COLUMNAS_DATASET_EMPLEADOS
        assert empleados.datos["filas"] == filas_empleados

        segurometal = next(d for d in datasets if d.planilla.nombre == "segurometal")
        assert segurometal.cierre.id == nuevo.id
        assert segurometal.datos["columnas"] == COLUMNAS_DATASET_SEGUROMETAL
        assert segurometal.datos["filas"] == filas_segurometal

        productores_otros = next(
            d for d in datasets if d.planilla.nombre == "productores_y_otros"
        )
        assert productores_otros.cierre.id == nuevo.id
        assert productores_otros.datos["columnas"] == COLUMNAS_DATASET_PRODUCTORES_OTROS
        assert productores_otros.datos["filas"] == filas_productores_otros

        assert uow.commit_count == 1

    def test_sin_cierre_previo_crea_vigente(self, uow):
        ciclo = uow.ciclos.seed(2026, 3)
        uow.planillas.seed(
            PlanillaEntity(id=1, nombre="general", descripcion="Dataset general")
        )
        uow.datasets.seed([])
        uow.datasets.seed_cobranza([])

        nuevo = CerrarCicloUseCase(uow).execute(ciclo.id)

        assert nuevo.vigente is True
        assert uow.cierres.get_cierre_vigente(ciclo.id).id == nuevo.id

    def test_crea_planillas_si_no_existen(self, uow):
        ciclo = uow.ciclos.seed(2026, 2)
        uow.datasets.seed([])
        uow.datasets.seed_cobranza([])

        CerrarCicloUseCase(uow).execute(ciclo.id)

        generales = uow.planillas.get_plantillas(nombre_like="general")
        assert len(generales) == 1
        assert generales[0].nombre == "general"

        cobranzas = uow.planillas.get_plantillas(nombre_like="cobranza")
        assert len(cobranzas) == 1
        assert cobranzas[0].nombre == "cobranza"
        assert cobranzas[0].descripcion == "Dataset general por cobranza"

        concejos = uow.planillas.get_plantillas(nombre_like="concejo")
        assert len(concejos) == 1
        assert concejos[0].nombre == "concejo"
        assert concejos[0].descripcion == "Dataset concejo por cobranza"

        empleados = uow.planillas.get_plantillas(nombre_like="empleados")
        assert len(empleados) == 1
        assert empleados[0].nombre == "empleados"
        assert empleados[0].descripcion == "Dataset empleados por cobranza"

        segurometales = uow.planillas.get_plantillas(nombre_like="segurometal")
        assert len(segurometales) == 1
        assert segurometales[0].nombre == "segurometal"
        assert segurometales[0].descripcion == "Dataset segurometal por linea"

        productores_otros = uow.planillas.get_plantillas(
            nombre_like="productores_y_otros"
        )
        assert len(productores_otros) == 1
        assert productores_otros[0].nombre == "productores_y_otros"
        assert (
            productores_otros[0].descripcion
            == "Dataset productores y otros por cobranza"
        )

    def test_reusa_planilla_existente(self, uow):
        ciclo = uow.ciclos.seed(2026, 4)
        uow.planillas.seed(
            PlanillaEntity(id=7, nombre="general", descripcion="Ya existe")
        )
        uow.datasets.seed([])
        uow.datasets.seed_cobranza([])

        CerrarCicloUseCase(uow).execute(ciclo.id)

        assert len(uow.planillas.get_plantillas(nombre_like="general")) == 1
        general = next(
            d for d in uow.datasets.get_datasets() if d.planilla.nombre == "general"
        )
        assert general.planilla.id == 7


class TestExportarExcel:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        filas = [_fila(), _fila("9988776655", "COB002")]
        preview = DatasetGeneralPreview(
            columnas=COLUMNAS_DATASET_GENERAL,
            filas=filas,
        )

        contenido = exportar_dataset_general_excel(preview, anio_mes=202601)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Plantilla_General_202601"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_DATASET_GENERAL
        assert ws.max_row == len(filas) + 1
        assert ws["A2"].value == "1122334455"


class TestExportarExcelCobranza:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        filas = [
            _fila_cobranza(),
            _fila_cobranza("COB002", condicion="SM"),
        ]
        preview = DatasetCobranzaPreview(
            columnas=COLUMNAS_DATASET_COBRANZA,
            filas=filas,
        )

        contenido = exportar_dataset_cobranza_excel(preview, anio_mes=202509)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Plantilla_Cobranza_202509"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_DATASET_COBRANZA
        assert ws.max_row == len(filas) + 1
        assert ws["A2"].value == "COB001"
        assert ws["D2"].value == 1


class TestExportarExcelConcejo:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        filas = [
            _fila_concejo(),
            _fila_concejo("COB002", condicion="Concejo"),
        ]
        preview = DatasetConcejoPreview(
            columnas=COLUMNAS_DATASET_CONCEJO,
            filas=filas,
        )

        contenido = exportar_dataset_concejo_excel(preview, anio_mes=202602)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Plantilla_Concejo_202602"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_DATASET_CONCEJO
        assert ws.max_row == len(filas) + 1
        assert ws["A2"].value == "COB001"
        assert ws["D2"].value == 1


class TestExportarExcelEmpleados:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        filas = [
            _fila_empleado(),
            _fila_empleado("COB002", condicion="Empleados"),
        ]
        preview = DatasetEmpleadosPreview(
            columnas=COLUMNAS_DATASET_EMPLEADOS,
            filas=filas,
        )

        contenido = exportar_dataset_empleados_excel(preview, anio_mes=202602)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Plantilla_Empleados_202602"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_DATASET_EMPLEADOS
        assert ws.max_row == len(filas) + 1
        assert ws["A2"].value == "COB001"
        assert ws["D2"].value == 1


class TestExportarExcelSegurometal:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        filas = [
            _fila_segurometal(),
            _fila_segurometal("9988776655"),
        ]
        preview = DatasetSegurometalPreview(
            columnas=COLUMNAS_DATASET_SEGUROMETAL,
            filas=filas,
        )

        contenido = exportar_dataset_segurometal_excel(preview, anio_mes=202602)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Plantilla_Segurometal_202602"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_DATASET_SEGUROMETAL
        assert ws.max_row == len(filas) + 1
        assert ws["A2"].value == "1122334455"
        assert ws["B2"].value == "SM"


class TestExportarExcelProductoresOtros:
    def test_genera_xlsx_con_encabezados_y_filas(self):
        filas = [
            _fila_productores_otros(),
            _fila_productores_otros("COB002", condicion="Otros"),
        ]
        preview = DatasetProductoresOtrosPreview(
            columnas=COLUMNAS_DATASET_PRODUCTORES_OTROS,
            filas=filas,
        )

        contenido = exportar_dataset_productores_otros_excel(preview, anio_mes=202602)

        wb = load_workbook(BytesIO(contenido))
        ws = wb["Plantilla_Prod_y_Otros_202602"]
        encabezados = [celda.value for celda in ws[1]]
        assert encabezados == COLUMNAS_DATASET_PRODUCTORES_OTROS
        assert ws.max_row == len(filas) + 1
        assert ws["A2"].value == "COB001"
        assert ws["D2"].value == 1
