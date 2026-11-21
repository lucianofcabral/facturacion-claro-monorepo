"""Use cases de datasets por cierre: preview de datasets y cierre del ciclo.

El dataset es efímero para el preview/Excel: solo se persiste como snapshot
JSONB al cerrar el ciclo (CerrarCicloUseCase), que genera un ejemplar por
planilla (general + cobranza + concejo + empleados + segurometal +
productores_y_otros).
"""

from decimal import Decimal

from fact_claro_api.application.exportar_excel import (
    exportar_dataset_cobranza_excel,
    exportar_dataset_concejo_excel,
    exportar_dataset_empleados_excel,
    exportar_dataset_general_excel,
    exportar_dataset_productores_otros_excel,
    exportar_dataset_segurometal_excel,
)
from fact_claro_api.application.use_cases.asiento import GenerarAsientoPdfUseCase
from fact_claro_api.application.use_cases.factura import GenerarFacturaPdfUseCase
from fact_claro_api.domain.dto.consultas import (
    DatasetCobranzaPreview,
    DatasetConcejoPreview,
    DatasetEmpleadosPreview,
    DatasetGeneralPreview,
    DatasetProductoresOtrosPreview,
    DatasetSegurometalPreview,
)
from fact_claro_api.domain.dto.create import CierreCreate, DatasetCreate, PlanillaCreate
from fact_claro_api.domain.dto.edit import CierreEdit
from fact_claro_api.domain.entities import CierreEntity, PlanillaEntity
from fact_claro_api.domain.exceptions import (
    CierreVigenteNoEncontradoError,
    EntidadNoEncontradaError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

COLUMNAS_DATASET_GENERAL: list[str] = [
    "Nro Linea",
    "Cod Cobranza",
    "Cobranza",
    "Condicion",
    "Propietario",
    "Usuario",
    "Monto Neto",
    "Monto Impuestos",
    "Monto Total",
    "Equipos",
    "Monto Cuota Neto",
    "Monto Cuota Impuestos",
    "Monto Cuota Total",
]

COLUMNAS_DATASET_COBRANZA: list[str] = [
    "Cód. Cobranza",
    "Cobranza",
    "Condición",
    "Lineas",
    "Consumos Neto",
    "Consumos Imp",
    "Consumos Total",
    "Equipos",
    "Cuota Neto",
    "Cuota Imp.",
    "Cuota Total",
]

COLUMNAS_DATASET_PRODUCTORES_OTROS: list[str] = [
    "Cód. Cobranza",
    "Cobranza",
    "Condición",
    "Lineas",
    "Consumos Neto",
    "Consumos Imp",
    "Consumos Total",
    "Equipos",
    "Cuota Neto",
    "Cuota Imp.",
    "Cuota Total",
]

COLUMNAS_DATASET_CONCEJO: list[str] = [
    "Cód. Cobranza",
    "Cobranza",
    "Condición",
    "Lineas",
    "Consumos Neto",
    "Consumos Imp",
    "Consumos Total",
    "Equipos",
    "Cuota Neto",
    "Cuota Imp.",
    "Cuota Total",
]

COLUMNAS_DATASET_EMPLEADOS: list[str] = [
    "Cód. Cobranza",
    "Cobranza",
    "Condición",
    "Lineas",
    "Consumos Neto",
    "Consumos Imp",
    "Consumos Total",
    "Equipos",
    "Cuota Neto",
    "Cuota Imp.",
    "Cuota Total",
]

COLUMNAS_DATASET_SEGUROMETAL: list[str] = [
    "Nro Linea",
    "Cod Cobranza",
    "Cobranza",
    "Condicion",
    "Propietario",
    "Usuario",
    "Monto Neto",
    "Monto Impuestos",
    "Monto Total",
    "Equipos",
    "Monto Cuota Neto",
    "Monto Cuota Impuestos",
    "Monto Cuota Total",
]


def _filas_json_compat(filas: list[dict]) -> list[dict]:
    """Convierte valores no JSON-serializables (Decimal de los SUM de la
    query) a float para poder persistir el snapshot en la columna JSONB."""
    return [
        {k: (float(v) if isinstance(v, Decimal) else v) for k, v in fila.items()}
        for fila in filas
    ]


class GenerarDatasetGeneralUseCase:
    """Calcula en vivo el dataset general de un ciclo sin persistir nada."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DatasetGeneralPreview:
        with self.uow as uow:
            filas = uow.datasets.get_dataset_general(ciclo_id)
        return DatasetGeneralPreview(
            columnas=COLUMNAS_DATASET_GENERAL,
            filas=filas,
        )


class GenerarDatasetCobranzaUseCase:
    """Calcula en vivo el dataset por cobranza de un ciclo sin persistir nada."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DatasetCobranzaPreview:
        with self.uow as uow:
            filas = uow.datasets.get_dataset_cobranza(ciclo_id)
        return DatasetCobranzaPreview(
            columnas=COLUMNAS_DATASET_COBRANZA,
            filas=filas,
        )


class GenerarDatasetProductoresOtrosUseCase:
    """Calcula en vivo el dataset productores y otros de un ciclo sin
    persistir nada."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DatasetProductoresOtrosPreview:
        with self.uow as uow:
            filas = uow.datasets.get_dataset_productores_otros(ciclo_id)
        return DatasetProductoresOtrosPreview(
            columnas=COLUMNAS_DATASET_PRODUCTORES_OTROS,
            filas=filas,
        )


class GenerarDatasetConcejoUseCase:
    """Calcula en vivo el dataset por concejo de un ciclo sin persistir nada."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DatasetConcejoPreview:
        with self.uow as uow:
            filas = uow.datasets.get_dataset_concejo(ciclo_id)
        return DatasetConcejoPreview(
            columnas=COLUMNAS_DATASET_CONCEJO,
            filas=filas,
        )


class GenerarDatasetEmpleadosUseCase:
    """Calcula en vivo el dataset por empleados de un ciclo sin persistir nada."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DatasetEmpleadosPreview:
        with self.uow as uow:
            filas = uow.datasets.get_dataset_empleados(ciclo_id)
        return DatasetEmpleadosPreview(
            columnas=COLUMNAS_DATASET_EMPLEADOS,
            filas=filas,
        )


class GenerarDatasetSegurometalUseCase:
    """Calcula en vivo el dataset segurometal de un ciclo sin persistir nada."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> DatasetSegurometalPreview:
        with self.uow as uow:
            filas = uow.datasets.get_dataset_segurometal(ciclo_id)
        return DatasetSegurometalPreview(
            columnas=COLUMNAS_DATASET_SEGUROMETAL,
            filas=filas,
        )


class CerrarCicloUseCase:
    """Cierra el ciclo: desmarca el cierre vigente previo, crea el nuevo
    cierre vigente y persiste el snapshot de las planillas (general,
    cobranza, concejo, empleados, segurometal y productores_y_otros)."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> CierreEntity:
        with self.uow as uow:
            if uow.ciclos.get_x_id(ciclo_id) is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            prev = uow.cierres.get_cierre_vigente(ciclo_id)
            if prev is not None:
                uow.cierres.update(CierreEdit(id=prev.id, vigente=False))

            nuevo = uow.cierres.add(CierreCreate(ciclo_id=ciclo_id, vigente=True))

            planilla_general = self._get_o_crear_planilla(
                uow, "general", "Dataset general por linea"
            )
            filas_general = uow.datasets.get_dataset_general(ciclo_id)
            uow.datasets.add(
                DatasetCreate(
                    cierre_id=nuevo.id,
                    planilla_id=planilla_general.id,
                    datos={
                        "columnas": COLUMNAS_DATASET_GENERAL,
                        "filas": _filas_json_compat(filas_general),
                    },
                )
            )

            planilla_cobranza = self._get_o_crear_planilla(
                uow, "cobranza", "Dataset general por cobranza"
            )
            filas_cobranza = uow.datasets.get_dataset_cobranza(ciclo_id)
            uow.datasets.add(
                DatasetCreate(
                    cierre_id=nuevo.id,
                    planilla_id=planilla_cobranza.id,
                    datos={
                        "columnas": COLUMNAS_DATASET_COBRANZA,
                        "filas": _filas_json_compat(filas_cobranza),
                    },
                )
            )

            planilla_concejo = self._get_o_crear_planilla(
                uow, "concejo", "Dataset concejo por cobranza"
            )
            filas_concejo = uow.datasets.get_dataset_concejo(ciclo_id)
            uow.datasets.add(
                DatasetCreate(
                    cierre_id=nuevo.id,
                    planilla_id=planilla_concejo.id,
                    datos={
                        "columnas": COLUMNAS_DATASET_CONCEJO,
                        "filas": _filas_json_compat(filas_concejo),
                    },
                )
            )

            planilla_empleados = self._get_o_crear_planilla(
                uow, "empleados", "Dataset empleados por cobranza"
            )
            filas_empleados = uow.datasets.get_dataset_empleados(ciclo_id)
            uow.datasets.add(
                DatasetCreate(
                    cierre_id=nuevo.id,
                    planilla_id=planilla_empleados.id,
                    datos={
                        "columnas": COLUMNAS_DATASET_EMPLEADOS,
                        "filas": _filas_json_compat(filas_empleados),
                    },
                )
            )

            planilla_segurometal = self._get_o_crear_planilla(
                uow, "segurometal", "Dataset segurometal por linea"
            )
            filas_segurometal = uow.datasets.get_dataset_segurometal(ciclo_id)
            uow.datasets.add(
                DatasetCreate(
                    cierre_id=nuevo.id,
                    planilla_id=planilla_segurometal.id,
                    datos={
                        "columnas": COLUMNAS_DATASET_SEGUROMETAL,
                        "filas": _filas_json_compat(filas_segurometal),
                    },
                )
            )

            planilla_productores_otros = self._get_o_crear_planilla(
                uow, "productores_y_otros", "Dataset productores y otros por cobranza"
            )
            filas_productores_otros = uow.datasets.get_dataset_productores_otros(
                ciclo_id
            )
            uow.datasets.add(
                DatasetCreate(
                    cierre_id=nuevo.id,
                    planilla_id=planilla_productores_otros.id,
                    datos={
                        "columnas": COLUMNAS_DATASET_PRODUCTORES_OTROS,
                        "filas": _filas_json_compat(filas_productores_otros),
                    },
                )
            )

            GenerarAsientoPdfUseCase(self.uow)._ejecutar_en(uow, ciclo_id)
            GenerarFacturaPdfUseCase(self.uow)._ejecutar_en(uow, ciclo_id)

            uow.commit()
            return uow.cierres.get_cierre_x_id(nuevo.id) or nuevo

    @staticmethod
    def _get_o_crear_planilla(
        uow: UnitOfWorkPort, nombre: str, descripcion: str
    ) -> PlanillaEntity:
        planillas = uow.planillas.get_plantillas(nombre_like=nombre)
        if planillas:
            return planillas[0]
        return uow.planillas.add(
            PlanillaCreate(
                nombre=nombre,
                descripcion=descripcion,
            )
        )


class EstadoCierreUseCase:
    """Estado del cierre vigente de un ciclo (None si no hay cierre)."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> CierreEntity | None:
        with self.uow as uow:
            if uow.ciclos.get_x_id(ciclo_id) is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            return uow.cierres.get_cierre_vigente(ciclo_id)


class ReabrirCicloUseCase:
    """Reabre un ciclo: desmarca su cierre vigente (``vigente=False``).

    Tras reabrir, las cuotas del ciclo dejan de estar "pagadas" y se pueden
    corregir. El cierre anterior y sus snapshots se conservan como historial.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> None:
        with self.uow as uow:
            if uow.ciclos.get_x_id(ciclo_id) is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            cierre = uow.cierres.get_cierre_vigente(ciclo_id)
            if cierre is None:
                raise CierreVigenteNoEncontradoError(ciclo_id)
            uow.cierres.update(CierreEdit(id=cierre.id, vigente=False))
            uow.commit()


_EXPORTADORES = {
    "general": (
        GenerarDatasetGeneralUseCase,
        exportar_dataset_general_excel,
        "Plantilla_General",
    ),
    "cobranza": (
        GenerarDatasetCobranzaUseCase,
        exportar_dataset_cobranza_excel,
        "Plantilla_Cobranza",
    ),
    "concejo": (
        GenerarDatasetConcejoUseCase,
        exportar_dataset_concejo_excel,
        "Plantilla_Concejo",
    ),
    "empleados": (
        GenerarDatasetEmpleadosUseCase,
        exportar_dataset_empleados_excel,
        "Plantilla_Empleados",
    ),
    "segurometal": (
        GenerarDatasetSegurometalUseCase,
        exportar_dataset_segurometal_excel,
        "Plantilla_Segurometal",
    ),
    "productores_otros": (
        GenerarDatasetProductoresOtrosUseCase,
        exportar_dataset_productores_otros_excel,
        "Plantilla_Prod_y_Otros",
    ),
}


class ExportarDatasetExcelUseCase:
    """Genera el Excel de una planilla del ciclo por su condición.

    Devuelve `(contenido, nombre_archivo)`: los bytes del `.xlsx` y el nombre
    del adjunto (por ejemplo `Plantilla_General_202610.xlsx`).
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int, tipo: str) -> tuple[bytes, str]:
        if tipo not in _EXPORTADORES:
            raise ValueError(f"Tipo de exportación desconocido: {tipo}")
        use_case_cls, exportar, nombre_planilla = _EXPORTADORES[tipo]
        with self.uow as uow:
            ciclo = uow.ciclos.get_x_id(ciclo_id)
            if ciclo is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            anio_mes = ciclo.anio_mes or (ciclo.anio * 100 + ciclo.mes)
        preview = use_case_cls(self.uow).execute(ciclo_id)
        contenido = exportar(preview, anio_mes)
        nombre_archivo = f"{nombre_planilla}_{anio_mes}.xlsx"
        return contenido, nombre_archivo
