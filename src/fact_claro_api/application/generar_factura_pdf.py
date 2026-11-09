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
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from fact_claro_api.domain.dto.consultas import FacturaValores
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


def _mes_anio(fecha: date) -> str:
    """Mes y año abreviados: 'jul. 2025'."""
    return f"{_MESES_ABREV[fecha.month]} {fecha.year}"


def _celda(texto: str, estilo: ParagraphStyle) -> Paragraph:
    return Paragraph(texto, estilo)


def _tabla(datos: list[list], anchos: list[float], estilos: list) -> Table:
    tabla = Table(datos, colWidths=[a * mm for a in anchos], repeatRows=1)
    tabla.setStyle(TableStyle(estilos))
    return tabla


def _fila_resumen(
    etiqueta: str, monto: Decimal, estilo: ParagraphStyle, sangria: bool = False
) -> list:
    texto = ("&nbsp;&nbsp;&nbsp;" if sangria else "") + etiqueta
    return [_celda(texto, estilo), _celda(_moneda(monto), estilo)]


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
    story.append(_celda(f"FACTURA CLARO Nº {valores.nro_factura}", titulo))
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
    resumen = _tabla(
        filas_resumen,
        [150, 38],
        [("GRID", (0, 0), (-1, -1), 0.4, colors.grey)],
    )
    story.append(resumen)
    story.append(Spacer(1, 6 * mm))

    # ---- Consumo con Impuestos ----
    filas_consumo = [
        [
            _celda("Consumo con Impuestos", negrita),
            _celda("", celda),
            _celda("", celda),
            _celda("", celda),
        ],
        [
            _celda("", celda),
            _celda("Con Impuestos", celda_der),
            _celda("Neto", celda_der),
            _celda("Impuestos", celda_der),
        ],
        [
            _celda(
                "Consumo De Líneas Cobradas A Productores, Consejeros, "
                "Otros Y Personal",
                celda,
            ),
            _celda(_moneda(valores.consumo_otro_bruto), celda_der),
            _celda(_moneda(valores.consumo_otro_neto), celda_der),
            _celda(_moneda(valores.consumo_otro_imp), celda_der),
        ],
        [
            _celda("Cuotas Equipos Cobrados A Otros", celda),
            _celda(_moneda(valores.cuota_otros), celda_der),
            _celda(_moneda(valores.cuota_otros_neto), celda_der),
            _celda(_moneda(valores.cuota_otros_imp), celda_der),
        ],
        [
            _celda("Consumo De Líneas Pagadas por Segurometal", celda),
            _celda(_moneda(valores.consumo_sm_bruto), celda_der),
            _celda(_moneda(valores.consumo_sm_neto), celda_der),
            _celda(_moneda(valores.consumo_sm_imp), celda_der),
        ],
        [
            _celda("Cuotas Equipos Pagados Por Segurometal", celda),
            _celda(_moneda(valores.cuota_smm), celda_der),
            _celda(_moneda(valores.cuota_smm_neto), celda_der),
            _celda(_moneda(valores.cuota_smm_imp), celda_der),
        ],
    ]
    consumo_tabla = _tabla(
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
        _celda(
            f"PERIODO DE FACTURACION: {_mes_anio(inicio)}    "
            f"De {inicio.isoformat()} a {fin.isoformat()}",
            normal,
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(
        _celda(
            f"El importe de IVA NO Computable: {_moneda(valores.no_computable)}",
            negrita,
        )
    )

    doc.build(story)
    return buffer.getvalue()
