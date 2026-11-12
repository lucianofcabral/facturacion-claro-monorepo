"""Página placeholder de ciclos de facturación."""

import reflex as rx

from ..components.layout import section_page


def ciclos_page() -> rx.Component:
    return section_page(
        "Ciclos",
        "Ciclos de facturación y sus cierres.",
    )
