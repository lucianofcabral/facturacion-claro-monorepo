"""Página placeholder de resumen por línea."""

import reflex as rx

from ..components.layout import section_page


def resumen_page() -> rx.Component:
    return section_page(
        "Resumen por línea",
        "Consumos y totales agrupados por línea.",
    )
