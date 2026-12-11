"""Componentes reutilizables de filtrado.

Centralizan los patrones repetidos entre las pantallas de catálogos y equipos:
select de enum (con opción vacía "—"), select de opciones ``{value, label}``,
buscador de selección única y combo multi-selección, estos dos últimos con
buscador interno. Cada pantalla pasa sus Vars de estado y sus handlers, así el
componente no queda acoplado a un State concreto.
"""

import reflex as rx

from ..state import TIPO_VACIO


def enum_select(opciones: list[str], value, on_change) -> rx.Component:
    """Select de enum: opción vacía "—" + los valores del catálogo."""
    return rx.select.root(
        rx.select.trigger(placeholder="—", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("—", value=TIPO_VACIO),
                *[rx.select.item(opcion, value=opcion) for opcion in opciones],
            ),
            position="popper",
        ),
        value=value,
        on_change=on_change,
    )


def opciones_select(opciones, value, on_change) -> rx.Component:
    """Select de opciones ``{value, label}`` con opción vacía "—"."""
    return rx.select.root(
        rx.select.trigger(placeholder="—", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("—", value=TIPO_VACIO),
                rx.foreach(
                    opciones,
                    lambda opcion: rx.select.item(
                        opcion["label"], value=opcion["value"]
                    ),
                ),
            ),
            position="popper",
        ),
        value=value,
        on_change=on_change,
    )


def buscador_select(
    opciones,
    value,
    etiqueta,
    busqueda,
    abierto,
    on_busqueda,
    on_elegir,
    on_abierto,
    icon: str = "list",
    placeholder: str = "Buscar…",
    texto_vacio: str = "Seleccionar…",
    unidad: str = "opciones",
) -> rx.Component:
    """Buscador de selección ÚNICA: popover con input que filtra las opciones.

    Mismo patrón que ``multiselect_combo`` (el State expone la lista ya filtrada
    en ``opciones`` y la búsqueda en ``busqueda``), pero sin checkboxes: cada
    fila es un botón que elige su ``value`` (``on_elegir(value)``) y cierra el
    popover. El popover va controlado (``abierto`` + ``on_abierto``) para que el
    handler pueda cerrarlo al elegir; al cerrarse, el State limpia la búsqueda.

    ``etiqueta`` es el texto del trigger: el label de la opción elegida, o
    vacío para mostrar ``texto_vacio``. ``value`` solo resalta la fila vigente.
    """
    return rx.popover.root(
        rx.popover.trigger(
            rx.button(
                rx.icon(icon, size=14),
                rx.cond(
                    etiqueta != "",
                    rx.text(
                        etiqueta,
                        white_space="nowrap",
                        overflow="hidden",
                        text_overflow="ellipsis",
                    ),
                    rx.text(texto_vacio, color=rx.color("gray", 11)),
                ),
                rx.icon("chevrons-up-down", size=14),
                variant="soft",
                color_scheme="gray",
                size="2",
                width="100%",
                justify="start",
            )
        ),
        rx.popover.content(
            rx.vstack(
                rx.input(
                    rx.input.slot(rx.icon("search", size=14)),
                    placeholder=placeholder,
                    value=busqueda,
                    on_change=on_busqueda,
                    size="1",
                    width="100%",
                ),
                rx.text(
                    opciones.length(),
                    f" {unidad}",
                    size="1",
                    color=rx.color("gray", 11),
                ),
                rx.vstack(
                    rx.cond(
                        opciones.length() == 0,
                        rx.text(
                            "Sin resultados.",
                            size="1",
                            color=rx.color("gray", 11),
                        ),
                        rx.foreach(
                            opciones,
                            lambda opcion: rx.button(
                                rx.cond(
                                    value == opcion["value"],
                                    rx.icon("check", size=14),
                                    rx.fragment(),
                                ),
                                rx.text(
                                    opcion["label"],
                                    white_space="nowrap",
                                    overflow="hidden",
                                    text_overflow="ellipsis",
                                ),
                                title=opcion["label"],
                                on_click=on_elegir(opcion["value"]),
                                variant="ghost",
                                color_scheme="gray",
                                size="1",
                                width="100%",
                                justify="start",
                            ),
                        ),
                    ),
                    spacing="1",
                    align="start",
                    max_height="240px",
                    overflow_y="auto",
                    width="100%",
                ),
                spacing="2",
                align="start",
                width="380px",
            ),
        ),
        open=abierto,
        on_open_change=on_abierto,
        # Dentro de un diálogo (Radix Dialog modal), el Popover modal también
        # intenta atrapar el foco y choca: el contenido se ve pero no se puede
        # hacer clic, tipear ni scrollear. modal=False lo desactiva.
        modal=False,
    )


def multiselect_combo(
    resumen,
    opciones,
    busqueda,
    seleccion,
    on_busqueda,
    on_toggle,
    on_limpiar,
    icon: str = "wallet",
    placeholder: str = "Buscar…",
    unidad: str = "opciones",
) -> rx.Component:
    """Combo multi-selección: popover con buscador que restringe las opciones.

    ``on_toggle`` recibe ``(value, checked)`` (el evento de la checkbox agrega
    el booleano como último argumento); ``on_limpiar`` vacía selección y
    búsqueda. ``resumen`` es el texto del trigger (ej. "Cobranzas (3)").
    """
    return rx.popover.root(
        rx.popover.trigger(
            rx.button(
                rx.icon(icon, size=14),
                resumen,
                rx.icon("chevrons-up-down", size=14),
                variant="soft",
                color_scheme="gray",
                size="2",
            )
        ),
        rx.popover.content(
            rx.vstack(
                rx.input(
                    rx.input.slot(rx.icon("search", size=14)),
                    placeholder=placeholder,
                    value=busqueda,
                    on_change=on_busqueda,
                    size="1",
                    width="100%",
                ),
                rx.hstack(
                    rx.text(
                        opciones.length(),
                        f" {unidad}",
                        size="1",
                        color=rx.color("gray", 11),
                    ),
                    rx.spacer(),
                    rx.button(
                        "Limpiar",
                        size="1",
                        variant="ghost",
                        on_click=on_limpiar,
                    ),
                    width="100%",
                ),
                rx.vstack(
                    rx.foreach(
                        opciones,
                        lambda opcion: rx.checkbox(
                            opcion["label"],
                            checked=seleccion.contains(opcion["value"]),
                            on_change=on_toggle(opcion["value"]),
                            size="1",
                        ),
                    ),
                    spacing="1",
                    align="start",
                    max_height="240px",
                    overflow_y="auto",
                    width="100%",
                ),
                spacing="2",
                align="start",
                width="320px",
            ),
        ),
        # Mismo motivo que buscador_select: evita el choque de foco con el
        # diálogo modal cuando el combo va dentro de un formulario/diálogo.
        modal=False,
    )


def paginacion(pagina, total_paginas, on_anterior, on_siguiente) -> rx.Component:
    """Barra de paginación reutilizable: Anterior / «Página X de Y» / Siguiente."""
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=14),
            "Anterior",
            on_click=on_anterior,
            disabled=pagina <= 1,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        rx.text(
            "Página ",
            pagina,
            " de ",
            total_paginas,
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            rx.icon("chevron-right", size=14),
            on_click=on_siguiente,
            disabled=pagina >= total_paginas,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        spacing="4",
        align="center",
        justify="center",
        width="100%",
    )
