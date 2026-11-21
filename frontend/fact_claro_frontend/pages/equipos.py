"""Página de equipos: listado, alta y edición.

Listado con búsqueda, combo de condición, combo multi-selección de cobranza
(reutiliza los componentes de ``components/filtros.py``) y paginación. Alta y
edición editan los campos base del equipo; las cuotas se gestionan aparte.
"""

import reflex as rx

from ..components.filtros import (
    enum_select,
    multiselect_combo,
    opciones_select,
    paginacion,
)
from ..components.layout import shell
from ..components.tablas import cabecera_ordenable
from ..state import CONDICION_OPCIONES, EquiposState


def equipos_tabla() -> rx.Component:
    """Tabla de equipos con acción de editar por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "Descripción",
                    "descripcion",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                cabecera_ordenable(
                    "N° Serie",
                    "nro_serie",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                cabecera_ordenable(
                    "Línea",
                    "linea_nro",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                cabecera_ordenable(
                    "Cobranza",
                    "cobranza_codigo",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                cabecera_ordenable(
                    "Condición",
                    "condicion",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                cabecera_ordenable(
                    "1ª cuota",
                    "aniomes_primera_cuota",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                cabecera_ordenable(
                    "Cuotas",
                    "cant_cuotas",
                    EquiposState.sort_col,
                    EquiposState.sort_dir,
                    EquiposState.set_sort,
                ),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                EquiposState.equipos_pagina,
                lambda equipo: rx.table.row(
                    rx.table.row_header_cell(
                        rx.cond(equipo["descripcion"], equipo["descripcion"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(equipo["nro_serie"], equipo["nro_serie"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(equipo["linea_nro"], equipo["linea_nro"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(
                            equipo["cobranza_codigo"], equipo["cobranza_codigo"], "—"
                        )
                    ),
                    rx.table.cell(
                        rx.cond(equipo["condicion"], equipo["condicion"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(
                            equipo["aniomes_primera_cuota"],
                            equipo["aniomes_primera_cuota"],
                            "—",
                        )
                    ),
                    rx.table.cell(
                        rx.cond(equipo["cant_cuotas"], equipo["cant_cuotas"], "—")
                    ),
                    rx.table.cell(
                        rx.button(
                            rx.icon("pencil", size=14),
                            "Editar",
                            size="1",
                            variant="soft",
                            on_click=EquiposState.abrir_edicion(equipo),
                        ),
                    ),
                ),
            ),
        ),
        width="100%",
    )


def equipos_filtro() -> rx.Component:
    return rx.hstack(
        rx.input(
            placeholder="Buscar por descripción, serie, línea, cobranza…",
            value=EquiposState.busqueda,
            on_change=EquiposState.set_busqueda,
            size="2",
            width="300px",
        ),
        rx.box(
            enum_select(
                CONDICION_OPCIONES,
                EquiposState.filtro_condicion,
                EquiposState.set_filtro_condicion,
            ),
            width="180px",
        ),
        multiselect_combo(
            resumen=EquiposState.cobranza_filtro_resumen,
            opciones=EquiposState.cobranza_filtro_opciones,
            busqueda=EquiposState.cobranza_busqueda,
            seleccion=EquiposState.filtro_cobranzas,
            on_busqueda=EquiposState.set_cobranza_busqueda,
            on_toggle=EquiposState.toggle_cobranza_filtro,
            on_limpiar=EquiposState.limpiar_cobranzas_filtro,
            icon="wallet",
            placeholder="Buscar cobranza…",
            unidad="cobranzas",
        ),
        spacing="3",
        align="center",
    )


def _campos_montos(prefixo: str) -> rx.Component:
    """Tres inputs de montos (neto/impuestos/bruto) para alta y edición."""
    estado = EquiposState
    if prefixo == "nuevo":
        neto = estado.nuevo_valor_neto
        impuestos = estado.nuevo_valor_impuestos
        bruto = estado.nuevo_valor_bruto
        on_neto = estado.set_nuevo_valor_neto
        on_impuestos = estado.set_nuevo_valor_impuestos
        on_bruto = estado.set_nuevo_valor_bruto
    else:
        neto = estado.edit_valor_neto
        impuestos = estado.edit_valor_impuestos
        bruto = estado.edit_valor_bruto
        on_neto = estado.set_edit_valor_neto
        on_impuestos = estado.set_edit_valor_impuestos
        on_bruto = estado.set_edit_valor_bruto

    return rx.hstack(
        rx.vstack(
            rx.text("Valor neto", size="2", weight="medium"),
            rx.input(value=neto, on_change=on_neto, placeholder="0.00", size="2"),
            spacing="1",
            width="100%",
        ),
        rx.vstack(
            rx.text("Impuestos", size="2", weight="medium"),
            rx.input(value=impuestos, on_change=on_impuestos, placeholder="0.00", size="2"),
            spacing="1",
            width="100%",
        ),
        rx.vstack(
            rx.text("Valor bruto", size="2", weight="medium"),
            rx.input(value=bruto, on_change=on_bruto, placeholder="0.00", size="2"),
            spacing="1",
            width="100%",
        ),
        spacing="3",
        width="100%",
    )


def equipos_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de equipo (POST /equipos)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nuevo equipo"),
            rx.vstack(
                rx.vstack(
                    rx.text("Línea", size="2", weight="medium"),
                    opciones_select(
                        EquiposState.lineas_opciones_select,
                        EquiposState.nuevo_linea,
                        EquiposState.set_nuevo_linea,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=EquiposState.nuevo_descripcion,
                        on_change=EquiposState.set_nuevo_descripcion,
                        placeholder="Ej. iPhone 15",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("N° de serie", size="2", weight="medium"),
                    rx.input(
                        value=EquiposState.nuevo_nro_serie,
                        on_change=EquiposState.set_nuevo_nro_serie,
                        placeholder="Opcional",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Cobranza", size="2", weight="medium"),
                    opciones_select(
                        EquiposState.cobranza_opciones_select,
                        EquiposState.nuevo_cobranza,
                        EquiposState.set_nuevo_cobranza,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Condición", size="2", weight="medium"),
                    enum_select(
                        CONDICION_OPCIONES,
                        EquiposState.nuevo_condicion,
                        EquiposState.set_nuevo_condicion,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Primera cuota (AAAAMM)", size="2", weight="medium"),
                    rx.input(
                        value=EquiposState.nuevo_aniomes,
                        on_change=EquiposState.set_nuevo_aniomes,
                        placeholder="202601",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                _campos_montos("nuevo"),
                rx.cond(
                    EquiposState.nuevo_error != "",
                    rx.text(
                        EquiposState.nuevo_error,
                        size="2",
                        color=rx.color("red", 11),
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button("Cancelar", variant="soft", color_scheme="gray")
                    ),
                    rx.button(
                        rx.cond(
                            EquiposState.nuevo_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=EquiposState.guardar_nuevo,
                        disabled=EquiposState.nuevo_guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="34em",
            max_height="85vh",
            overflow_y="auto",
        ),
        open=EquiposState.nuevo_abierto,
        on_open_change=EquiposState.set_nuevo_abierto,
    )


def _campos_montos_cuota(modo: str) -> rx.Component:
    """Tres inputs de montos para alta/edición de cuota."""
    if modo == "nuevo":
        neto = EquiposState.cuota_nuevo_neto
        impuestos = EquiposState.cuota_nuevo_impuestos
        bruto = EquiposState.cuota_nuevo_bruto
        on_neto = EquiposState.set_cuota_nuevo_neto
        on_impuestos = EquiposState.set_cuota_nuevo_impuestos
        on_bruto = EquiposState.set_cuota_nuevo_bruto
    else:
        neto = EquiposState.cuota_edit_neto
        impuestos = EquiposState.cuota_edit_impuestos
        bruto = EquiposState.cuota_edit_bruto
        on_neto = EquiposState.set_cuota_edit_neto
        on_impuestos = EquiposState.set_cuota_edit_impuestos
        on_bruto = EquiposState.set_cuota_edit_bruto
    return rx.hstack(
        rx.vstack(
            rx.text("Neto", size="1", weight="medium"),
            rx.input(value=neto, on_change=on_neto, placeholder="0.00", size="1"),
            spacing="1",
            width="100%",
        ),
        rx.vstack(
            rx.text("Impuestos", size="1", weight="medium"),
            rx.input(value=impuestos, on_change=on_impuestos, placeholder="0.00", size="1"),
            spacing="1",
            width="100%",
        ),
        rx.vstack(
            rx.text("Bruto", size="1", weight="medium"),
            rx.input(value=bruto, on_change=on_bruto, placeholder="0.00", size="1"),
            spacing="1",
            width="100%",
        ),
        spacing="2",
        width="100%",
    )


def _cuota_en_edicion() -> rx.Component:
    """Form inline para editar los montos de la cuota activa."""
    return rx.box(
        rx.vstack(
            _campos_montos_cuota("editar"),
            rx.hstack(
                rx.button(
                    "Cancelar",
                    variant="soft",
                    color_scheme="gray",
                    size="1",
                    on_click=EquiposState.cancelar_cuota_edicion,
                ),
                rx.button(
                    "Guardar",
                    size="1",
                    on_click=EquiposState.guardar_cuota_edicion,
                    disabled=EquiposState.cuota_edit_guardando,
                ),
                spacing="2",
                justify="end",
                width="100%",
            ),
            spacing="2",
            width="100%",
        ),
        bg=rx.color("gray", 2),
        padding="8px",
        border_radius="6px",
        width="100%",
    )


def _cuotas_edicion() -> rx.Component:
    """Cuotas del equipo en edición: ver/editar/agregar/eliminar cuotas.

    Las pagadas (ciclo con cierre vigente) son de solo lectura.
    """
    return rx.vstack(
        rx.hstack(
            rx.text("Cuotas", size="2", weight="medium"),
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=14),
                "Agregar cuota",
                size="1",
                variant="soft",
                on_click=EquiposState.abrir_cuota_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            EquiposState.cuota_nuevo_abierto,
            rx.box(
                rx.vstack(
                    rx.text("Nueva cuota", size="2", weight="medium"),
                    opciones_select(
                        EquiposState.cuota_ciclos_opciones_select,
                        EquiposState.cuota_nuevo_ciclo_id,
                        EquiposState.set_cuota_nuevo_ciclo_id,
                    ),
                    _campos_montos_cuota("nuevo"),
                    rx.cond(
                        EquiposState.cuota_nuevo_error != "",
                        rx.text(
                            EquiposState.cuota_nuevo_error,
                            size="2",
                            color=rx.color("red", 11),
                        ),
                        rx.fragment(),
                    ),
                    rx.hstack(
                        rx.button(
                            "Cancelar",
                            variant="soft",
                            color_scheme="gray",
                            size="1",
                            on_click=EquiposState.cerrar_cuota_nuevo,
                        ),
                        rx.button(
                            "Guardar",
                            size="1",
                            on_click=EquiposState.guardar_cuota_nuevo,
                            disabled=EquiposState.cuota_nuevo_guardando,
                        ),
                        spacing="2",
                        justify="end",
                        width="100%",
                    ),
                    spacing="2",
                    width="100%",
                ),
                bg=rx.color("gray", 2),
                padding="8px",
                border_radius="6px",
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            EquiposState.edit_cuotas_filas.length() == 0,
            rx.text("Sin cuotas cargadas.", size="2", color=rx.color("gray", 11)),
            rx.vstack(
                rx.foreach(
                    EquiposState.edit_cuotas_filas,
                    lambda cuota: rx.cond(
                        EquiposState.cuota_edit_ciclo_id == cuota["ciclo_id"],
                        _cuota_en_edicion(),
                        rx.box(
                            rx.hstack(
                                rx.text(cuota["rotulo"], size="2", weight="medium"),
                                rx.text(cuota["ciclo"], size="2"),
                                rx.text(cuota["bruto"], size="2"),
                                rx.spacer(),
                                rx.cond(
                                    cuota["pagada"],
                                    rx.badge("Pagada", color_scheme="green", variant="soft"),
                                    rx.hstack(
                                        rx.badge("Pendiente", color_scheme="gray", variant="soft"),
                                        rx.button(
                                            rx.icon("pencil", size=12),
                                            size="1",
                                            variant="ghost",
                                            on_click=EquiposState.abrir_cuota_edicion(cuota),
                                        ),
                                        rx.button(
                                            rx.icon("trash", size=12),
                                            size="1",
                                            variant="ghost",
                                            color_scheme="red",
                                            on_click=EquiposState.eliminar_cuota(cuota),
                                        ),
                                        spacing="1",
                                        align="center",
                                    ),
                                ),
                                spacing="3",
                                width="100%",
                                align="center",
                            ),
                            bg=rx.cond(
                                cuota["pagada"],
                                rx.color("green", 3),
                                rx.color("gray", 1),
                            ),
                            padding="8px",
                            border_radius="6px",
                            width="100%",
                        ),
                    ),
                ),
                spacing="2",
                width="100%",
            ),
        ),
        spacing="2",
        width="100%",
        align="start",
    )


def equipos_dialogo_edicion() -> rx.Component:
    """Diálogo de edición de equipo (PUT /equipos/{id})."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Editar equipo"),
            rx.vstack(
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=EquiposState.edit_descripcion,
                        on_change=EquiposState.set_edit_descripcion,
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("N° de serie", size="2", weight="medium"),
                    rx.input(
                        value=EquiposState.edit_nro_serie,
                        on_change=EquiposState.set_edit_nro_serie,
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Cobranza", size="2", weight="medium"),
                    opciones_select(
                        EquiposState.cobranza_opciones_select,
                        EquiposState.edit_cobranza,
                        EquiposState.set_edit_cobranza,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Condición", size="2", weight="medium"),
                    enum_select(
                        CONDICION_OPCIONES,
                        EquiposState.edit_condicion,
                        EquiposState.set_edit_condicion,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Primera cuota (AAAAMM)", size="2", weight="medium"),
                    rx.input(
                        value=EquiposState.edit_aniomes,
                        on_change=EquiposState.set_edit_aniomes,
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                _campos_montos("editar"),
                _cuotas_edicion(),
                rx.cond(
                    EquiposState.error != "",
                    rx.text(
                        EquiposState.error,
                        size="2",
                        color=rx.color("red", 11),
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button("Cancelar", variant="soft", color_scheme="gray")
                    ),
                    rx.button(
                        rx.cond(
                            EquiposState.edit_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=EquiposState.guardar_edicion,
                        disabled=EquiposState.edit_guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="34em",
            max_height="85vh",
            overflow_y="auto",
        ),
        open=EquiposState.editando,
        on_open_change=EquiposState.set_editando,
    )


def equipos_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Equipos", size="7", as_="h1"),
            rx.text(
                "Dispositivos asociados a líneas, pagados en cuotas.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        equipos_dialogo_nuevo(),
        equipos_dialogo_edicion(),
        rx.cond(
            EquiposState.error != "",
            rx.text(
                EquiposState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.hstack(
            equipos_filtro(),
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=16),
                "Nuevo equipo",
                size="2",
                on_click=EquiposState.abrir_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            EquiposState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                EquiposState.equipos_filtrados.length() > 0,
                rx.vstack(
                    equipos_tabla(),
                    paginacion(
                        EquiposState.pagina,
                        EquiposState.total_paginas,
                        EquiposState.pagina_anterior,
                        EquiposState.pagina_siguiente,
                    ),
                    spacing="3",
                    width="100%",
                ),
                rx.card(
                    rx.text(
                        "No hay equipos para mostrar.",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
    )
