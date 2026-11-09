"""Renderer del asiento contable de un cierre como PDF con reportlab.

Reproduce el layout del asiento_YYYYMM.xlsx histórico: bloque contable,
imputaciones, detalle de IVA y asiento de ajuste. Moneda en formato es-AR
(miles con '.', decimales con ',', 2 decimales).
"""

from datetime import date
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from fact_claro_api.domain.dto.consultas import AsientoValores
from fact_claro_api.domain.entities import CicloEntity

_MESES_ABREV = {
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


def _moneda(valor: Decimal) -> str:
    """Formatea un Decimal como moneda es-AR: miles con '.', decimales con
    ',' y 2 decimales (ej. '5.446.980,27'). El cero se muestra '0,00'."""
    negativo = valor < 0
    entero, decimal = format(abs(valor).quantize(_CENTESIMOS), "f").split(".")
    parte_entera = f"{int(entero):,}".replace(",", ".")
    texto = f"{parte_entera},{decimal}"
    return f"-{texto}" if negativo else texto


def _fecha_periodo(fecha: date) -> str:
    """Fecha en formato '02 jul. 2025'."""
    return f"{fecha.day:02d} {_MESES_ABREV[fecha.month]} {fecha.year}"


def _fecha_corta(fecha: date) -> str:
    """Fecha en formato 'dd/mm/yyyy'."""
    return f"{fecha.day:02d}/{fecha.month:02d}/{fecha.year}"


def _celda(texto: str, estilo: ParagraphStyle) -> Paragraph:
    return Paragraph(texto, estilo)


def _tabla(datos: list[list], anchos: list[float], estilos: list) -> Table:
    tabla = Table(datos, colWidths=[a * mm for a in anchos], repeatRows=1)
    tabla.setStyle(TableStyle(estilos))
    return tabla


def generar_asiento_pdf(
    valores: AsientoValores, ciclo: CicloEntity, fecha_documento: date
) -> bytes:
    """Genera el PDF del asiento contable y devuelve los bytes del archivo."""
    inicio = ciclo.fecha_inicio or date(ciclo.anio, ciclo.mes, 1)
    fin = ciclo.fecha_fin or inicio

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    muestras = getSampleStyleSheet()
    titulo = ParagraphStyle(
        "TituloAsiento", parent=muestras["Title"], alignment=TA_CENTER, fontSize=14
    )
    normal = ParagraphStyle(
        "NormalAsiento", parent=muestras["Normal"], fontSize=9, leading=12
    )
    negrita = ParagraphStyle("NegritaAsiento", parent=normal, fontName="Helvetica-Bold")
    celda = ParagraphStyle(
        "CeldaAsiento", parent=muestras["Normal"], fontSize=8.5, leading=11
    )
    celda_der = ParagraphStyle("CeldaAsientoDer", parent=celda, alignment=TA_RIGHT)
    celda_header = ParagraphStyle(
        "CeldaAsientoHeader",
        parent=celda,
        fontName="Helvetica-Bold",
        alignment=TA_RIGHT,
        textColor=colors.white,
    )
    celda_header_izq = ParagraphStyle(
        "CeldaAsientoHeaderIzq",
        parent=celda_header,
        alignment=TA_LEFT,
    )

    story: list = []
    story.append(_celda("CONTABILIZACIÓN DE LA FACTURA DE CLARO", titulo))
    story.append(
        _celda(f"Período: {_fecha_periodo(inicio)} - {_fecha_periodo(fin)}", normal)
    )
    story.append(_celda(f"Mes: {_fecha_corta(inicio)}", normal))
    story.append(Spacer(1, 6 * mm))

    # ---- Bloque contable ----
    fecha_txt = _fecha_corta(fecha_documento)
    contable = _tabla(
        [
            [
                _celda(fecha_txt, celda_header_izq),
                _celda("", celda_header_izq),
                _celda("", celda_header_izq),
                _celda("DEBE", celda_header),
                _celda("HABER", celda_header),
            ],
            [
                _celda("", celda),
                _celda("803-26-0500/0", celda),
                _celda("SERVICIOS DE TELEFONOS", celda),
                _celda(_moneda(valores.servicios_telefonos), celda_der),
                _celda("", celda),
            ],
            [
                _celda("", celda),
                _celda("103-50-0200/7", celda),
                _celda("I.V.A.-CRED.FISC.PRORRATEABLE", celda),
                _celda(_moneda(valores.total_iva), celda_der),
                _celda("", celda),
            ],
            [
                _celda("", celda),
                _celda("803-27-0600/0", celda),
                _celda("I.I.B.B. - PCIA. DE SANTA FE", celda),
                _celda(_moneda(valores.iibb), celda_der),
                _celda("", celda),
            ],
            [
                _celda("", celda),
                _celda("1041", celda),
                _celda("AMX ARGENTINA S.A.", celda),
                _celda("", celda),
                _celda(_moneda(valores.haber), celda_der),
            ],
        ],
        [20, 32, 72, 32, 32],
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f5866")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("SPAN", (0, 0), (0, 0)),
        ],
    )
    story.append(contable)
    story.append(Spacer(1, 6 * mm))

    # ---- Imputaciones ----
    imputaciones = _tabla(
        [
            [_celda("IMPUTACIONES:", negrita), _celda("", celda)],
            [
                _celda("SERVICIOS DE TELEFONOS:", negrita),
                _celda("TOTAL DE CONSUMOS + IMPUESTO INTERNO 5,2632 %", celda),
            ],
            [
                _celda("I.V.A.-CRED.FISC.PRORRATEABLE:", negrita),
                _celda("IVA 21% + IVA 27% + IVA 10,5%", celda),
            ],
            [
                _celda("I.I.B.B. - PCIA. DE SANTA FE:", negrita),
                _celda("Perc IIBB Sta Fe RG15/1997 S/Documentación", celda),
            ],
        ],
        [72, 116],
        [("VALIGN", (0, 0), (-1, -1), "TOP")],
    )
    story.append(imputaciones)
    story.append(Spacer(1, 6 * mm))

    # ---- Bloque IVA ----
    filas_iva = [
        [
            _celda("Iva 27,00%", celda),
            _celda(_moneda(valores.iva27), celda_der),
            _celda("", celda),
        ],
        [
            _celda("Iva 21,00%", celda),
            _celda(_moneda(valores.iva21), celda_der),
            _celda("", celda),
        ],
    ]
    if valores.iva10_5 != 0:
        filas_iva.append(
            [
                _celda("Iva 10,50%", celda),
                _celda(_moneda(valores.iva10_5), celda_der),
                _celda("", celda),
            ]
        )
    filas_iva += [
        [
            _celda("TOTAL DE IVA DE LA FACTURA DE CLARO", negrita),
            _celda("", celda),
            _celda(_moneda(valores.total_iva), celda_der),
        ],
        [
            _celda("IVA A CARGO DE SEGUROMETAL", negrita),
            _celda("", celda),
            _celda(_moneda(valores.sm_total), celda_der),
        ],
        [
            _celda("de equipos", celda),
            _celda(_moneda(valores.sm_equipos), celda_der),
            _celda("", celda),
        ],
        [
            _celda("de líneas", celda),
            _celda(_moneda(valores.sm_lineas), celda_der),
            _celda("", celda),
        ],
        [
            _celda("IVA QUE NO CORRESPONDE A SEGUROMETAL", negrita),
            _celda("", celda),
            _celda(_moneda(valores.no_computable), celda_der),
        ],
        [_celda("IVA - NO COMPUTABLE", celda), _celda("", celda), _celda("", celda)],
    ]
    bloque_iva = _tabla(
        filas_iva,
        [92, 48, 48],
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ],
    )
    story.append(bloque_iva)
    story.append(Spacer(1, 6 * mm))

    # ---- Asiento de ajuste ----
    story.append(_celda("ASIENTO DE AJUSTE A CONTABILIZAR", negrita))
    story.append(Spacer(1, 2 * mm))
    ajuste = _tabla(
        [
            [
                _celda(_fecha_corta(fecha_documento), celda_header_izq),
                _celda("Descripción", celda_header_izq),
                _celda("DEBE", celda_header),
                _celda("HABER", celda_header),
            ],
            [
                _celda("", celda),
                _celda("803-26-0500/0 SERVICIOS DE TELEFONOS", celda),
                _celda(_moneda(valores.no_computable), celda_der),
                _celda("", celda),
            ],
            [
                _celda("", celda),
                _celda("103-50-0200/7 IVA CRED.FISC. PRORRATEABLE", celda),
                _celda("", celda),
                _celda(_moneda(valores.no_computable), celda_der),
            ],
        ],
        [24, 108, 34, 34],
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f5866")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ],
    )
    story.append(ajuste)

    doc.build(story)
    return buffer.getvalue()
