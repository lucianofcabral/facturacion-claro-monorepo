"""Páginas placeholder de catálogos (conceptos, planes, cobranzas, líneas).

Las tablas reales llegan en la fase 3b: acá solo se arma la navegación.
"""

import reflex as rx

from ..components.layout import section_page


def conceptos_page() -> rx.Component:
    return section_page(
        "Conceptos",
        "Catálogo de conceptos facturables.",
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
