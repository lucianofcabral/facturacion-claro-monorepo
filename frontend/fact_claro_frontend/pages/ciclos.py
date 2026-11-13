"""Páginas de ciclos: listado de cards y detalle de un ciclo."""

import reflex as rx

from ..components.layout import shell
from ..state import CicloDetalleState, CiclosState
from .resumen import resumen_checkboxes, resumen_tabla


def ciclo_card(ciclo) -> rx.Component:
    """Card de un ciclo: título, periodo, cierre, métricas y total."""
    return rx.card(
        rx.vstack(
            rx.vstack(
                rx.heading(
                    rx.cond(
                        ciclo["nombre_largo"],
                        ciclo["nombre_largo"],
                        ciclo["periodo"],
                    ),
                    size="4",
                    as_="h2",
                ),
                rx.text(
                    "Periodo ",
                    ciclo["periodo"],
                    size="2",
                    color=rx.color("gray", 11),
                ),
                rx.text(
                    "Cierre: ",
                    ciclo["cierre"],
                    size="2",
                    color=rx.color("gray", 11),
                ),
                spacing="1",
                align="start",
                width="100%",
            ),
            rx.separator(width="100%"),
            rx.text(
                "Docs ",
                ciclo["cant_documentos"],
                " · Líneas ",
                ciclo["cant_lineas"],
                " · Cuotas ",
                ciclo["cant_cuotas"],
                size="2",
                color=rx.color("gray", 11),
            ),
            rx.text(
                "Total factura: $",
                ciclo["total_factura_fmt"],
                size="4",
                weight="bold",
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        width="100%",
    )


def ciclo_card_link(ciclo) -> rx.Component:
    """Card clickeable: navega al detalle del ciclo."""
    return rx.link(
        ciclo_card(ciclo),
        href="/ciclos/" + ciclo["id"].to_string(),
        underline="none",
        width="100%",
    )


def ciclos_grid() -> rx.Component:
    """Grilla de cards (1 columna en mobile, 2 en desktop)."""
    return rx.grid(
        rx.foreach(CiclosState.ciclos_tabla, ciclo_card_link),
        columns=rx.breakpoints(initial="1", md="2"),
        spacing="4",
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
                    ciclos_grid(),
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


def ciclo_detalle_encabezado() -> rx.Component:
    return rx.vstack(
        rx.link(
            rx.button(
                rx.icon("arrow-left", size=16),
                "Ciclos",
                variant="soft",
                color_scheme="gray",
                size="2",
            ),
            href="/ciclos",
            underline="none",
        ),
        rx.heading(
            "Ciclo ",
            CicloDetalleState.periodo,
            size="7",
            as_="h1",
        ),
        rx.cond(
            CicloDetalleState.nombre != "",
            rx.text(
                CicloDetalleState.nombre,
                size="3",
                color=rx.color("gray", 11),
            ),
            rx.fragment(),
        ),
        rx.text(
            "Cierre: ",
            CicloDetalleState.cierre,
            size="2",
            color=rx.color("gray", 11),
        ),
        spacing="2",
        width="100%",
        align="start",
    )


def ciclo_detalle_boton_factura() -> rx.Component:
    return rx.button(
        rx.cond(
            CicloDetalleState.descargando,
            rx.spinner(size="1"),
            rx.icon("download", size=16),
        ),
        "Descargar factura PDF",
        on_click=CicloDetalleState.descargar_factura,
        disabled=CicloDetalleState.descargando,
        size="3",
    )


def ciclo_detalle_page() -> rx.Component:
    return shell(
        ciclo_detalle_encabezado(),
        rx.hstack(
            ciclo_detalle_boton_factura(),
            width="100%",
            justify="start",
        ),
        rx.cond(
            CicloDetalleState.error != "",
            rx.text(
                CicloDetalleState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            CicloDetalleState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.vstack(
                rx.card(
                    rx.vstack(
                        rx.text("Cobranzas", size="2", weight="medium"),
                        resumen_checkboxes(CicloDetalleState),
                        spacing="2",
                        width="100%",
                        align="start",
                    ),
                    width="100%",
                ),
                rx.cond(
                    CicloDetalleState.seleccionadas.length() > 0,
                    rx.cond(
                        CicloDetalleState.resumen_celdas.length() > 0,
                        resumen_tabla(CicloDetalleState),
                        rx.card(
                            rx.text(
                                "Sin datos para las cobranzas seleccionadas.",
                                size="2",
                                color=rx.color("gray", 11),
                            ),
                            width="100%",
                        ),
                    ),
                    rx.card(
                        rx.text(
                            "Seleccioná cobranzas para ver el resumen.",
                            size="2",
                            color=rx.color("gray", 11),
                        ),
                        width="100%",
                    ),
                ),
                spacing="4",
                width="100%",
            ),
        ),
    )
