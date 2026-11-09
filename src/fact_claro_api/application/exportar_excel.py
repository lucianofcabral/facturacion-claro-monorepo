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


def exportar_resumen_excel(preview: ResumenLineaPreview, anio_mes: int) -> bytes:
    """Genera el archivo .xlsx del resumen por línea de cobranzas y devuelve
    los bytes.

    Hoja "Resumen_Linea_{anio_mes}": fila 1 = columnas (negrita), el resto =
    valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Resumen_Linea_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_dataset_general_excel(
    preview: DatasetGeneralPreview, anio_mes: int
) -> bytes:
    """Genera el archivo .xlsx del dataset general y devuelve los bytes.

    Hoja "Plantilla_General_{anio_mes}": fila 1 = columnas (negrita),
    el resto = valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plantilla_General_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_dataset_concejo_excel(
    preview: DatasetConcejoPreview, anio_mes: int
) -> bytes:
    """Genera el archivo .xlsx del dataset por concejo y devuelve los bytes.

    Hoja "Plantilla_Concejo_{anio_mes}": fila 1 = columnas (negrita),
    el resto = valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plantilla_Concejo_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_dataset_empleados_excel(
    preview: DatasetEmpleadosPreview, anio_mes: int
) -> bytes:
    """Genera el archivo .xlsx del dataset por empleados y devuelve los bytes.

    Hoja "Plantilla_Empleados_{anio_mes}": fila 1 = columnas (negrita),
    el resto = valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plantilla_Empleados_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_dataset_segurometal_excel(
    preview: DatasetSegurometalPreview, anio_mes: int
) -> bytes:
    """Genera el archivo .xlsx del dataset segurometal y devuelve los bytes.

    Hoja "Plantilla_Segurometal_{anio_mes}": fila 1 = columnas (negrita),
    el resto = valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plantilla_Segurometal_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_dataset_cobranza_excel(
    preview: DatasetCobranzaPreview, anio_mes: int
) -> bytes:
    """Genera el archivo .xlsx del dataset por cobranza y devuelve los bytes.

    Hoja "Plantilla_Cobranza_{anio_mes}": fila 1 = columnas (negrita),
    el resto = valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plantilla_Cobranza_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exportar_dataset_productores_otros_excel(
    preview: DatasetProductoresOtrosPreview, anio_mes: int
) -> bytes:
    """Genera el archivo .xlsx del dataset productores y otros y devuelve los
    bytes.

    Hoja "Plantilla_Prod_y_Otros_{anio_mes}": fila 1 = columnas (negrita),
    el resto = valores en el orden de `preview.columnas`.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plantilla_Prod_y_Otros_{anio_mes}"
    ws.append(preview.columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in preview.filas:
        ws.append([fila.get(col, "") for col in preview.columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
