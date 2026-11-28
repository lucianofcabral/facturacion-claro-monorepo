"""Helpers de maquetado compartidos por los renderers de PDF con reportlab.

`generar_factura_pdf` y `generar_asiento_pdf` comparten el formato de moneda
es-AR, la construcción de celdas y tablas y las abreviaturas de meses. Cada
generador conserva su propio layout (estilos, anchos y columnas propios no
viven acá) y sus propios formatos de fecha: `_mes_anio` en la factura y
`_fecha_periodo`/`_fecha_corta` en el asiento.
"""

from decimal import Decimal

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Table, TableStyle

MESES_ABREV = {
    1: "ene.",
    2: "feb.",
    3: "mar.",
    4: "abr.",
    5: "may.",
    6: "jun.",
    7: "jul.",
    8: "ago.",
    9: "sep.",
    10: "oct.",
    11: "nov.",
    12: "dic.",
}

_CENTESIMOS = Decimal("0.01")


def moneda(valor: Decimal) -> str:
    """Formatea un Decimal como moneda es-AR: miles con '.', decimales con
    ',' y 2 decimales (ej. '5.446.980,27'). El cero se muestra '0,00'."""
    negativo = valor < 0
    entero, decimal = format(abs(valor).quantize(_CENTESIMOS), "f").split(".")
    parte_entera = f"{int(entero):,}".replace(",", ".")
    texto = f"{parte_entera},{decimal}"
    return f"-{texto}" if negativo else texto


def parrafo(texto: str, estilo: ParagraphStyle) -> Paragraph:
    """Envuelve el texto de una celda en un `Paragraph` con el estilo dado."""
    return Paragraph(texto, estilo)


def tabla(datos: list[list], anchos: list[float], estilos: list) -> Table:
    """Arma una `Table` con anchos en mm, encabezado repetido y estilo propio."""
    armada = Table(datos, colWidths=[a * mm for a in anchos], repeatRows=1)
    armada.setStyle(TableStyle(estilos))
    return armada
