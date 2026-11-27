"""Tests de los use cases de la pestaña "Cierres" del hub del ciclo.

Cubren el historial de cierres (listado), la vista de datos de un cierre
(planillas del snapshot con sus totales por columna numérica y documentos
atados al cierre) y la exportación Excel de una planilla del snapshot.

Todo con `FakeUnitOfWork` (sin Postgres): los snapshots se cargan con
`DatasetCreate` contra las planillas sembradas, igual que los persiste
`CerrarCicloUseCase`.
"""

from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook

from fact_claro_api.application.use_cases.cierres_ciclo import (
    DetalleCierreCicloUseCase,
    ExportarCierreExcelUseCase,
    ListarCierresCicloUseCase,
)
from fact_claro_api.domain.dto.create import DatasetCreate, DocumentoCreate
from fact_claro_api.domain.entities import PlanillaEntity
from fact_claro_api.domain.exceptions import (
    CierreNoEncontradoError,
    EntidadNoEncontradaError,
)
from tests.application.fakes import FakeUnitOfWork

ANIO_MES = 202610


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _ciclo(uow: FakeUnitOfWork):
    return uow.ciclos.seed(2026, 10)


def _planilla(uow: FakeUnitOfWork, planilla_id: int, nombre: str) -> PlanillaEntity:
    return uow.planillas.seed(
        PlanillaEntity(
            id=planilla_id,
            nombre=nombre,
            descripcion=f"Dataset {nombre} por cobranza",
        )
    )


def _snapshot(
    uow: FakeUnitOfWork,
    cierre,
    planilla: PlanillaEntity,
    *,
    columnas: list[str],
    filas: list[dict],
):
    return uow.datasets.add(
        DatasetCreate(
            cierre_id=cierre.id,
            planilla_id=planilla.id,
            datos={"columnas": columnas, "filas": filas},
        )
    )


def _snapshot_general(uow: FakeUnitOfWork, cierre, *, neto: float = 100.0):
    # Nombre real de la planilla general de la base (no la clave corta).
    planilla = _planilla(uow, 1, "Planilla General - Linea")
    return _snapshot(
        uow,
        cierre,
        planilla,
        columnas=["Nro Linea", "Cobranza", "Monto Neto", "Monto Total"],
        filas=[
            {
                "Nro Linea": "1122334455",
                "Cobranza": "Cobranza 1",
                "Monto Neto": neto,
                "Monto Total": neto * 1.21,
            },
            {
                "Nro Linea": "9988776655",
                "Cobranza": "Cobranza 2",
                "Monto Neto": 50.5,
                "Monto Total": 61.11,
            },
        ],
    )


def _documento(uow: FakeUnitOfWork, ciclo, cierre, nombre: str, tipo: str = "pdf"):
    return uow.documentos.add(
        DocumentoCreate(
            document_hash=f"{abs(hash(nombre)):064x}",
            ciclo_id=ciclo.id,
            cierre_id=cierre.id,
            tipo=tipo,
            nombre=nombre,
            tamanio=10,
            contenido=b"%PDF-1.4",
            mime="application/pdf",
            descripcion="",
        )
    )


class _EspiaRepo:
    """Envuelve un repo fake y cuenta las llamadas a cada método.

    Sirve para verificar que un use case batchea: cada método del port se
    llama una vez con todos los ids, en lugar de una vez por entidad.
    """

    def __init__(self, repo):
        self._repo = repo
        self.llamadas: dict[str, int] = {}

    def __getattr__(self, nombre: str):
        atributo = getattr(self._repo, nombre)
        if not callable(atributo):
            return atributo

        def _contar(*args, **kwargs):
            self.llamadas[nombre] = self.llamadas.get(nombre, 0) + 1
            return atributo(*args, **kwargs)

        return _contar

    def contar(self, nombre: str) -> int:
        return self.llamadas.get(nombre, 0)


# --- listado -----------------------------------------------------------------


