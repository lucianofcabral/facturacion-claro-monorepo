"""Página de resumen por línea: tabla genérica por ciclo y cobranzas.

Los componentes de cobranzas/tabla son parametrizables por State para poder
reusarlos en la página de detalle de un ciclo (``CicloDetalleState``).
"""

import reflex as rx

from ..components.layout import shell
from ..components.tablas import cabecera_ordenable
from ..state import ResumenState


def resumen_selector_ciclo() -> rx.Component:
    """Select de ciclos activos (value = id, label YYYY-MM — nombre)."""
    return rx.select.root(
        rx.select.trigger(placeholder="Elegí un ciclo", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.foreach(
                    ResumenState.ciclo_opciones,
                    lambda opcion: rx.select.item(
                        opcion["label"], value=opcion["value"]
                    ),
                ),
            ),
            position="popper",
        ),
        value=ResumenState.ciclo_id.to_string(),
        on_change=ResumenState.seleccionar_ciclo,
    )


def resumen_checkboxes(state=ResumenState) -> rx.Component:
    """Checkboxes de cobranzas presentes en el snapshot del cierre."""
    return rx.cond(
        state.cobranzas_opciones.length() > 0,
        rx.flex(
            rx.foreach(
                state.cobranzas_opciones,
                lambda opcion: rx.checkbox(
                    opcion["label"],
                    checked=state.seleccionadas.contains(opcion["cod_cobranza"]),
                    on_change=state.toggle_cobranza(opcion["cod_cobranza"]),
                    size="2",
                ),
            ),
            wrap="wrap",
            spacing="4",
            width="100%",
        ),
        rx.text(
            "El cierre de este ciclo no tiene cobranzas en el snapshot.",
            size="2",
            color=rx.color("gray", 11),
        ),
    )


def resumen_tabla(state=ResumenState) -> rx.Component:
    """Tabla genérica: header desde ``columnas`` y filas ya formateadas.

    Cada cabecera es clicable y ordena por la columna clickeada (la clave es el
    propio nombre de la columna, que es la clave del dict de cada fila).
    """
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.foreach(
                    state.columnas,
                    lambda columna: cabecera_ordenable(
                        columna,
                        columna,
                        state.sort_col,
                        state.sort_dir,
                        state.set_sort,
                    ),
                ),
            ),
        ),
        rx.table.body(
            rx.foreach(
                state.resumen_celdas,
                lambda celdas: rx.table.row(
                    rx.foreach(
                        celdas,
                        lambda celda: rx.table.cell(celda),
                    ),
                ),
            ),
        ),
        width="100%",
    )


def resumen_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Resumen por línea", size="7", as_="h1"),
            rx.text(
                "Consumos y totales agrupados por línea, según el cierre del ciclo.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        rx.cond(
            ResumenState.error != "",
            rx.text(
                ResumenState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.card(
            rx.vstack(
                rx.vstack(
                    rx.text("Ciclo", size="2", weight="medium"),
                    resumen_selector_ciclo(),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Cobranzas", size="2", weight="medium"),
                    resumen_checkboxes(),
                    spacing="2",
                    width="100%",
                    align="start",
                ),
                spacing="4",
                width="100%",
            ),
            width="100%",
        ),
        rx.cond(
            ResumenState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                ResumenState.seleccionadas.length() > 0,
                rx.cond(
                    ResumenState.resumen_celdas.length() > 0,
                    resumen_tabla(),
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
        ),
    )
