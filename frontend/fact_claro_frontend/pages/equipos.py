"""Página de equipos: listado, alta y edición.

Listado con búsqueda, combo de condición, combo multi-selección de cobranza
(reutiliza los componentes de ``components/filtros.py``) y paginación. Alta y
edición editan los campos base del equipo; el alta puede además generar las
cuotas uniformes (campo "Cantidad de cuotas") y el resto de las cuotas se
gestionan aparte, dentro del diálogo de edición.
"""

import reflex as rx

from ..components.filtros import (
    buscador_select,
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
    """Inputs de montos (neto/impuestos/bruto) y del % de impuestos (S2).

    Los montos se editan libres; el botón "Calcular" deriva los otros dos
    desde el ancla usando el % (impuestos = neto * pct/100, bruto = neto +
    impuestos).
    """
    estado = EquiposState
    if prefixo == "nuevo":
        neto = estado.nuevo_valor_neto
        impuestos = estado.nuevo_valor_impuestos
        bruto = estado.nuevo_valor_bruto
        pct = estado.nuevo_impuestos_pct
        on_neto = estado.set_nuevo_valor_neto
        on_impuestos = estado.set_nuevo_valor_impuestos
        on_bruto = estado.set_nuevo_valor_bruto
        on_pct = estado.set_nuevo_impuestos_pct
        on_calcular = estado.calcular_montos_nuevo
    else:
        neto = estado.edit_valor_neto
        impuestos = estado.edit_valor_impuestos
        bruto = estado.edit_valor_bruto
        pct = estado.edit_impuestos_pct
        on_neto = estado.set_edit_valor_neto
        on_impuestos = estado.set_edit_valor_impuestos
        on_bruto = estado.set_edit_valor_bruto
        on_pct = estado.set_edit_impuestos_pct
        on_calcular = estado.calcular_montos_edicion

    return rx.hstack(
        rx.vstack(
            rx.text("Valor neto", size="2", weight="medium"),
            rx.input(
                value=neto,
                on_change=on_neto,
                placeholder="0.00",
                size="2",
                width="100%",
            ),
            spacing="1",
            flex="1",
            align="start",
        ),
        rx.vstack(
            rx.text("Impuestos %", size="2", weight="medium"),
            rx.hstack(
                rx.input(
                    value=pct,
                    on_change=on_pct,
                    placeholder="37.5",
                    size="2",
                    flex="1",
                ),
                rx.button(
                    "Calcular",
                    size="1",
                    variant="soft",
                    on_click=on_calcular,
                ),
                spacing="1",
                align="center",
                width="100%",
            ),
            spacing="1",
            width="11em",
            flex_shrink="0",
            align="start",
        ),
        rx.vstack(
            rx.text("Impuestos", size="2", weight="medium"),
            rx.input(
                value=impuestos,
                on_change=on_impuestos,
                placeholder="0.00",
                size="2",
                width="100%",
            ),
            spacing="1",
            flex="1",
            align="start",
        ),
        rx.vstack(
            rx.text("Valor bruto", size="2", weight="medium"),
            rx.input(
                value=bruto,
                on_change=on_bruto,
                placeholder="0.00",
                size="2",
                width="100%",
            ),
            spacing="1",
            flex="1",
            align="start",
        ),
        spacing="3",
        width="100%",
        align="start",
    )


def equipos_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de equipo (POST /equipos)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nuevo equipo"),
            rx.vstack(
                rx.vstack(
                    rx.text("Línea", size="2", weight="medium"),
                    # Buscador con filtro mientras se tipea: muestra nro,
                    # propietario y cod cobranza de cada línea, y al elegir
                    # autocompleta la cobranza del equipo (editable abajo).
                    buscador_select(
                        opciones=EquiposState.lineas_buscador_opciones,
                        value=EquiposState.nuevo_linea,
                        etiqueta=EquiposState.nuevo_linea_etiqueta,
                        busqueda=EquiposState.nuevo_linea_busqueda,
                        abierto=EquiposState.nuevo_linea_combo_abierto,
                        on_busqueda=EquiposState.set_nuevo_linea_busqueda,
                        on_elegir=EquiposState.elegir_linea_nueva,
                        on_abierto=EquiposState.set_nuevo_linea_combo_abierto,
                        icon="phone",
                        placeholder="Buscar por nro, propietario o cobranza…",
                        texto_vacio="Elegir línea…",
                        unidad="líneas",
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
                    buscador_select(
                        opciones=EquiposState.nuevo_cobranza_opciones,
                        value=EquiposState.nuevo_cobranza,
                        etiqueta=EquiposState.nuevo_cobranza_etiqueta,
                        busqueda=EquiposState.nuevo_cobranza_busqueda,
                        abierto=EquiposState.nuevo_cobranza_combo_abierto,
                        on_busqueda=EquiposState.set_nuevo_cobranza_busqueda,
                        on_elegir=EquiposState.elegir_nuevo_cobranza,
                        on_abierto=EquiposState.set_nuevo_cobranza_combo_abierto,
                        icon="wallet",
                        placeholder="Buscar por código o nombre…",
                        texto_vacio="Elegir cobranza…",
                        unidad="cobranzas",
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
                    rx.text("Primera cuota", size="2", weight="medium"),
                    # Combo de ciclos: el value es el AAAAMM (no el id), porque el
                    # payload manda ``aniomes_primera_cuota`` como entero.
                    opciones_select(
                        EquiposState.primera_cuota_opciones,
                        EquiposState.nuevo_aniomes,
                        EquiposState.set_nuevo_aniomes,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                _campos_montos("nuevo"),
                rx.vstack(
                    rx.text("Cantidad de cuotas", size="2", weight="medium"),
                    # Cuotas uniformes (S3): vacío = no generar cuotas.
                    rx.input(
                        value=EquiposState.nuevo_cant_cuotas,
                        on_change=EquiposState.set_nuevo_cant_cuotas,
                        type="number",
                        placeholder="Opcional (ej. 12)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.cond(
                    EquiposState.nuevo_cuotas.length() > 0,
                    rx.box(
                        rx.vstack(
                            rx.text(
                                "Cuotas que se van a generar",
                                size="2",
                                weight="medium",
                            ),
                            rx.text(
                                "Podés editar los montos de cada cuota.",
                                size="1",
                                color=rx.color("gray", 11),
                                width="100%",
                            ),
                            rx.hstack(
                                rx.text(
                                    "#", size="1", width="2em", color=rx.color("gray", 11)
                                ),
                                rx.text(
                                    "Periodo",
                                    size="1",
                                    width="6em",
                                    color=rx.color("gray", 11),
                                ),
                                rx.text(
                                    "Neto",
                                    size="1",
                                    width="7em",
                                    color=rx.color("gray", 11),
                                ),
                                rx.text(
                                    "Imp.",
                                    size="1",
                                    width="7em",
                                    color=rx.color("gray", 11),
                                ),
                                rx.text(
                                    "Bruto",
                                    size="1",
                                    width="7em",
                                    color=rx.color("gray", 11),
                                ),
                                spacing="2",
                                align="center",
                                width="100%",
                            ),
                            # S6: montos editables in situ; el nro y el periodo
                            # son de solo lectura.
                            rx.foreach(
                                EquiposState.nuevo_cuotas,
                                lambda cuota: rx.hstack(
                                    rx.text(
                                        cuota["nro"],
                                        size="1",
                                        width="2em",
                                        weight="medium",
                                    ),
                                    rx.text(cuota["periodo"], size="1", width="6em"),
                                    rx.input(
                                        value=cuota["neto"],
                                        on_change=lambda valor: (
                                            EquiposState.set_cuota_preview(
                                                cuota["nro"], "neto", valor
                                            )
                                        ),
                                        placeholder="0.00",
                                        size="1",
                                        width="7em",
                                    ),
                                    rx.input(
                                        value=cuota["impuestos"],
                                        on_change=lambda valor: (
                                            EquiposState.set_cuota_preview(
                                                cuota["nro"], "impuestos", valor
                                            )
                                        ),
                                        placeholder="0.00",
                                        size="1",
                                        width="7em",
                                    ),
                                    rx.input(
                                        value=cuota["bruto"],
                                        on_change=lambda valor: (
                                            EquiposState.set_cuota_preview(
                                                cuota["nro"], "bruto", valor
                                            )
                                        ),
                                        placeholder="0.00",
                                        size="1",
                                        width="7em",
                                    ),
                                    spacing="2",
                                    align="center",
                                    width="100%",
                                ),
                            ),
                            # Aviso informativo (S4): muestra la diferencia de
                            # redondeo de la cuota 1 y no bloquea el guardado.
                            rx.cond(
                                EquiposState.nuevo_redondeo_aviso != "",
                                rx.text(
                                    EquiposState.nuevo_redondeo_aviso,
                                    size="1",
                                    color=rx.color("amber", 11),
                                    width="100%",
                                ),
                                rx.fragment(),
                            ),
                            spacing="1",
                            align="start",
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
            max_width="48em",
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


def _confirmacion_recalculo() -> rx.Component:
    """Confirmación inline del recálculo de cuotas no pagadas (S8).

    Se muestra al apretar "Recalcular" y dice cuántas cuotas se van a
    recalcular; las pagadas quedan intactas. El reparto es local (S9): recién
    se persiste con "Guardar".
    """
    return rx.box(
        rx.vstack(
            rx.text("Recalcular cuotas", size="2", weight="medium"),
            rx.text(EquiposState.recalcular_confirmacion, size="2"),
            rx.text(
                "Se reparte el total del formulario entre las cuotas no "
                "pagadas; la primera absorbe el resto. Las pagadas quedan "
                "igual y el cambio se aplica al guardar.",
                size="1",
                color=rx.color("gray", 11),
            ),
            rx.hstack(
                rx.button(
                    "Cancelar",
                    variant="soft",
                    color_scheme="gray",
                    size="1",
                    on_click=EquiposState.cancelar_recalculo,
                ),
                rx.button(
                    rx.cond(
                        EquiposState.recalcular_guardando,
                        rx.spinner(size="1"),
                        rx.text("Sí, recalcular"),
                    ),
                    size="1",
                    on_click=EquiposState.recalcular_cuotas,
                    disabled=EquiposState.recalcular_guardando,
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

    Las pagadas (ciclo con cierre vigente) son de solo lectura. Los cambios son
    locales (S9): agregar/editar/eliminar/recalcular se aplican recién con
    "Guardar" y "Cancelar" los descarta. El botón "Recalcular" redistribuye el
    total del formulario entre las no pagadas (S8) y queda deshabilitado si no
    hay ninguna.
    """
    return rx.vstack(
        rx.hstack(
            rx.text("Cuotas", size="2", weight="medium"),
            rx.spacer(),
            rx.button(
                rx.icon("refresh_ccw", size=14),
                "Recalcular",
                size="1",
                variant="soft",
                disabled=(
                    ~EquiposState.hay_cuotas_no_pagadas
                    | EquiposState.recalcular_guardando
                ),
                on_click=EquiposState.pedir_confirmacion_recalculo,
            ),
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
        rx.text(
            "Los cambios de cuotas se aplican recién al guardar el equipo.",
            size="1",
            color=rx.color("gray", 11),
        ),
        rx.cond(
            EquiposState.recalcular_confirmando,
            _confirmacion_recalculo(),
            rx.fragment(),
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


def _dato_linea(etiqueta: str, valor) -> rx.Component:
    """Fila etiqueta/valor del panel read-only "Línea" de la edición."""
    return rx.hstack(
        rx.text(etiqueta, size="2", color=rx.color("gray", 11), min_width="7em"),
        rx.text(valor, size="2", weight="medium"),
        spacing="3",
        align="center",
        width="100%",
    )


def _panel_linea_edicion() -> rx.Component:
    """Panel read-only con los datos de la línea del equipo (S9).

    La línea no se cambia desde la edición, así que solo se muestra: nro,
    propietario, cobranza (cod + nombre) y condición. Si no se encontró en las
    líneas cargadas, queda el nro y un aviso, sin romper el diálogo.
    """
    return rx.box(
        rx.vstack(
            rx.text("Línea", size="2", weight="medium"),
            rx.cond(
                EquiposState.edit_linea_encontrada,
                rx.vstack(
                    _dato_linea("N° de línea", EquiposState.edit_linea_nro),
                    _dato_linea(
                        "Propietario",
                        rx.cond(
                            EquiposState.edit_linea_propietario != "",
                            EquiposState.edit_linea_propietario,
                            "—",
                        ),
                    ),
                    _dato_linea(
                        "Cobranza", EquiposState.edit_linea_cobranza_etiqueta
                    ),
                    _dato_linea(
                        "Condición",
                        rx.cond(
                            EquiposState.edit_linea_condicion != "",
                            EquiposState.edit_linea_condicion,
                            "—",
                        ),
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.vstack(
                    _dato_linea(
                        "N° de línea",
                        rx.cond(
                            EquiposState.edit_linea_nro != "",
                            EquiposState.edit_linea_nro,
                            "—",
                        ),
                    ),
                    rx.text(
                        "Línea no encontrada.",
                        size="2",
                        color=rx.color("red", 11),
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
            ),
            spacing="2",
            align="start",
            width="100%",
        ),
        bg=rx.color("gray", 2),
        padding="8px",
        border_radius="6px",
        width="100%",
    )


def equipos_dialogo_edicion() -> rx.Component:
    """Diálogo de edición de equipo.

    "Guardar" hace ``PUT /equipos/{id}`` y, con las cuotas no pagadas staged
    (S9), ``PUT /equipos/{id}/cuotas``; "Cancelar" descarta ambos.
    """
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Editar equipo"),
            rx.vstack(
                _panel_linea_edicion(),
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
                    buscador_select(
                        opciones=EquiposState.edit_cobranza_opciones,
                        value=EquiposState.edit_cobranza,
                        etiqueta=EquiposState.edit_cobranza_etiqueta,
                        busqueda=EquiposState.edit_cobranza_busqueda,
                        abierto=EquiposState.edit_cobranza_combo_abierto,
                        on_busqueda=EquiposState.set_edit_cobranza_busqueda,
                        on_elegir=EquiposState.elegir_edit_cobranza,
                        on_abierto=EquiposState.set_edit_cobranza_combo_abierto,
                        icon="wallet",
                        placeholder="Buscar por código o nombre…",
                        texto_vacio="Elegir cobranza…",
                        unidad="cobranzas",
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
                    rx.text("Primera cuota", size="2", weight="medium"),
                    # Mismo combo que el alta; la edición NO genera cuotas (S5).
                    opciones_select(
                        EquiposState.primera_cuota_opciones,
                        EquiposState.edit_aniomes,
                        EquiposState.set_edit_aniomes,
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
            # Bastante más ancho que el de alta: las filas de cuotas llevan
            # ciclo, monto y las acciones de editar/eliminar.
            max_width="48em",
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