class TestListarCierresCicloUseCase:
    def test_lista_los_cierres_del_ciclo_del_mas_reciente_al_mas_viejo(self, uow):
        ciclo = _ciclo(uow)
        primero = uow.cierres.seed(ciclo, vigente=False)
        segundo = uow.cierres.seed(ciclo, vigente=True)
        otro = uow.ciclos.seed(2026, 11)
        uow.cierres.seed(otro, vigente=True)

        cierres = ListarCierresCicloUseCase(uow).execute(ciclo.id)

        assert [cierre.id for cierre in cierres] == [segundo.id, primero.id]
        assert [cierre.vigente for cierre in cierres] == [True, False]
        assert cierres[0].fecha_cierre == segundo.fecha_cierre

    def test_cuenta_planillas_y_documentos_de_cada_cierre(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)
        _snapshot(
            uow,
            cierre,
            _planilla(uow, 2, "Planilla General - Cobranza"),
            columnas=["Cobranza", "Consumos Total"],
            filas=[{"Cobranza": "Cobranza 1", "Consumos Total": 121.0}],
        )
        _documento(uow, ciclo, cierre, "factura_202610.pdf")
        _documento(uow, ciclo, cierre, "asiento_202610.pdf")

        (resumen,) = ListarCierresCicloUseCase(uow).execute(ciclo.id)

        assert resumen.cant_planillas == 2
        assert resumen.cant_documentos == 2

    def test_batchea_planillas_y_documentos_por_cierre(self, uow):
        ciclo = _ciclo(uow)
        anterior = uow.cierres.seed(ciclo, vigente=False)
        actual = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, anterior)
        _snapshot_general(uow, actual)
        _documento(uow, ciclo, actual, "factura_202610.pdf")
        espia_datasets = _EspiaRepo(uow.datasets)
        espia_documentos = _EspiaRepo(uow.documentos)
        uow.datasets, uow.documentos = espia_datasets, espia_documentos

        resumenes = ListarCierresCicloUseCase(uow).execute(ciclo.id)

        # Una consulta batch por repo, ninguna por cierre.
        assert espia_datasets.contar("contar_datasets_por_cierre") == 1
        assert espia_documentos.contar("contar_documentos_por_cierre") == 1
        assert espia_datasets.contar("get_datasets") == 0
        assert espia_documentos.contar("get_x_cierre") == 0
        assert [
            (resumen.id, resumen.cant_planillas, resumen.cant_documentos)
            for resumen in resumenes
        ] == [(actual.id, 1, 1), (anterior.id, 1, 0)]

    def test_un_ciclo_sin_cierres_devuelve_lista_vacia(self, uow):
        ciclo = _ciclo(uow)

        assert ListarCierresCicloUseCase(uow).execute(ciclo.id) == []

    def test_ciclo_inexistente_lanza_entidad_no_encontrada(self, uow):
        with pytest.raises(EntidadNoEncontradaError) as excinfo:
            ListarCierresCicloUseCase(uow).execute(999)

        assert str(excinfo.value) == "No existe el ciclo 999"

    def test_es_lectura_pura_no_commitea(self, uow):
        ciclo = _ciclo(uow)
        uow.cierres.seed(ciclo, vigente=True)

        ListarCierresCicloUseCase(uow).execute(ciclo.id)

        assert uow.commit_count == 0


# --- detalle -----------------------------------------------------------------


