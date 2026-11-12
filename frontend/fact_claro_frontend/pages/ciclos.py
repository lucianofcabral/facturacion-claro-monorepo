"""Página de ciclos: listado paginado con totales (solo lectura)."""

import reflex as rx

from ..components.layout import shell
from ..state import CiclosState


def ciclos_tabla() -> rx.Component:
    """Tabla de ciclos con métricas y totales formateados."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.table.column_header_cell("Periodo"),
                rx.table.column_header_cell("Nombre"),
                rx.table.column_header_cell("Cierre"),
                rx.table.column_header_cell("Docs"),
                rx.table.column_header_cell("Líneas"),
                rx.table.column_header_cell("Cuotas"),
                rx.table.column_header_cell("IVA 27"),
                rx.table.column_header_cell("IVA 21"),
                rx.table.column_header_cell("IVA 10,5"),
                rx.table.column_header_cell("Total factura"),
                rx.table.column_header_cell("Factura"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                CiclosState.ciclos_tabla,
                lambda ciclo: rx.table.row(
                    rx.table.row_header_cell(ciclo["periodo"]),
                    rx.table.cell(
                        rx.cond(ciclo["nombre_largo"], ciclo["nombre_largo"], "—")
                    ),
                    rx.table.cell(ciclo["cierre"]),
                    rx.table.cell(ciclo["cant_documentos"]),
                    rx.table.cell(ciclo["cant_lineas"]),
                    rx.table.cell(ciclo["cant_cuotas"]),
                    rx.table.cell(ciclo["iva27_fmt"]),
                    rx.table.cell(ciclo["iva21_fmt"]),
                    rx.table.cell(ciclo["iva10_5_fmt"]),
                    rx.table.cell(rx.text(ciclo["total_factura_fmt"], weight="bold")),
                    rx.table.cell(
                        rx.button(
                            rx.cond(
                                CiclosState.descargando == ciclo["id"],
                                rx.spinner(size="1"),
                                rx.icon("download", size=14),
                            ),
                            "PDF",
                            size="1",
                            variant="soft",
                            on_click=CiclosState.descargar_factura(ciclo["id"]),
                            disabled=CiclosState.descargando == ciclo["id"],
                        )
                    ),
                ),
            ),
        ),
        width="100%",
    )


def ciclos_paginacion() -> rx.Component:
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=16),
            "Anterior",
            on_click=CiclosState.pagina_anterior,
            disabled=CiclosState.pagina <= 1,
            variant="soft",
            color_scheme="gray",
            size="2",
        ),
        rx.text(
            "Página ",
            CiclosState.pagina,
            " de ",
            CiclosState.total_paginas,
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            rx.icon("chevron-right", size=16),
            on_click=CiclosState.pagina_siguiente,
            disabled=CiclosState.pagina >= CiclosState.total_paginas,
            variant="soft",
            color_scheme="gray",
            size="2",
        ),
        spacing="4",
        align="center",
        justify="center",
        width="100%",
    )


def ciclos_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Ciclos", size="7", as_="h1"),
            rx.text(
                "Ciclos de facturación y sus cierres.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        rx.cond(
            CiclosState.error != "",
            rx.text(
                CiclosState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            CiclosState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CiclosState.ciclos_tabla.length() > 0,
                rx.vstack(
                    ciclos_tabla(),
                    ciclos_paginacion(),
                    spacing="5",
                    width="100%",
                ),
                rx.card(
                    rx.text(
                        "No hay ciclos para mostrar.",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
    )
