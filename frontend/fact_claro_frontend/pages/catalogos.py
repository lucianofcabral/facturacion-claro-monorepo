"""Páginas de catálogos.

Conceptos (3b-1..3b-3), planes (3b-4), cobranzas (3b-5) y líneas (3b-6) ya
tienen pantallas reales consumiendo la API.
"""

import reflex as rx

from ..components.filtros import enum_select, multiselect_combo, opciones_select
from ..components.layout import shell
from ..components.tablas import cabecera_ordenable
from ..state import (
    CONDICION_OPCIONES,
    CONSUMOS_SUBVISTA_POR_CONCEPTO,
    CONSUMOS_SUBVISTA_POR_LINEA,
    DETALLE_SUBVISTA_CUOTAS,
    DETALLE_SUBVISTA_EQUIPOS,
    DETALLE_VISTA_EQUIPOS,
    DETALLE_VISTA_LINEAS,
    LINEA_DETALLE_CONSUMOS,
    LINEA_DETALLE_EQUIPOS,
    TIPO_CONCEPTO_OPCIONES,
    TIPO_PLAN_OPCIONES,
    CobranzasState,
    ConceptosState,
    LineasState,
    PlanesState,
)


def campo_switch(label: str, checked, on_change) -> rx.Component:
    """Fila label + switch para un booleano del formulario."""
    return rx.hstack(
        rx.text(label, size="2", weight="medium"),
        rx.spacer(),
        rx.switch(checked=checked, on_change=on_change),
        width="100%",
        align="center",
    )


# --- Conceptos -------------------------------------------------------------


