"""Página de asociación manual de consumos con equipos.

Dos tablas: consumos (paginados server-side, con estado sin/con equipo) y
equipos (resumen con nro de línea, primera cuota y valores). Asociar =
seleccionar consumos + un equipo; desasociar = seleccionar consumos asociados.
"""

import reflex as rx

from ..components.layout import shell
from ..state import AsociarState


def asociar_selector_estado() -> rx.Component:
    """Toggle Sin equipo / Con equipo para la tabla de consumos."""
    return rx.select.root(
        rx.select.trigger(placeholder="Estado", width="100%"),
        rx.select.content(
            rx.select.item("Sin equipo", value=AsociarState.ESTADO_SIN_EQUIPO),
            rx.select.item("Con equipo", value=AsociarState.ESTADO_CON_EQUIPO),
            position="popper",
        ),
        value=AsociarState.estado,
        on_change=AsociarState.set_estado,
    )


def _combo_ciclos(value, on_change, placeholder: str) -> rx.Component:
    """Combo de ciclos reutilizable (Todos + opciones de AsociarState)."""
    return rx.box(
        rx.select.root(
            rx.select.trigger(placeholder=placeholder, width="100%"),
            rx.select.content(
                rx.select.item("Todos", value=""),
                rx.foreach(
                    AsociarState.ciclo_opciones,
                    lambda opcion: rx.select.item(
                        opcion["label"], value=opcion["value"]
                    ),
                ),
                position="popper",
            ),
            value=value,
            on_change=on_change,
        ),
        width="180px",
    )


def asociar_filtros_consumos() -> rx.Component:
    return rx.hstack(
        rx.input(
            placeholder="Buscar por nro de línea…",
            value=AsociarState.filtro_nro_linea,
            on_change=AsociarState.set_filtro_nro_linea,
            size="2",
            width="220px",
        ),
        rx.input(
            placeholder="Buscar por concepto…",
            value=AsociarState.filtro_concepto,
            on_change=AsociarState.set_filtro_concepto,
            size="2",
            width="220px",
        ),
        _combo_ciclos(
            AsociarState.filtro_ciclo,
            AsociarState.set_filtro_ciclo,
            "Ciclo",
        ),
        asociar_selector_estado(),
        spacing="2",
        width="100%",
        align="end",
        wrap="wrap",
    )


def asociar_tabla_consumos() -> rx.Component:
    """Tabla de consumos con checkbox de selección por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.table.column_header_cell(""),
                rx.table.column_header_cell("Nro de línea"),
                rx.table.column_header_cell("Concepto"),
                rx.table.column_header_cell("Descripción"),
                rx.table.column_header_cell("Importe"),
                rx.table.column_header_cell("Equipo"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                AsociarState.consumos_filas,
                lambda fila: rx.table.row(
                    rx.table.cell(
                        rx.checkbox(
                            checked=AsociarState.seleccion_consumos.contains(
                                fila["id"]
                            ),
                            on_change=AsociarState.toggle_consumo(fila["id"]),
                            size="2",
                        ),
                    ),
                    rx.table.row_header_cell(
                        rx.button(
                            fila["nro_linea"],
                            variant="ghost",
                            size="2",
                            padding="0",
                            height="auto",
                            on_click=AsociarState.usar_consumo(fila["id"]),
                        ),
                    ),
                    rx.table.cell(fila["id_concepto"]),
                    rx.table.cell(fila["concepto"]),
                    rx.table.cell(fila["monto_bruto"]),
                    rx.table.cell(fila["equipo_descripcion"]),
                ),
            ),
        ),
        width="100%",
    )


def asociar_paginador() -> rx.Component:
    return rx.hstack(
        rx.button(
            "Anterior",
            size="2",
            variant="soft",
            on_click=AsociarState.consumos_pagina_anterior,
            disabled=AsociarState.consumos_pagina <= 1,
        ),
        rx.text(
            f"Página {AsociarState.consumos_pagina} de "
            f"{AsociarState.consumos_total_paginas} · "
            f"{AsociarState.consumos_total} consumos",
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            size="2",
            variant="soft",
            on_click=AsociarState.consumos_pagina_siguiente,
            disabled=AsociarState.consumos_pagina
            >= AsociarState.consumos_total_paginas,
        ),
        spacing="3",
        align="center",
    )


def asociar_tabla_equipos() -> rx.Component:
    """Tabla de equipos con acción para elegir el equipo destino."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.table.column_header_cell(""),
                rx.table.column_header_cell("Nro de línea"),
                rx.table.column_header_cell("Descripción"),
                rx.table.column_header_cell("Primera cuota"),
                rx.table.column_header_cell("Valor bruto"),
                rx.table.column_header_cell("Valor cuota"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                AsociarState.equipos_filas,
                lambda equipo: rx.table.row(
                    rx.table.cell(
                        rx.button(
                            rx.cond(
                                AsociarState.equipo_seleccionado_id == equipo["id"],
                                "Elegido",
                                "Elegir",
                            ),
                            size="1",
                            variant=rx.cond(
                                AsociarState.equipo_seleccionado_id == equipo["id"],
                                "solid",
                                "soft",
                            ),
                            on_click=AsociarState.seleccionar_equipo(equipo["id"]),
                        ),
                    ),
                    rx.table.row_header_cell(
                        rx.button(
                            equipo["nro_linea"],
                            variant="ghost",
                            size="2",
                            padding="0",
                            height="auto",
                            on_click=AsociarState.usar_equipo(equipo["id"]),
                        ),
                    ),
                    rx.table.cell(equipo["descripcion"]),
                    rx.table.cell(equipo["aniomes_primera_cuota"]),
                    rx.table.cell(equipo["valor_bruto"]),
                    rx.table.cell(equipo["valor_cuota_bruto"]),
                ),
            ),
        ),
        width="100%",
    )


