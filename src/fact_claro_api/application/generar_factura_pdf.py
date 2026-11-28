"""Renderer de la factura de Claro de un cierre como PDF con reportlab.

Reproduce el layout del factura_YYYYMM.xlsx histórico: consumos y cargos
sin impuestos, desglose de impuestos, cuotas de equipos, tabla de consumo
con impuestos, período de facturación y el IVA no computable del asiento.
Moneda en formato es-AR (miles con '.', decimales con ',', 2 decimales).
"""

from datetime import date
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Spacer

from fact_claro_api.application.pdf_comun import MESES_ABREV, moneda, parrafo, tabla
from fact_claro_api.domain.dto.consultas import FacturaValores
from fact_claro_api.domain.entities import CicloEntity


def _mes_anio(fecha: date) -> str:
    """Mes y año abreviados: 'jul. 2025'."""
    return f"{MESES_ABREV[fecha.month]} {fecha.year}"


def _fila_resumen(
    etiqueta: str, monto: Decimal, estilo: ParagraphStyle, sangria: bool = False
) -> list:
    texto = ("&nbsp;&nbsp;&nbsp;" if sangria else "") + etiqueta
    return [parrafo(texto, estilo), parrafo(moneda(monto), estilo)]


def generar_factura_pdf(valores: FacturaValores, ciclo: CicloEntity) -> bytes:
    """Genera el PDF de la factura de Claro y devuelve los bytes del archivo."""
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
        "TituloFactura", parent=muestras["Title"], alignment=TA_CENTER, fontSize=14
    )
    normal = ParagraphStyle(
        "NormalFactura", parent=muestras["Normal"], fontSize=9, leading=12
    )
    negrita = ParagraphStyle("NegritaFactura", parent=normal, fontName="Helvetica-Bold")
    celda = ParagraphStyle(
        "CeldaFactura", parent=muestras["Normal"], fontSize=8.5, leading=11
    )
    celda_der = ParagraphStyle("CeldaFacturaDer", parent=celda, alignment=TA_RIGHT)

    story: list = []
    story.append(parrafo(f"FACTURA CLARO Nº {valores.nro_factura}", titulo))
    story.append(Spacer(1, 6 * mm))

    filas_resumen = [
        _fila_resumen("Consumos sin Impuestos", valores.consumo_neto, celda),
        _fila_resumen("Servicios Móviles", valores.consumo_movil, celda, sangria=True),
        _fila_resumen("Servicios Fijos", valores.consumo_fijo, celda, sangria=True),
        _fila_resumen("Cargos de Cuenta sin Impuestos", valores.cargo_neto, celda),
        _fila_resumen("Bonificaciones", valores.cargo_neto, celda, sangria=True),
        _fila_resumen("Total Sin Impuestos", valores.total_sin_imp, negrita),
        _fila_resumen("IMPUESTOS S/FACTURA", valores.impuestos, celda),
        _fila_resumen("IVA 27%", valores.iva27, celda, sangria=True),
        _fila_resumen("IVA 21%", valores.iva21, celda, sangria=True),
        _fila_resumen("IVA 10,5%", valores.iva10_5, celda, sangria=True),
        _fila_resumen("Impuesto Interno 5.2632%", valores.imint, celda, sangria=True),
        _fila_resumen("Cuotas Equipos", valores.cuota_equipos, celda, sangria=True),
        _fila_resumen("TOTAL FACTURA:", valores.total_final, negrita),
    ]
    resumen = tabla(
        filas_resumen,
        [150, 38],
        [("GRID", (0, 0), (-1, -1), 0.4, colors.grey)],
    )
    story.append(resumen)
    story.append(Spacer(1, 6 * mm))

    # ---- Consumo con Impuestos ----
    filas_consumo = [
        [
            parrafo("Consumo con Impuestos", negrita),
            parrafo("", celda),
            parrafo("", celda),
            parrafo("", celda),
        ],
        [
            parrafo("", celda),
            parrafo("Con Impuestos", celda_der),
            parrafo("Neto", celda_der),
            parrafo("Impuestos", celda_der),
        ],
        [
            parrafo(
                "Consumo De Líneas Cobradas A Productores, Consejeros, "
                "Otros Y Personal",
                celda,
            ),
            parrafo(moneda(valores.consumo_otro_bruto), celda_der),
            parrafo(moneda(valores.consumo_otro_neto), celda_der),
            parrafo(moneda(valores.consumo_otro_imp), celda_der),
        ],
        [
            parrafo("Cuotas Equipos Cobrados A Otros", celda),
            parrafo(moneda(valores.cuota_otros), celda_der),
            parrafo(moneda(valores.cuota_otros_neto), celda_der),
            parrafo(moneda(valores.cuota_otros_imp), celda_der),
        ],
        [
            parrafo("Consumo De Líneas Pagadas por Segurometal", celda),
            parrafo(moneda(valores.consumo_sm_bruto), celda_der),
            parrafo(moneda(valores.consumo_sm_neto), celda_der),
            parrafo(moneda(valores.consumo_sm_imp), celda_der),
        ],
        [
            parrafo("Cuotas Equipos Pagados Por Segurometal", celda),
            parrafo(moneda(valores.cuota_smm), celda_der),
            parrafo(moneda(valores.cuota_smm_neto), celda_der),
            parrafo(moneda(valores.cuota_smm_imp), celda_der),
        ],
    ]
    consumo_tabla = tabla(
        filas_consumo,
        [92, 30, 30, 30],
        [
            ("SPAN", (0, 0), (-1, 0)),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ],
    )
    story.append(consumo_tabla)
    story.append(Spacer(1, 6 * mm))

    # ---- Período e IVA no computable ----
    story.append(
        parrafo(
            f"PERIODO DE FACTURACION: {_mes_anio(inicio)}    "
            f"De {inicio.isoformat()} a {fin.isoformat()}",
            normal,
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(
        parrafo(
            f"El importe de IVA NO Computable: {moneda(valores.no_computable)}",
            negrita,
        )
    )

    doc.build(story)
    return buffer.getvalue()