def conceptos_tabla() -> rx.Component:
    """Tabla de conceptos con acción de editar por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "id_concepto",
                    "id_concepto",
                    ConceptosState.sort_col,
                    ConceptosState.sort_dir,
                    ConceptosState.set_sort,
                ),
                cabecera_ordenable(
                    "Concepto",
                    "concepto",
                    ConceptosState.sort_col,
                    ConceptosState.sort_dir,
                    ConceptosState.set_sort,
                ),
                cabecera_ordenable(
                    "Tipo",
                    "tipo_concepto",
                    ConceptosState.sort_col,
                    ConceptosState.sort_dir,
                    ConceptosState.set_sort,
                ),
                cabecera_ordenable(
                    "Extra factura",
                    "extra_factura",
                    ConceptosState.sort_col,
                    ConceptosState.sort_dir,
                    ConceptosState.set_sort,
                ),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                ConceptosState.conceptos_pagina,
                lambda concepto: rx.table.row(
                    rx.table.row_header_cell(concepto["id_concepto"]),
                    rx.table.cell(
                        rx.cond(concepto["concepto"], concepto["concepto"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(
                            concepto["tipo_concepto"], concepto["tipo_concepto"], "—"
                        )
                    ),
                    rx.table.cell(
                        rx.cond(
                            concepto["extra_factura"],
                            rx.badge("Sí", color_scheme="green", variant="soft"),
                            rx.badge("No", color_scheme="gray", variant="soft"),
                        )
                    ),
                    rx.table.cell(
                        rx.button(
                            rx.icon("pencil", size=14),
                            "Editar",
                            size="1",
                            variant="soft",
                            on_click=ConceptosState.abrir_edicion(concepto),
                        ),
                    ),
                ),
            ),
        ),
        width="100%",
    )


def conceptos_filtro() -> rx.Component:
    return rx.hstack(
        rx.input(
            placeholder="Buscar por id, concepto o tipo…",
            value=ConceptosState.busqueda,
            on_change=ConceptosState.set_busqueda,
            size="2",
            width="260px",
        ),
        rx.checkbox(
            "Sólo Extra Factura",
            checked=ConceptosState.solo_extra_factura,
            on_change=ConceptosState.set_solo_extra_factura,
            size="2",
        ),
        rx.checkbox(
            "Sin Configurar",
            checked=ConceptosState.sin_configurar,
            on_change=ConceptosState.set_sin_configurar,
            size="2",
        ),
        spacing="3",
        align="center",
    )


def conceptos_paginacion() -> rx.Component:
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=14),
            "Anterior",
            on_click=ConceptosState.pagina_anterior,
            disabled=ConceptosState.pagina <= 1,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        rx.text(
            "Página ",
            ConceptosState.pagina,
            " de ",
            ConceptosState.total_paginas,
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            rx.icon("chevron-right", size=14),
            on_click=ConceptosState.pagina_siguiente,
            disabled=ConceptosState.pagina >= ConceptosState.total_paginas,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        spacing="4",
        align="center",
        justify="center",
        width="100%",
    )


def conceptos_dialogo_edicion() -> rx.Component:
    """Diálogo único de edición, abierto desde la fila (``abrir_edicion``)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Editar concepto"),
            rx.vstack(
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=ConceptosState.edit_descripcion,
                        on_change=ConceptosState.set_edit_descripcion,
                        placeholder="Descripción del concepto",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Tipo de concepto", size="2", weight="medium"),
                    enum_select(
                        TIPO_CONCEPTO_OPCIONES,
                        ConceptosState.edit_tipo,
                        ConceptosState.set_edit_tipo,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                campo_switch(
                    "Extra factura",
                    ConceptosState.edit_extra,
                    ConceptosState.set_edit_extra,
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
                rx.hstack(
                    rx.dialog.close(
                        rx.button("Cancelar", variant="soft", color_scheme="gray")
                    ),
                    rx.button(
                        rx.cond(
                            ConceptosState.guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=ConceptosState.guardar_edicion,
                        disabled=ConceptosState.guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="32em",
        ),
        open=ConceptosState.editando,
        on_open_change=ConceptosState.set_editando,
    )


def conceptos_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de concepto (POST /conceptos)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nuevo concepto"),
            rx.vstack(
                rx.vstack(
                    rx.text("id_concepto", size="2", weight="medium"),
                    rx.input(
                        value=ConceptosState.nuevo_id_concepto,
                        on_change=ConceptosState.set_nuevo_id_concepto,
                        placeholder="Ej. ABO_MENS (3 a 10 caracteres)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=ConceptosState.nuevo_descripcion,
                        on_change=ConceptosState.set_nuevo_descripcion,
                        placeholder="Descripción del concepto (opcional)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Tipo de concepto", size="2", weight="medium"),
                    enum_select(
                        TIPO_CONCEPTO_OPCIONES,
                        ConceptosState.nuevo_tipo,
                        ConceptosState.set_nuevo_tipo,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                campo_switch(
                    "Extra factura",
                    ConceptosState.nuevo_extra,
                    ConceptosState.set_nuevo_extra,
                ),
                rx.cond(
                    ConceptosState.nuevo_error != "",
                    rx.text(
                        ConceptosState.nuevo_error,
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
                            ConceptosState.nuevo_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=ConceptosState.guardar_nuevo,
                        disabled=ConceptosState.nuevo_guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="32em",
        ),
        open=ConceptosState.nuevo_abierto,
        on_open_change=ConceptosState.set_nuevo_abierto,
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
        conceptos_dialogo_nuevo(),
        conceptos_dialogo_edicion(),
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
        rx.hstack(
            conceptos_filtro(),
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=16),
                "Nuevo concepto",
                size="2",
                on_click=ConceptosState.abrir_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            ConceptosState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                ConceptosState.conceptos_filtrados.length() > 0,
                rx.vstack(
                    conceptos_tabla(),
                    conceptos_paginacion(),
                    spacing="3",
                    width="100%",
                ),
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


# --- Planes ----------------------------------------------------------------


def planes_tabla() -> rx.Component:
    """Tabla de planes con acciones de editar e inactivar/activar por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "id_plan",
                    "id_plan",
                    PlanesState.sort_col,
                    PlanesState.sort_dir,
                    PlanesState.set_sort,
                ),
                cabecera_ordenable(
                    "Descripción",
                    "descripcion",
                    PlanesState.sort_col,
                    PlanesState.sort_dir,
                    PlanesState.set_sort,
                ),
                cabecera_ordenable(
                    "Tipo",
                    "tipo_plan",
                    PlanesState.sort_col,
                    PlanesState.sort_dir,
                    PlanesState.set_sort,
                ),
                cabecera_ordenable(
                    "Estado",
                    "active",
                    PlanesState.sort_col,
                    PlanesState.sort_dir,
                    PlanesState.set_sort,
                ),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                PlanesState.planes_pagina,
                lambda plan: rx.table.row(
                    rx.table.row_header_cell(plan["id_plan"]),
                    rx.table.cell(
                        rx.cond(plan["descripcion"], plan["descripcion"], "—")
                    ),
                    rx.table.cell(rx.cond(plan["tipo_plan"], plan["tipo_plan"], "—")),
                    rx.table.cell(
                        rx.cond(
                            plan["active"],
                            rx.badge("Activo", color_scheme="green", variant="soft"),
                            rx.badge("Inactivo", color_scheme="gray", variant="soft"),
                        )
                    ),
                    rx.table.cell(
                        rx.hstack(
                            rx.button(
                                rx.icon("pencil", size=14),
                                "Editar",
                                size="1",
                                variant="soft",
                                on_click=PlanesState.abrir_edicion(plan),
                            ),
                            rx.button(
                                rx.icon("power", size=14),
                                rx.cond(plan["active"], "Inactivar", "Activar"),
                                size="1",
                                variant="soft",
                                color_scheme=rx.cond(
                                    plan["active"], "red", "green"
                                ),
                                on_click=PlanesState.toggle_activo(plan),
                            ),
                            spacing="2",
                        )
                    ),
                ),
            ),
        ),
        width="100%",
    )


def planes_filtro() -> rx.Component:
    return rx.hstack(
        rx.input(
            placeholder="Buscar por id, descripción o tipo…",
            value=PlanesState.busqueda,
            on_change=PlanesState.set_busqueda,
            size="2",
            width="260px",
        ),
        rx.box(
            enum_select(
                TIPO_PLAN_OPCIONES,
                PlanesState.filtro_tipo,
                PlanesState.set_filtro_tipo,
            ),
            width="200px",
        ),
        rx.checkbox(
            "Sin Configurar",
            checked=PlanesState.sin_configurar,
            on_change=PlanesState.set_sin_configurar,
            size="2",
        ),
        rx.checkbox(
            "Sólo inactivos",
            checked=PlanesState.solo_inactivos,
            on_change=PlanesState.set_solo_inactivos,
            size="2",
        ),
        spacing="3",
        align="center",
    )


def planes_paginacion() -> rx.Component:
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=14),
            "Anterior",
            on_click=PlanesState.pagina_anterior,
            disabled=PlanesState.pagina <= 1,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        rx.text(
            "Página ",
            PlanesState.pagina,
            " de ",
            PlanesState.total_paginas,
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            rx.icon("chevron-right", size=14),
            on_click=PlanesState.pagina_siguiente,
            disabled=PlanesState.pagina >= PlanesState.total_paginas,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        spacing="4",
        align="center",
        justify="center",
        width="100%",
    )


def planes_dialogo_edicion() -> rx.Component:
    """Diálogo único de edición de plan (abierto desde la fila)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Editar plan"),
            rx.vstack(
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=PlanesState.edit_descripcion,
                        on_change=PlanesState.set_edit_descripcion,
                        placeholder="Descripción del plan",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Tipo de plan", size="2", weight="medium"),
                    enum_select(
                        TIPO_PLAN_OPCIONES,
                        PlanesState.edit_tipo,
                        PlanesState.set_edit_tipo,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                campo_switch(
                    "Activo",
                    PlanesState.edit_activo,
                    PlanesState.set_edit_activo,
                ),
                rx.cond(
                    PlanesState.error != "",
                    rx.text(
                        PlanesState.error,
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
                            PlanesState.guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=PlanesState.guardar_edicion,
                        disabled=PlanesState.guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="32em",
        ),
        open=PlanesState.editando,
        on_open_change=PlanesState.set_editando,
    )


def planes_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de plan (POST /planes)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nuevo plan"),
            rx.vstack(
                rx.vstack(
                    rx.text("id_plan", size="2", weight="medium"),
                    rx.input(
                        value=PlanesState.nuevo_id_plan,
                        on_change=PlanesState.set_nuevo_id_plan,
                        placeholder="Ej. PLAN_MOVIL (3 a 10 caracteres)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=PlanesState.nuevo_descripcion,
                        on_change=PlanesState.set_nuevo_descripcion,
                        placeholder="Descripción del plan (opcional)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Tipo de plan", size="2", weight="medium"),
                    enum_select(
                        TIPO_PLAN_OPCIONES,
                        PlanesState.nuevo_tipo,
                        PlanesState.set_nuevo_tipo,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.cond(
                    PlanesState.nuevo_error != "",
                    rx.text(
                        PlanesState.nuevo_error,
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
                            PlanesState.nuevo_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=PlanesState.guardar_nuevo,
                        disabled=PlanesState.nuevo_guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="32em",
        ),
        open=PlanesState.nuevo_abierto,
        on_open_change=PlanesState.set_nuevo_abierto,
    )


def planes_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Planes", size="7", as_="h1"),
            rx.text(
                "Catálogo de planes de telefonía.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        planes_dialogo_nuevo(),
        planes_dialogo_edicion(),
        rx.cond(
            PlanesState.error != "",
            rx.text(
                PlanesState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.hstack(
            planes_filtro(),
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=16),
                "Nuevo plan",
                size="2",
                on_click=PlanesState.abrir_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            PlanesState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                PlanesState.planes_filtrados.length() > 0,
                rx.vstack(
                    planes_tabla(),
                    planes_paginacion(),
                    spacing="3",
                    width="100%",
                ),
                rx.card(
                    rx.text(
                        "No hay planes para mostrar.",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
    )


def cobranzas_tabla() -> rx.Component:
    """Tabla de cobranzas: solo Editar (la API no expone DELETE)."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "cod_cobranza",
                    "cod_cobranza",
                    CobranzasState.sort_col,
                    CobranzasState.sort_dir,
                    CobranzasState.set_sort,
                ),
                cabecera_ordenable(
                    "Descripción",
                    "cobranza",
                    CobranzasState.sort_col,
                    CobranzasState.sort_dir,
                    CobranzasState.set_sort,
                ),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                CobranzasState.cobranzas_pagina,
                lambda cobranza: rx.table.row(
                    rx.table.row_header_cell(cobranza["cod_cobranza"]),
                    rx.table.cell(
                        rx.cond(cobranza["cobranza"], cobranza["cobranza"], "—")
                    ),
                    rx.table.cell(
                        rx.hstack(
                            rx.button(
                                rx.icon("pencil", size=14),
                                "Editar",
                                size="1",
                                variant="soft",
                                on_click=CobranzasState.abrir_edicion(cobranza),
                            ),
                            spacing="2",
                        )
                    ),
                ),
            ),
        ),
        width="100%",
    )


def cobranzas_buscador() -> rx.Component:
    """Buscador de texto (rx.input ya debouncea cuando es controlado)."""
    return rx.input(
        rx.input.slot(rx.icon("search", size=16)),
        value=CobranzasState.busqueda,
        on_change=CobranzasState.set_busqueda,
        placeholder="Buscar por código o descripción…",
        size="2",
        width="20em",
    )


def cobranzas_paginacion() -> rx.Component:
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=14),
            "Anterior",
            on_click=CobranzasState.pagina_anterior,
            disabled=CobranzasState.pagina <= 1,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        rx.text(
            "Página ",
            CobranzasState.pagina,
            " de ",
            CobranzasState.total_paginas,
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            rx.icon("chevron-right", size=14),
            on_click=CobranzasState.pagina_siguiente,
            disabled=CobranzasState.pagina >= CobranzasState.total_paginas,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        spacing="4",
        align="center",
        justify="center",
        width="100%",
    )


def cobranzas_detalle_combo_vista() -> rx.Component:
    """Combo principal del detalle: Líneas / Equipos."""
    return rx.select.root(
        rx.select.trigger(placeholder="Vista", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("Líneas", value=DETALLE_VISTA_LINEAS),
                rx.select.item("Equipos", value=DETALLE_VISTA_EQUIPOS),
            ),
            position="popper",
        ),
        value=CobranzasState.detalle_vista,
        on_change=CobranzasState.set_detalle_vista,
    )


def combo_ciclos(opciones, value, on_change, *, placeholder: str = "Ciclo") -> rx.Component:
    """Combo de ciclos reutilizable.

    Recibe las opciones ya ordenadas (el helper ``_opciones_ciclos`` de state
    hace la ordenación descendente, intrínseca a las opciones) y renderiza el
    select. Lo usan el combo de periodos (Cobranza) y el de Consumos (Línea).
    """
    return rx.select.root(
        rx.select.trigger(placeholder=placeholder, width="100%"),
        rx.select.content(
            rx.select.group(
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


def cobranzas_detalle_combo_periodo() -> rx.Component:
    """Combo de periodos de Líneas (value = id del ciclo, label = anio_mes)."""
    return combo_ciclos(
        CobranzasState.detalle_periodo_opciones,
        CobranzasState.detalle_periodo_id.to_string(),
        CobranzasState.seleccionar_periodo,
        placeholder="Periodo",
    )


def cobranzas_detalle_combo_subvista() -> rx.Component:
    """Sub-combo de Equipos: Equipos / Cuotas."""
    return rx.select.root(
        rx.select.trigger(placeholder="Detalle", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("Equipos", value=DETALLE_SUBVISTA_EQUIPOS),
                rx.select.item("Cuotas", value=DETALLE_SUBVISTA_CUOTAS),
            ),
            position="popper",
        ),
        value=CobranzasState.detalle_subvista,
        on_change=CobranzasState.set_detalle_subvista,
    )


def cobranzas_detalle_tabla_lineas() -> rx.Component:
    """Tabla de líneas de la cobranza en el periodo elegido."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "nro_linea",
                    "nro_linea",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Condición",
                    "condicion",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Propietario",
                    "propietario",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Usuario",
                    "usuario",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Ciclo",
                    "ciclo",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Neto",
                    "neto",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Impuestos",
                    "impuestos",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Bruto",
                    "bruto",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
            ),
        ),
        rx.table.body(
            rx.foreach(
                CobranzasState.detalle_filas_pagina,
                lambda linea: rx.table.row(
                    rx.table.row_header_cell(linea["nro_linea"]),
                    rx.table.cell(linea["condicion"]),
                    rx.table.cell(linea["propietario"]),
                    rx.table.cell(linea["usuario"]),
                    rx.table.cell(linea["ciclo"]),
                    rx.table.cell(linea["neto"]),
                    rx.table.cell(linea["impuestos"]),
                    rx.table.cell(linea["bruto"]),
                ),
            ),
        ),
        width="100%",
    )


def tabla_equipos(filas, sort_col, sort_dir, on_sort) -> rx.Component:
    """Tabla de equipos (sin nro_serie), reutilizable por cualquier formulario.

    ``filas`` es una lista de dicts ya formateada con las claves
    ``nro_linea, descripcion, condicion, cant_cuotas, primera_cuota,
    valor_bruto``: la usan el detalle de cobranza y el de línea. El orden es
    responsabilidad del State que la invoca: recibe ``sort_col``/``sort_dir`` y
    el handler ``on_sort`` para que las cabeceras sean clicables.
    """
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "nro_linea", "nro_linea", sort_col, sort_dir, on_sort
                ),
                cabecera_ordenable(
                    "Descripción", "descripcion", sort_col, sort_dir, on_sort
                ),
                cabecera_ordenable(
                    "Condición", "condicion", sort_col, sort_dir, on_sort
                ),
                cabecera_ordenable(
                    "Cant. cuotas", "cant_cuotas", sort_col, sort_dir, on_sort
                ),
                cabecera_ordenable(
                    "Primera cuota", "primera_cuota", sort_col, sort_dir, on_sort
                ),
                cabecera_ordenable(
                    "Valor bruto", "valor_bruto", sort_col, sort_dir, on_sort
                ),
            ),
        ),
        rx.table.body(
            rx.foreach(
                filas,
                lambda equipo: rx.table.row(
                    rx.table.row_header_cell(equipo["nro_linea"]),
                    rx.table.cell(equipo["descripcion"]),
                    rx.table.cell(equipo["condicion"]),
                    rx.table.cell(equipo["cant_cuotas"]),
                    rx.table.cell(equipo["primera_cuota"]),
                    rx.table.cell(equipo["valor_bruto"]),
                ),
            ),
        ),
        width="100%",
    )


def cobranzas_detalle_tabla_cuotas() -> rx.Component:
    """Tabla de cuotas de los equipos de la cobranza."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "Cuota",
                    "nro_cuota",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Ciclo",
                    "ciclo",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Descripción",
                    "descripcion",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "nro_linea",
                    "nro_linea",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Condición",
                    "condicion",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
                cabecera_ordenable(
                    "Bruto",
                    "bruto",
                    CobranzasState.detalle_sort_col,
                    CobranzasState.detalle_sort_dir,
                    CobranzasState.set_detalle_sort,
                ),
            ),
        ),
        rx.table.body(
            rx.foreach(
                CobranzasState.detalle_filas_pagina,
                lambda cuota: rx.table.row(
                    rx.table.row_header_cell(cuota["cuota"]),
                    rx.table.cell(cuota["ciclo"]),
                    rx.table.cell(cuota["descripcion"]),
                    rx.table.cell(cuota["nro_linea"]),
                    rx.table.cell(cuota["condicion"]),
                    rx.table.cell(cuota["bruto"]),
                ),
            ),
        ),
        width="100%",
    )


def paginacion_detalle(
    pagina, total_paginas, on_anterior, on_siguiente
) -> rx.Component:
    """Barra "Anterior · Página X de Y · Siguiente" reutilizable.

    Recibe la página y el total actuales (``int``/``Var``) y los dos event
    handlers, en lugar de leer de un ``State`` concreto.
    """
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


def cobranzas_dialogo_detalle() -> rx.Component:
    """Sección "Detalle": combos y tabla de líneas/equipos/cuotas."""
    return rx.vstack(
        rx.text("Detalle", size="3", weight="bold"),
        rx.flex(
            rx.vstack(
                rx.text("Vista", size="2", weight="medium"),
                cobranzas_detalle_combo_vista(),
                spacing="1",
                width="100%",
                align="start",
            ),
            rx.cond(
                CobranzasState.detalle_vista == DETALLE_VISTA_LINEAS,
                rx.vstack(
                    rx.text("Periodo", size="2", weight="medium"),
                    cobranzas_detalle_combo_periodo(),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Equipos / Cuotas", size="2", weight="medium"),
                    cobranzas_detalle_combo_subvista(),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
            ),
            spacing="3",
            width="100%",
            align="start",
        ),
        rx.cond(
            CobranzasState.detalle_cargando,
            rx.spinner(size="2"),
            rx.fragment(),
        ),
        rx.cond(
            CobranzasState.detalle_error != "",
            rx.text(
                CobranzasState.detalle_error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.box(
            rx.cond(
                CobranzasState.detalle_vista == DETALLE_VISTA_LINEAS,
                cobranzas_detalle_tabla_lineas(),
                rx.cond(
                    CobranzasState.detalle_subvista == DETALLE_SUBVISTA_EQUIPOS,
                    tabla_equipos(
                        CobranzasState.detalle_filas_pagina,
                        CobranzasState.detalle_sort_col,
                        CobranzasState.detalle_sort_dir,
                        CobranzasState.set_detalle_sort,
                    ),
                    cobranzas_detalle_tabla_cuotas(),
                ),
            ),
            width="100%",
            overflow_x="auto",
        ),
        paginacion_detalle(
            CobranzasState.detalle_pagina,
            CobranzasState.detalle_total_paginas,
            CobranzasState.detalle_pagina_anterior,
            CobranzasState.detalle_pagina_siguiente,
        ),
        spacing="3",
        width="100%",
        align="start",
    )


def cobranzas_dialogo_edicion() -> rx.Component:
    """Diálogo de edición: descripción + detalle de líneas/equipos/cuotas."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Editar cobranza"),
            rx.vstack(
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=CobranzasState.edit_descripcion,
                        on_change=CobranzasState.set_edit_descripcion,
                        placeholder="Descripción de la cobranza",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                cobranzas_dialogo_detalle(),
                rx.cond(
                    CobranzasState.error != "",
                    rx.text(
                        CobranzasState.error,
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
                            CobranzasState.guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=CobranzasState.guardar_edicion,
                        disabled=CobranzasState.guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="56em",
        ),
        open=CobranzasState.editando,
        on_open_change=CobranzasState.set_editando,
    )


def cobranzas_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de cobranza (POST /cobranzas)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nueva cobranza"),
            rx.vstack(
                rx.vstack(
                    rx.text("cod_cobranza", size="2", weight="medium"),
                    rx.input(
                        value=CobranzasState.nuevo_cod_cobranza,
                        on_change=CobranzasState.set_nuevo_cod_cobranza,
                        placeholder="Ej. COB_05 (3 a 12 caracteres)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Descripción", size="2", weight="medium"),
                    rx.input(
                        value=CobranzasState.nuevo_descripcion,
                        on_change=CobranzasState.set_nuevo_descripcion,
                        placeholder="Descripción de la cobranza",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.cond(
                    CobranzasState.nuevo_error != "",
                    rx.text(
                        CobranzasState.nuevo_error,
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
                            CobranzasState.nuevo_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=CobranzasState.guardar_nuevo,
                        disabled=CobranzasState.nuevo_guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="32em",
        ),
        open=CobranzasState.nuevo_abierto,
        on_open_change=CobranzasState.set_nuevo_abierto,
    )


def cobranzas_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Cobranzas", size="7", as_="h1"),
            rx.text(
                "Catálogo de cobranzas y medios de pago.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        cobranzas_dialogo_nuevo(),
        cobranzas_dialogo_edicion(),
        rx.cond(
            CobranzasState.error != "",
            rx.text(
                CobranzasState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.hstack(
            cobranzas_buscador(),
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=16),
                "Nueva cobranza",
                size="2",
                on_click=CobranzasState.abrir_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            CobranzasState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CobranzasState.cobranzas_filtradas.length() > 0,
                rx.vstack(
                    cobranzas_tabla(),
                    cobranzas_paginacion(),
                    spacing="3",
                    width="100%",
                ),
                rx.card(
                    rx.text(
                        "No hay cobranzas para mostrar.",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
    )


def lineas_tabla() -> rx.Component:
    """Tabla de líneas con estado (suspendida/activa) y acciones por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "nro_linea",
                    "nro_linea",
                    LineasState.sort_col,
                    LineasState.sort_dir,
                    LineasState.set_sort,
                ),
                cabecera_ordenable(
                    "Cobranza",
                    "cobranza_codigo",
                    LineasState.sort_col,
                    LineasState.sort_dir,
                    LineasState.set_sort,
                ),
                cabecera_ordenable(
                    "Condición",
                    "condicion",
                    LineasState.sort_col,
                    LineasState.sort_dir,
                    LineasState.set_sort,
                ),
                cabecera_ordenable(
                    "Propietario",
                    "propietario",
                    LineasState.sort_col,
                    LineasState.sort_dir,
                    LineasState.set_sort,
                ),
                cabecera_ordenable(
                    "Usuario",
                    "usuario",
                    LineasState.sort_col,
                    LineasState.sort_dir,
                    LineasState.set_sort,
                ),
                cabecera_ordenable(
                    "Estado",
                    "active",
                    LineasState.sort_col,
                    LineasState.sort_dir,
                    LineasState.set_sort,
                ),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                LineasState.lineas_pagina,
                lambda linea: rx.table.row(
                    rx.table.row_header_cell(linea["nro_linea"]),
                    rx.table.cell(
                        rx.cond(
                            linea["cobranza_codigo"],
                            linea["cobranza_codigo"],
                            "—",
                        )
                    ),
                    rx.table.cell(
                        rx.cond(linea["condicion"], linea["condicion"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(linea["propietario"], linea["propietario"], "—")
                    ),
                    rx.table.cell(
                        rx.cond(linea["usuario"], linea["usuario"], "—")
                    ),
                    rx.table.cell(
                        rx.hstack(
                            rx.cond(
                                linea["suspendida"],
                                rx.badge(
                                    "Suspendida",
                                    color_scheme="amber",
                                    variant="soft",
                                ),
                                rx.fragment(),
                            ),
                            rx.cond(
                                linea["active"],
                                rx.badge(
                                    "Activo", color_scheme="green", variant="soft"
                                ),
                                rx.badge(
                                    "Inactivo", color_scheme="gray", variant="soft"
                                ),
                            ),
                            spacing="1",
                            wrap="wrap",
                        )
                    ),
                    rx.table.cell(
                        rx.hstack(
                            rx.button(
                                rx.icon("pencil", size=14),
                                "Editar",
                                size="1",
                                variant="soft",
                                on_click=LineasState.abrir_edicion(linea),
                            ),
                            rx.button(
                                rx.icon("power", size=14),
                                rx.cond(linea["active"], "Inactivar", "Activar"),
                                size="1",
                                variant="soft",
                                color_scheme=rx.cond(
                                    linea["active"], "red", "green"
                                ),
                                on_click=LineasState.toggle_activo(linea),
                            ),
                            spacing="2",
                        )
                    ),
                ),
            ),
        ),
        width="100%",
    )


def lineas_filtro() -> rx.Component:
    return rx.hstack(
        rx.input(
            placeholder="Buscar por línea, cobranza, condición, propietario, usuario…",
            value=LineasState.busqueda,
            on_change=LineasState.set_busqueda,
            size="2",
            width="300px",
        ),
        rx.box(
            enum_select(
                CONDICION_OPCIONES,
                LineasState.filtro_condicion,
                LineasState.set_filtro_condicion,
            ),
            width="180px",
        ),
        lineas_filtro_cobranza(),
        rx.checkbox(
            "Sólo inactivas",
            checked=LineasState.solo_inactivas,
            on_change=LineasState.set_solo_inactivas,
            size="2",
        ),
        spacing="3",
        align="center",
    )


def lineas_filtro_cobranza() -> rx.Component:
    """Combo multi-selección de cobranza (componente reutilizable)."""
    return multiselect_combo(
        resumen=LineasState.cobranza_filtro_resumen,
        opciones=LineasState.cobranza_filtro_opciones,
        busqueda=LineasState.cobranza_busqueda,
        seleccion=LineasState.cobranzas_filtro,
        on_busqueda=LineasState.set_cobranza_busqueda,
        on_toggle=LineasState.toggle_cobranza_filtro,
        on_limpiar=LineasState.limpiar_cobranzas_filtro,
        icon="wallet",
        placeholder="Buscar cobranza…",
        unidad="cobranzas",
    )


def lineas_paginacion() -> rx.Component:
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=14),
            "Anterior",
            on_click=LineasState.pagina_anterior,
            disabled=LineasState.pagina <= 1,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        rx.text(
            "Página ",
            LineasState.pagina,
            " de ",
            LineasState.total_paginas,
            size="2",
            color=rx.color("gray", 11),
        ),
        rx.button(
            "Siguiente",
            rx.icon("chevron-right", size=14),
            on_click=LineasState.pagina_siguiente,
            disabled=LineasState.pagina >= LineasState.total_paginas,
            variant="soft",
            color_scheme="gray",
            size="1",
        ),
        spacing="4",
        align="center",
        justify="center",
        width="100%",
    )


def lineas_campos_texto(propietario, usuario, obs, on_propietario, on_usuario, on_obs):
    """Trío propietario/usuario/observación compartido por alta y edición."""
    return rx.vstack(
        rx.vstack(
            rx.text("Propietario", size="2", weight="medium"),
            rx.input(
                value=propietario,
                on_change=on_propietario,
                placeholder="Propietario de la línea (opcional)",
                width="100%",
            ),
            spacing="1",
            width="100%",
            align="start",
        ),
        rx.vstack(
            rx.text("Usuario", size="2", weight="medium"),
            rx.input(
                value=usuario,
                on_change=on_usuario,
                placeholder="Usuario de la línea (opcional)",
                width="100%",
            ),
            spacing="1",
            width="100%",
            align="start",
        ),
        rx.vstack(
            rx.text("Observaciones", size="2", weight="medium"),
            rx.input(
                value=obs,
                on_change=on_obs,
                placeholder="Observaciones (opcional)",
                width="100%",
            ),
            spacing="1",
            width="100%",
            align="start",
        ),
        spacing="3",
        width="100%",
    )


def lineas_detalle_combo_vista() -> rx.Component:
    """Combo principal del detalle de línea: Equipos / Consumos."""
    return rx.select.root(
        rx.select.trigger(placeholder="Vista", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("Equipos", value=LINEA_DETALLE_EQUIPOS),
                rx.select.item("Consumos", value=LINEA_DETALLE_CONSUMOS),
            ),
            position="popper",
        ),
        value=LineasState.detalle_vista,
        on_change=LineasState.set_detalle_vista,
    )


def lineas_consumos_combo_agrupacion() -> rx.Component:
    """Sub-combo de Consumos: Por línea / Por concepto."""
    return rx.select.root(
        rx.select.trigger(placeholder="Agrupación", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("Por línea", value=CONSUMOS_SUBVISTA_POR_LINEA),
                rx.select.item("Por concepto", value=CONSUMOS_SUBVISTA_POR_CONCEPTO),
            ),
            position="popper",
        ),
        value=LineasState.consumos_subvista,
        on_change=LineasState.set_consumos_subvista,
    )


def lineas_consumos_combo_ciclo() -> rx.Component:
    """Combo de ciclos del detalle por concepto (incluye "Todos")."""
    return combo_ciclos(
        LineasState.consumos_ciclo_opciones,
        LineasState.consumos_ciclo_id.to_string(),
        LineasState.seleccionar_consumos_ciclo,
        placeholder="Ciclo",
    )


def lineas_consumos_tabla_por_linea() -> rx.Component:
    """Consumo consolidado por ciclo+plan de la línea."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "Ciclo",
                    "ciclo",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "id_plan",
                    "id_plan",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Plan",
                    "plan",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Neto",
                    "neto",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Impuestos",
                    "impuestos",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Bruto",
                    "bruto",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
            ),
        ),
        rx.table.body(
            rx.foreach(
                LineasState.consumos_filas_pagina,
                lambda consumo: rx.table.row(
                    rx.table.row_header_cell(consumo["ciclo"]),
                    rx.table.cell(consumo["id_plan"]),
                    rx.table.cell(consumo["plan"]),
                    rx.table.cell(consumo["neto"]),
                    rx.table.cell(consumo["impuestos"]),
                    rx.table.cell(consumo["bruto"]),
                ),
            ),
        ),
        width="100%",
    )


def lineas_consumos_tabla_por_concepto() -> rx.Component:
    """Consumo desglosado por concepto (con ciclo opcional)."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "Ciclo",
                    "ciclo",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "id_plan",
                    "id_plan",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Plan",
                    "plan",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "id_concepto",
                    "id_concepto",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Concepto",
                    "concepto",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Neto",
                    "neto",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Impuestos",
                    "impuestos",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
                cabecera_ordenable(
                    "Bruto",
                    "bruto",
                    LineasState.consumos_sort_col,
                    LineasState.consumos_sort_dir,
                    LineasState.set_consumos_sort,
                ),
            ),
        ),
        rx.table.body(
            rx.foreach(
                LineasState.consumos_filas_pagina,
                lambda consumo: rx.table.row(
                    rx.table.row_header_cell(consumo["ciclo"]),
                    rx.table.cell(consumo["id_plan"]),
                    rx.table.cell(consumo["plan"]),
                    rx.table.cell(consumo["id_concepto"]),
                    rx.table.cell(consumo["concepto"]),
                    rx.table.cell(consumo["neto"]),
                    rx.table.cell(consumo["impuestos"]),
                    rx.table.cell(consumo["bruto"]),
                ),
            ),
        ),
        width="100%",
    )


def lineas_dialogo_detalle() -> rx.Component:
    """Sección "Detalle": combo Equipos/Consumos y sus tablas paginadas."""
    return rx.vstack(
        rx.text("Detalle", size="3", weight="bold"),
        rx.flex(
            rx.vstack(
                rx.text("Vista", size="2", weight="medium"),
                lineas_detalle_combo_vista(),
                spacing="1",
                width="100%",
                align="start",
            ),
            rx.cond(
                LineasState.detalle_vista == LINEA_DETALLE_CONSUMOS,
                rx.vstack(
                    rx.text("Agrupación", size="2", weight="medium"),
                    lineas_consumos_combo_agrupacion(),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.fragment(),
            ),
            rx.cond(
                LineasState.detalle_vista == LINEA_DETALLE_CONSUMOS,
                rx.cond(
                    LineasState.consumos_subvista
                    == CONSUMOS_SUBVISTA_POR_CONCEPTO,
                    rx.vstack(
                        rx.text("Ciclo", size="2", weight="medium"),
                        lineas_consumos_combo_ciclo(),
                        spacing="1",
                        width="100%",
                        align="start",
                    ),
                    rx.fragment(),
                ),
                rx.fragment(),
            ),
            spacing="3",
            width="100%",
            align="start",
        ),
        rx.cond(
            LineasState.detalle_vista == LINEA_DETALLE_EQUIPOS,
            rx.vstack(
                rx.cond(
                    LineasState.equipos_cargando,
                    rx.spinner(size="2"),
                    rx.fragment(),
                ),
                rx.cond(
                    LineasState.equipos_error != "",
                    rx.text(
                        LineasState.equipos_error,
                        size="2",
                        color=rx.color("red", 11),
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.box(
                    tabla_equipos(
                        LineasState.equipos_filas_pagina,
                        LineasState.equipos_sort_col,
                        LineasState.equipos_sort_dir,
                        LineasState.set_equipos_sort,
                    ),
                    width="100%",
                    overflow_x="auto",
                ),
                paginacion_detalle(
                    LineasState.equipos_pagina,
                    LineasState.equipos_total_paginas,
                    LineasState.equipos_pagina_anterior,
                    LineasState.equipos_pagina_siguiente,
                ),
                spacing="3",
                width="100%",
                align="start",
            ),
            rx.vstack(
                rx.cond(
                    LineasState.consumos_cargando,
                    rx.spinner(size="2"),
                    rx.fragment(),
                ),
                rx.cond(
                    LineasState.consumos_error != "",
                    rx.text(
                        LineasState.consumos_error,
                        size="2",
                        color=rx.color("red", 11),
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.box(
                    rx.cond(
                        LineasState.consumos_subvista == CONSUMOS_SUBVISTA_POR_CONCEPTO,
                        lineas_consumos_tabla_por_concepto(),
                        lineas_consumos_tabla_por_linea(),
                    ),
                    width="100%",
                    overflow_x="auto",
                ),
                paginacion_detalle(
                    LineasState.consumos_pagina,
                    LineasState.consumos_total_paginas,
                    LineasState.consumos_pagina_anterior,
                    LineasState.consumos_pagina_siguiente,
                ),
                spacing="3",
                width="100%",
                align="start",
            ),
        ),
        spacing="3",
        width="100%",
        align="start",
    )


def lineas_dialogo_edicion() -> rx.Component:
    """Diálogo de edición (sin nro_linea ni suspendida, como LineaEdit)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Editar línea"),
            rx.vstack(
                rx.vstack(
                    rx.text("Cobranza", size="2", weight="medium"),
                    opciones_select(
                        LineasState.cobranza_opciones_select,
                        LineasState.edit_cobranza,
                        LineasState.set_edit_cobranza,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Condición", size="2", weight="medium"),
                    enum_select(
                        CONDICION_OPCIONES,
                        LineasState.edit_condicion,
                        LineasState.set_edit_condicion,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                lineas_campos_texto(
                    LineasState.edit_propietario,
                    LineasState.edit_usuario,
                    LineasState.edit_obs,
                    LineasState.set_edit_propietario,
                    LineasState.set_edit_usuario,
                    LineasState.set_edit_obs,
                ),
                campo_switch(
                    "Activa",
                    LineasState.edit_active,
                    LineasState.set_edit_active,
                ),
                lineas_dialogo_detalle(),
                rx.cond(
                    LineasState.error != "",
                    rx.text(
                        LineasState.error,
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
                            LineasState.guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=LineasState.guardar_edicion,
                        disabled=LineasState.guardando,
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
            ),
            max_width="56em",
            max_height="85vh",
            overflow_y="auto",
        ),
        open=LineasState.editando,
        on_open_change=LineasState.set_editando,
    )


def lineas_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de línea (POST /lineas) con todos los campos."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nueva línea"),
            rx.vstack(
                rx.vstack(
                    rx.text("nro_linea", size="2", weight="medium"),
                    rx.input(
                        value=LineasState.nuevo_nro_linea,
                        on_change=LineasState.set_nuevo_nro_linea,
                        placeholder="Solo dígitos, 4 a 25 (ej. 3511234567)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Cobranza", size="2", weight="medium"),
                    opciones_select(
                        LineasState.cobranza_opciones_select,
                        LineasState.nuevo_cobranza,
                        LineasState.set_nuevo_cobranza,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Condición", size="2", weight="medium"),
                    enum_select(
                        CONDICION_OPCIONES,
                        LineasState.nuevo_condicion,
                        LineasState.set_nuevo_condicion,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                lineas_campos_texto(
                    LineasState.nuevo_propietario,
                    LineasState.nuevo_usuario,
                    LineasState.nuevo_obs,
                    LineasState.set_nuevo_propietario,
                    LineasState.set_nuevo_usuario,
                    LineasState.set_nuevo_obs,
                ),
                campo_switch(
                    "Suspendida",
                    LineasState.nuevo_suspendida,
                    LineasState.set_nuevo_suspendida,
                ),
                campo_switch(
                    "Activa",
                    LineasState.nuevo_active,
                    LineasState.set_nuevo_active,
                ),
                rx.cond(
                    LineasState.nuevo_error != "",
                    rx.text(
                        LineasState.nuevo_error,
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
                            LineasState.nuevo_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=LineasState.guardar_nuevo,
                        disabled=LineasState.nuevo_guardando,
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
        open=LineasState.nuevo_abierto,
        on_open_change=LineasState.set_nuevo_abierto,
    )


def lineas_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Líneas", size="7", as_="h1"),
            rx.text(
                "Catálogo de líneas telefónicas.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        lineas_dialogo_nuevo(),
        lineas_dialogo_edicion(),
        rx.cond(
            LineasState.error != "",
            rx.text(
                LineasState.error,
                size="2",
                color=rx.color("red", 11),
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.hstack(
            lineas_filtro(),
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=16),
                "Nueva línea",
                size="2",
                on_click=LineasState.abrir_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            LineasState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                LineasState.lineas_filtradas.length() > 0,
                rx.vstack(
                    lineas_tabla(),
                    lineas_paginacion(),
                    spacing="3",
                    width="100%",
                ),
                rx.card(
                    rx.text(
                        "No hay líneas para mostrar.",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
    )