def asociar_acciones() -> rx.Component:
    """Barra de acciones: asocia (sin equipo) o desasocia (con equipo)."""
    return rx.hstack(
        rx.cond(
            AsociarState.estado == AsociarState.ESTADO_SIN_EQUIPO,
            rx.button(
                "Asociar al equipo elegido",
                size="2",
                color_scheme="green",
                on_click=AsociarState.asociar,
                disabled=AsociarState.guardando,
            ),
            rx.button(
                "Desasociar selección",
                size="2",
                color_scheme="red",
                variant="soft",
                on_click=AsociarState.desasociar,
                disabled=AsociarState.guardando,
            ),
        ),
        rx.cond(
            AsociarState.guardando,
            rx.spinner(size="2"),
            rx.fragment(),
        ),
        spacing="2",
        align="center",
    )


def asociar_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Asociar consumos con equipos", size="7", as_="h1"),
            rx.text(
                "Relacioná consumos específicos con equipos de forma manual.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        rx.cond(
            AsociarState.error != "",
            rx.text(
                AsociarState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            AsociarState.mensaje != "",
            rx.text(
                AsociarState.mensaje,
                size="2",
                color=rx.color("green", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.card(
            rx.vstack(
                rx.text("Consumos", size="2", weight="medium"),
                asociar_filtros_consumos(),
                rx.cond(
                    AsociarState.consumos_cargando,
                    rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
                    rx.cond(
                        AsociarState.consumos_filas.length() > 0,
                        rx.vstack(
                            asociar_tabla_consumos(),
                            asociar_paginador(),
                            asociar_acciones(),
                            spacing="3",
                            width="100%",
                        ),
                        rx.text(
                            "No hay consumos para el filtro elegido.",
                            size="2",
                            color=rx.color("gray", 11),
                        ),
                    ),
                ),
                spacing="3",
                width="100%",
            ),
            width="100%",
        ),
        rx.card(
            rx.vstack(
                rx.text("Equipos", size="2", weight="medium"),
                rx.hstack(
                    rx.input(
                        placeholder="Filtrar por nro de línea…",
                        value=AsociarState.filtro_equipo_nro_linea,
                        on_change=AsociarState.set_filtro_equipo_nro_linea,
                        size="2",
                        width="260px",
                    ),
                    _combo_ciclos(
                        AsociarState.filtro_equipo_primera_cuota,
                        AsociarState.set_filtro_equipo_primera_cuota,
                        "Primera cuota",
                    ),
                    spacing="2",
                    width="100%",
                    align="end",
                    wrap="wrap",
                ),
                rx.cond(
                    AsociarState.equipos_cargando,
                    rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
                    rx.cond(
                        AsociarState.equipos_filas.length() > 0,
                        rx.box(asociar_tabla_equipos(), width="100%", overflow_x="auto"),
                        rx.text(
                            "No hay equipos para el filtro elegido.",
                            size="2",
                            color=rx.color("gray", 11),
                        ),
                    ),
                ),
                spacing="3",
                width="100%",
            ),
            width="100%",
        ),
    )