class TestDetalleCierreCicloUseCase:
    def test_devuelve_metadata_y_planillas_del_snapshot(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)

        detalle = DetalleCierreCicloUseCase(uow).execute(ciclo.id, cierre.id)

        assert detalle.id == cierre.id
        assert detalle.fecha_cierre == cierre.fecha_cierre
        assert detalle.vigente is True
        assert [planilla.nombre for planilla in detalle.planillas] == [
            "Planilla General - Linea"
        ]
        assert detalle.planillas[0].planilla_id == 1
        assert detalle.planillas[0].descripcion == (
            "Dataset Planilla General - Linea por cobranza"
        )

    def test_suma_solo_las_columnas_numericas(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)

        detalle = DetalleCierreCicloUseCase(uow).execute(ciclo.id, cierre.id)

        totales = detalle.planillas[0].totales
        assert totales["Monto Neto"] == Decimal("150.50")
        assert totales["Monto Total"] == Decimal("182.11")
        # Las columnas de texto no se suman.
        assert "Nro Linea" not in totales
        assert "Cobranza" not in totales

    def test_documentos_son_los_del_cierre_y_no_los_de_otro(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=False)
        otro_cierre = uow.cierres.seed(ciclo, vigente=True)
        _documento(uow, ciclo, cierre, "factura_202610.pdf")
        _documento(uow, ciclo, cierre, "asiento_202610.pdf")
        _documento(uow, ciclo, otro_cierre, "asiento_otro.pdf")

        detalle = DetalleCierreCicloUseCase(uow).execute(ciclo.id, cierre.id)

        assert sorted(d.nombre for d in detalle.documentos) == [
            "asiento_202610.pdf",
            "factura_202610.pdf",
        ]

    def test_un_cierre_sin_snapshot_no_tiene_planillas(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)

        detalle = DetalleCierreCicloUseCase(uow).execute(ciclo.id, cierre.id)

        assert detalle.planillas == []
        assert detalle.documentos == []

    def test_cierre_inexistente_lanza_cierre_no_encontrado(self, uow):
        ciclo = _ciclo(uow)

        with pytest.raises(CierreNoEncontradoError) as excinfo:
            DetalleCierreCicloUseCase(uow).execute(ciclo.id, 999)

        assert str(excinfo.value) == "El cierre id=999 no existe"

    def test_cierre_de_otro_ciclo_lanza_cierre_no_encontrado(self, uow):
        otro = uow.ciclos.seed(2026, 11)
        cierre_ajeno = uow.cierres.seed(otro, vigente=True)
        ciclo = _ciclo(uow)

        with pytest.raises(CierreNoEncontradoError):
            DetalleCierreCicloUseCase(uow).execute(ciclo.id, cierre_ajeno.id)

    def test_ciclo_inexistente_lanza_entidad_no_encontrada(self, uow):
        with pytest.raises(EntidadNoEncontradaError) as excinfo:
            DetalleCierreCicloUseCase(uow).execute(999, 1)

        assert str(excinfo.value) == "No existe el ciclo 999"

    def test_es_lectura_pura_no_commitea(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)

        DetalleCierreCicloUseCase(uow).execute(ciclo.id, cierre.id)

        assert uow.commit_count == 0


# --- exportación Excel -------------------------------------------------------


