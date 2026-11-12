"""Páginas de catálogos.

Conceptos ya tiene su listado real (slice 3b-1); planes, cobranzas y líneas
siguen como placeholders hasta sus propios slices.
"""

import reflex as rx

from ..components.layout import section_page, shell
from ..state import ConceptosState


def conceptos_table() -> rx.Component:
    """Tabla de solo lectura con el catálogo de conceptos."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.table.column_header_cell("id_concepto"),
                rx.table.column_header_cell("Concepto"),
                rx.table.column_header_cell("Tipo"),
                rx.table.column_header_cell("Extra factura"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                ConceptosState.conceptos,
                lambda concepto: rx.table.row(
                    rx.table.row_header_cell(concepto["id_concepto"]),
                    rx.table.cell(rx.cond(concepto["concepto"], concepto["concepto"], "—")),
                    rx.table.cell(
                        rx.cond(concepto["tipo_concepto"], concepto["tipo_concepto"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(
                            concepto["extra_factura"],
                            rx.badge("Sí", color_scheme="green", variant="soft"),
                            rx.badge("No", color_scheme="gray", variant="soft"),
                        )
                    ),
                ),
            ),
        ),
        width="100%",
    )


def conceptos_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Conceptos", size="7", as_="h1"),
            rx.text(
                "Catálogo de conceptos facturables.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        rx.cond(
            ConceptosState.error != "",
            rx.text(
                ConceptosState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            ConceptosState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                ConceptosState.conceptos.length() > 0,
                conceptos_table(),
                rx.card(
                    rx.text(
                        "No hay conceptos para mostrar.",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
    )


def planes_page() -> rx.Component:
    return section_page(
        "Planes",
        "Catálogo de planes de telefonía.",
    )


def cobranzas_page() -> rx.Component:
    return section_page(
        "Cobranzas",
        "Catálogo de cobranzas y medios de pago.",
    )


def lineas_page() -> rx.Component:
    return section_page(
        "Líneas",
        "Catálogo de líneas telefónicas.",
    )
