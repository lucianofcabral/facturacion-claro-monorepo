"""Renderer del asiento contable de un cierre como PDF con reportlab.

Reproduce el layout del asiento_YYYYMM.xlsx histórico: bloque contable,
imputaciones, detalle de IVA y asiento de ajuste. Moneda en formato es-AR
(miles con '.', decimales con ',', 2 decimales).
"""

from datetime import date
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Spacer

from fact_claro_api.application.pdf_comun import MESES_ABREV, moneda, parrafo, tabla
from fact_claro_api.domain.dto.consultas import AsientoValores
from fact_claro_api.domain.entities import CicloEntity


def _fecha_periodo(fecha: date) -> str:
    """Fecha en formato '02 jul. 2025'."""
    return f"{fecha.day:02d} {MESES_ABREV[fecha.month]} {fecha.year}"


def _fecha_corta(fecha: date) -> str:
    """Fecha en formato 'dd/mm/yyyy'."""
    return f"{fecha.day:02d}/{fecha.month:02d}/{fecha.year}"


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
    story.append(parrafo("CONTABILIZACIÓN DE LA FACTURA DE CLARO", titulo))
    story.append(
        parrafo(f"Período: {_fecha_periodo(inicio)} - {_fecha_periodo(fin)}", normal)
    )
    story.append(parrafo(f"Mes: {_fecha_corta(inicio)}", normal))
    story.append(Spacer(1, 6 * mm))

    # ---- Bloque contable ----
    fecha_txt = _fecha_corta(fecha_documento)
    contable = tabla(
        [
            [
                parrafo(fecha_txt, celda_header_izq),
                parrafo("", celda_header_izq),
                parrafo("", celda_header_izq),
                parrafo("DEBE", celda_header),
                parrafo("HABER", celda_header),
            ],
            [
                parrafo("", celda),
                parrafo("803-26-0500/0", celda),
                parrafo("SERVICIOS DE TELEFONOS", celda),
                parrafo(moneda(valores.servicios_telefonos), celda_der),
                parrafo("", celda),
            ],
            [
                parrafo("", celda),
                parrafo("103-50-0200/7", celda),
                parrafo("I.V.A.-CRED.FISC.PRORRATEABLE", celda),
                parrafo(moneda(valores.total_iva), celda_der),
                parrafo("", celda),
            ],
            [
                parrafo("", celda),
                parrafo("803-27-0600/0", celda),
                parrafo("I.I.B.B. - PCIA. DE SANTA FE", celda),
                parrafo(moneda(valores.iibb), celda_der),
                parrafo("", celda),
            ],
            [
                parrafo("", celda),
                parrafo("1041", celda),
                parrafo("AMX ARGENTINA S.A.", celda),
                parrafo("", celda),
                parrafo(moneda(valores.haber), celda_der),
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
    imputaciones = tabla(
        [
            [parrafo("IMPUTACIONES:", negrita), parrafo("", celda)],
            [
                parrafo("SERVICIOS DE TELEFONOS:", negrita),
                parrafo("TOTAL DE CONSUMOS + IMPUESTO INTERNO 5,2632 %", celda),
            ],
            [
                parrafo("I.V.A.-CRED.FISC.PRORRATEABLE:", negrita),
                parrafo("IVA 21% + IVA 27% + IVA 10,5%", celda),
            ],
            [
                parrafo("I.I.B.B. - PCIA. DE SANTA FE:", negrita),
                parrafo("Perc IIBB Sta Fe RG15/1997 S/Documentación", celda),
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
            parrafo("Iva 27,00%", celda),
            parrafo(moneda(valores.iva27), celda_der),
            parrafo("", celda),
        ],
        [
            parrafo("Iva 21,00%", celda),
            parrafo(moneda(valores.iva21), celda_der),
            parrafo("", celda),
        ],
    ]
    if valores.iva10_5 != 0:
        filas_iva.append(
            [
                parrafo("Iva 10,50%", celda),
                parrafo(moneda(valores.iva10_5), celda_der),
                parrafo("", celda),
            ]
        )
    filas_iva += [
        [
            parrafo("TOTAL DE IVA DE LA FACTURA DE CLARO", negrita),
            parrafo("", celda),
            parrafo(moneda(valores.total_iva), celda_der),
        ],
        [
            parrafo("IVA A CARGO DE SEGUROMETAL", negrita),
            parrafo("", celda),
            parrafo(moneda(valores.sm_total), celda_der),
        ],
        [
            parrafo("de equipos", celda),
            parrafo(moneda(valores.sm_equipos), celda_der),
            parrafo("", celda),
        ],
        [
            parrafo("de líneas", celda),
            parrafo(moneda(valores.sm_lineas), celda_der),
            parrafo("", celda),
        ],
        [
            parrafo("IVA QUE NO CORRESPONDE A SEGUROMETAL", negrita),
            parrafo("", celda),
            parrafo(moneda(valores.no_computable), celda_der),
        ],
        [parrafo("IVA - NO COMPUTABLE", celda), parrafo("", celda), parrafo("", celda)],
    ]
    bloque_iva = tabla(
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
    story.append(parrafo("ASIENTO DE AJUSTE A CONTABILIZAR", negrita))
    story.append(Spacer(1, 2 * mm))
    ajuste = tabla(
        [
            [
                parrafo(_fecha_corta(fecha_documento), celda_header_izq),
                parrafo("Descripción", celda_header_izq),
                parrafo("DEBE", celda_header),
                parrafo("HABER", celda_header),
            ],
            [
                parrafo("", celda),
                parrafo("803-26-0500/0 SERVICIOS DE TELEFONOS", celda),
                parrafo(moneda(valores.no_computable), celda_der),
                parrafo("", celda),
            ],
            [
                parrafo("", celda),
                parrafo("103-50-0200/7 IVA CRED.FISC. PRORRATEABLE", celda),
                parrafo("", celda),
                parrafo(moneda(valores.no_computable), celda_der),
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