class TestExportarCierreExcelUseCase:
    def test_exporta_el_snapshot_y_no_la_consulta_viva(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=False)
        _snapshot_general(uow, cierre, neto=100.0)
        # La query viva devuelve otra cosa: el Excel tiene que ignorarla.
        uow.datasets.seed(
            [
                {
                    "Nro Linea": "0000000000",
                    "Cod Cobranza": "VIVA",
                    "Cobranza": "Consulta viva",
                    "Condicion": "SM",
                    "Propietario": None,
                    "Usuario": None,
                    "Monto Neto": 9999.0,
                    "Monto Impuestos": 0,
                    "Monto Total": 9999.0,
                    "Equipos": 0,
                    "Monto Cuota Neto": 0,
                    "Monto Cuota Impuestos": 0,
                    "Monto Cuota Total": 0,
                }
            ]
        )

        contenido, nombre = ExportarCierreExcelUseCase(uow).execute(
            ciclo.id, cierre.id, 1
        )

        assert nombre == f"Planilla_General_-_Linea_{ANIO_MES}.xlsx"
        ws = load_workbook(BytesIO(contenido))["Planilla General - Linea_202610"]
        assert [celda.value for celda in ws[1]] == [
            "Nro Linea",
            "Cobranza",
            "Monto Neto",
            "Monto Total",
        ]
        assert ws["A2"].value == "1122334455"
        assert ws["C2"].value == 100.0
        assert ws.max_row == 3

    def test_exporta_la_planilla_pedida_por_su_id(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)
        _snapshot(
            uow,
            cierre,
            _planilla(uow, 7, "Segurometal"),
            columnas=["Nro Linea", "Monto Total"],
            filas=[{"Nro Linea": "9988776655", "Monto Total": 121.0}],
        )

        contenido, nombre = ExportarCierreExcelUseCase(uow).execute(
            ciclo.id, cierre.id, 7
        )

        assert nombre == f"Segurometal_{ANIO_MES}.xlsx"
        ws = load_workbook(BytesIO(contenido))[f"Segurometal_{ANIO_MES}"]
        assert [celda.value for celda in ws[1]] == ["Nro Linea", "Monto Total"]
        assert ws["A2"].value == "9988776655"

    def test_sanitiza_los_caracteres_invalidos_de_excel(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot(
            uow,
            cierre,
            _planilla(uow, 4, "Segurometal / 2026"),
            columnas=["Cobranza", "Cuota Total"],
            filas=[{"Cobranza": "Cobranza 1", "Cuota Total": 121.0}],
        )

        contenido, nombre = ExportarCierreExcelUseCase(uow).execute(
            ciclo.id, cierre.id, 4
        )

        assert nombre == f"Segurometal___2026_{ANIO_MES}.xlsx"
        ws = load_workbook(BytesIO(contenido))["Segurometal _ 2026_202610"]
        assert ws["A2"].value == "Cobranza 1"

    def test_trunca_el_titulo_de_hoja_a_31_caracteres(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot(
            uow,
            cierre,
            _planilla(uow, 3, "Planilla General - Condicion"),
            columnas=["Condicion", "Lineas"],
            filas=[{"Condicion": "SM", "Lineas": 3}],
        )

        contenido, _ = ExportarCierreExcelUseCase(uow).execute(ciclo.id, cierre.id, 3)

        ws = load_workbook(BytesIO(contenido)).active
        assert ws.title == "Planilla General - Condicion_20"
        assert len(ws.title) == 31

    def test_planilla_ausente_del_snapshot_lanza_value_error(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)

        with pytest.raises(ValueError) as excinfo:
            ExportarCierreExcelUseCase(uow).execute(ciclo.id, cierre.id, 99)

        assert str(excinfo.value) == (
            f"El cierre id={cierre.id} no tiene la planilla id=99"
        )

    def test_planilla_de_otro_cierre_lanza_value_error(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        otro_cierre = uow.cierres.seed(ciclo, vigente=False)
        _snapshot_general(uow, otro_cierre)

        with pytest.raises(ValueError) as excinfo:
            ExportarCierreExcelUseCase(uow).execute(ciclo.id, cierre.id, 1)

        assert str(excinfo.value) == (
            f"El cierre id={cierre.id} no tiene la planilla id=1"
        )

    def test_cierre_de_otro_ciclo_lanza_cierre_no_encontrado(self, uow):
        otro = uow.ciclos.seed(2026, 11)
        cierre_ajeno = uow.cierres.seed(otro, vigente=True)
        _snapshot_general(uow, cierre_ajeno)
        ciclo = _ciclo(uow)

        with pytest.raises(CierreNoEncontradoError):
            ExportarCierreExcelUseCase(uow).execute(ciclo.id, cierre_ajeno.id, 1)

    def test_ciclo_inexistente_lanza_entidad_no_encontrada(self, uow):
        with pytest.raises(EntidadNoEncontradaError) as excinfo:
            ExportarCierreExcelUseCase(uow).execute(999, 1, 1)

        assert str(excinfo.value) == "No existe el ciclo 999"

    def test_es_lectura_pura_no_commitea(self, uow):
        ciclo = _ciclo(uow)
        cierre = uow.cierres.seed(ciclo, vigente=True)
        _snapshot_general(uow, cierre)

        ExportarCierreExcelUseCase(uow).execute(ciclo.id, cierre.id, 1)

        assert uow.commit_count == 0
