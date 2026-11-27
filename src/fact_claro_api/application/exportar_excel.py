"""Exportación de datasets a Excel con openpyxl."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from fact_claro_api.domain.dto.consultas import (
    DatasetCobranzaPreview,
    DatasetConcejoPreview,
    DatasetEmpleadosPreview,
    DatasetGeneralPreview,
    DatasetProductoresOtrosPreview,
    DatasetSegurometalPreview,
    ResumenLineaPreview,
)


def _exportar(preview, anio_mes: int, titulo: str) -> bytes:
    """Genera un .xlsx de una sola hoja y devuelve los bytes.

    Hoja ``{titulo}_{anio_mes}``: fila 1 = columnas (negrita), el resto =
    valores en el orden de ``preview.columnas``.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"{titulo}_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_resumen_excel(preview: ResumenLineaPreview, anio_mes: int) -> bytes:
    """Genera el .xlsx del resumen por línea de cobranzas (hoja Resumen_Linea)."""
    return _exportar(preview, anio_mes, "Resumen_Linea")


def exportar_dataset_general_excel(
    preview: DatasetGeneralPreview, anio_mes: int
) -> bytes:
    """Genera el .xlsx del dataset general (hoja Plantilla_General)."""
    return _exportar(preview, anio_mes, "Plantilla_General")


def exportar_dataset_concejo_excel(
    preview: DatasetConcejoPreview, anio_mes: int
) -> bytes:
    """Genera el .xlsx del dataset por concejo (hoja Plantilla_Concejo)."""
    return _exportar(preview, anio_mes, "Plantilla_Concejo")


def exportar_dataset_empleados_excel(
    preview: DatasetEmpleadosPreview, anio_mes: int
) -> bytes:
    """Genera el .xlsx del dataset por empleados (hoja Plantilla_Empleados)."""
    return _exportar(preview, anio_mes, "Plantilla_Empleados")


def exportar_dataset_segurometal_excel(
    preview: DatasetSegurometalPreview, anio_mes: int
) -> bytes:
    """Genera el .xlsx del dataset segurometal (hoja Plantilla_Segurometal)."""
    return _exportar(preview, anio_mes, "Plantilla_Segurometal")


def exportar_dataset_cobranza_excel(
    preview: DatasetCobranzaPreview, anio_mes: int
) -> bytes:
    """Genera el .xlsx del dataset por cobranza (hoja Plantilla_Cobranza)."""
    return _exportar(preview, anio_mes, "Plantilla_Cobranza")


def exportar_dataset_productores_otros_excel(
    preview: DatasetProductoresOtrosPreview, anio_mes: int
) -> bytes:
    """Genera el .xlsx del dataset productores y otros (hoja
    Plantilla_Prod_y_Otros)."""
    return _exportar(preview, anio_mes, "Plantilla_Prod_y_Otros")
