"""Páginas de catálogos.

Conceptos (3b-1..3b-3), planes (3b-4), cobranzas (3b-5) y líneas (3b-6) ya
tienen pantallas reales consumiendo la API.
"""

import reflex as rx

from ..components.filtros import (
    buscador_select,
    enum_select,
    multiselect_combo,
    paginacion,
)
from ..components.layout import shell
from ..components.tablas import cabecera_ordenable, celda_texto_largo, tabla_lineas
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


def campo(label: str, control) -> rx.Component:
    """Fila label + control de formulario, de ancho completo."""
    return rx.vstack(
        rx.text(label, size="2", weight="medium"),
        control,
        spacing="1",
        width="100%",
        align="start",
    )


def campo_texto(label: str, valor, on_change, *, placeholder: str = "") -> rx.Component:
    """Fila label + input de texto, de ancho completo."""
    return campo(
        label,
        rx.input(
            value=valor,
            on_change=on_change,
            placeholder=placeholder,
            width="100%",
        ),
    )


def mensaje_error(error) -> rx.Component:
    """Texto de error de un formulario (nada si no hay error)."""
    return rx.cond(
        error != "",
        rx.text(error, size="2", color=rx.color("red", 11), width="100%"),
        rx.fragment(),
    )


def acciones_dialogo(guardando, on_guardar) -> rx.Component:
    """Footer del diálogo: Cancelar + Guardar (con spinner mientras guarda)."""
    return rx.hstack(
        rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray")),
        rx.button(
            rx.cond(guardando, rx.spinner(size="1"), rx.text("Guardar")),
            on_click=on_guardar,
            disabled=guardando,
        ),
        spacing="3",
        justify="end",
        width="100%",
    )


def dialogo_formulario(
    titulo: str,
    abierto,
    on_abierto,
    *campos,
    ancho: str = "32em",
    alto: str = "",
) -> rx.Component:
    """Diálogo controlado con título y un formulario vertical de ``campos``.

    ``ancho`` es el ``max_width`` del contenido (los diálogos con tabla de
    detalle lo agrandan) y ``alto`` agrega scroll vertical (``85vh`` en los
    formularios largos); vacío deja el alto natural.
    """
    recorte = {"max_height": alto, "overflow_y": "auto"} if alto else {}
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(titulo),
            rx.vstack(*campos, spacing="4", width="100%"),
            max_width=ancho,
            **recorte,
        ),
        open=abierto,
        on_open_change=on_abierto,
    )


def pagina_catalogo(
    titulo: str,
    subtitulo: str,
    dialogo_alta,
    dialogo_edicion,
    error,
    filtro,
    etiqueta_nuevo: str,
    on_nuevo,
    cargando,
    hay_filas,
    tabla,
    barra_paginacion,
    texto_vacio: str,
) -> rx.Component:
    """Esqueleto de página de catálogo: encabezado, filtros, tabla y estado.

    ``hay_filas`` es el Var que decide entre la tabla y la tarjeta de "sin
    datos"; ``error`` el Var del error del listado.
    """
    return shell(
        rx.vstack(
            rx.heading(titulo, size="7", as_="h1"),
            rx.text(subtitulo, size="3", color=rx.color("gray", 11)),
            spacing="2",
            width="100%",
            align="start",
        ),
        dialogo_alta,
        dialogo_edicion,
        mensaje_error(error),
        rx.hstack(
            filtro,
            rx.spacer(),
            rx.button(
                rx.icon("plus", size=16),
                etiqueta_nuevo,
                size="2",
                on_click=on_nuevo,
            ),
            width="100%",
            align="center",
        ),
        rx.cond(
            cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                hay_filas,
                rx.vstack(
                    tabla,
                    barra_paginacion,
                    spacing="3",
                    width="100%",
                ),
                rx.card(
                    rx.text(
                        texto_vacio,
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    width="100%",
                ),
            ),
        ),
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


def conceptos_dialogo_edicion() -> rx.Component:
    """Diálogo único de edición, abierto desde la fila (``abrir_edicion``)."""
    return dialogo_formulario(
        "Editar concepto",
        ConceptosState.editando,
        ConceptosState.set_editando,
        campo_texto(
            "Descripción",
            ConceptosState.edit_descripcion,
            ConceptosState.set_edit_descripcion,
            placeholder="Descripción del concepto",
        ),
        campo(
            "Tipo de concepto",
            enum_select(
                TIPO_CONCEPTO_OPCIONES,
                ConceptosState.edit_tipo,
                ConceptosState.set_edit_tipo,
            ),
        ),
        campo_switch(
            "Extra factura",
            ConceptosState.edit_extra,
            ConceptosState.set_edit_extra,
        ),
        mensaje_error(ConceptosState.error),
        acciones_dialogo(ConceptosState.guardando, ConceptosState.guardar_edicion),
    )


def conceptos_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de concepto (POST /conceptos)."""
    return dialogo_formulario(
        "Nuevo concepto",
        ConceptosState.nuevo_abierto,
        ConceptosState.set_nuevo_abierto,
        campo_texto(
            "id_concepto",
            ConceptosState.nuevo_id_concepto,
            ConceptosState.set_nuevo_id_concepto,
            placeholder="Ej. ABO_MENS (3 a 10 caracteres)",
        ),
        campo_texto(
            "Descripción",
            ConceptosState.nuevo_descripcion,
            ConceptosState.set_nuevo_descripcion,
            placeholder="Descripción del concepto (opcional)",
        ),
        campo(
            "Tipo de concepto",
            enum_select(
                TIPO_CONCEPTO_OPCIONES,
                ConceptosState.nuevo_tipo,
                ConceptosState.set_nuevo_tipo,
            ),
        ),
        campo_switch(
            "Extra factura",
            ConceptosState.nuevo_extra,
            ConceptosState.set_nuevo_extra,
        ),
        mensaje_error(ConceptosState.nuevo_error),
        acciones_dialogo(ConceptosState.nuevo_guardando, ConceptosState.guardar_nuevo),
    )


def conceptos_page() -> rx.Component:
    return pagina_catalogo(
        "Conceptos",
        "Catálogo de conceptos facturables.",
        conceptos_dialogo_nuevo(),
        conceptos_dialogo_edicion(),
        ConceptosState.error,
        conceptos_filtro(),
        "Nuevo concepto",
        ConceptosState.abrir_nuevo,
        ConceptosState.cargando,
        ConceptosState.conceptos_filtrados.length() > 0,
        conceptos_tabla(),
        paginacion(
            ConceptosState.pagina,
            ConceptosState.total_paginas,
            ConceptosState.pagina_anterior,
            ConceptosState.pagina_siguiente,
        ),
        "No hay conceptos para mostrar.",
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


def planes_dialogo_edicion() -> rx.Component:
    """Diálogo único de edición de plan (abierto desde la fila)."""
    return dialogo_formulario(
        "Editar plan",
        PlanesState.editando,
        PlanesState.set_editando,
        campo_texto(
            "Descripción",
            PlanesState.edit_descripcion,
            PlanesState.set_edit_descripcion,
            placeholder="Descripción del plan",
        ),
        campo(
            "Tipo de plan",
            enum_select(
                TIPO_PLAN_OPCIONES,
                PlanesState.edit_tipo,
                PlanesState.set_edit_tipo,
            ),
        ),
        campo_switch(
            "Activo",
            PlanesState.edit_activo,
            PlanesState.set_edit_activo,
        ),
        mensaje_error(PlanesState.error),
        acciones_dialogo(PlanesState.guardando, PlanesState.guardar_edicion),
    )


def planes_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de plan (POST /planes)."""
    return dialogo_formulario(
        "Nuevo plan",
        PlanesState.nuevo_abierto,
        PlanesState.set_nuevo_abierto,
        campo_texto(
            "id_plan",
            PlanesState.nuevo_id_plan,
            PlanesState.set_nuevo_id_plan,
            placeholder="Ej. PLAN_MOVIL (3 a 10 caracteres)",
        ),
        campo_texto(
            "Descripción",
            PlanesState.nuevo_descripcion,
            PlanesState.set_nuevo_descripcion,
            placeholder="Descripción del plan (opcional)",
        ),
        campo(
            "Tipo de plan",
            enum_select(
                TIPO_PLAN_OPCIONES,
                PlanesState.nuevo_tipo,
                PlanesState.set_nuevo_tipo,
            ),
        ),
        mensaje_error(PlanesState.nuevo_error),
        acciones_dialogo(PlanesState.nuevo_guardando, PlanesState.guardar_nuevo),
    )


def planes_page() -> rx.Component:
    return pagina_catalogo(
        "Planes",
        "Catálogo de planes de telefonía.",
        planes_dialogo_nuevo(),
        planes_dialogo_edicion(),
        PlanesState.error,
        planes_filtro(),
        "Nuevo plan",
        PlanesState.abrir_nuevo,
        PlanesState.cargando,
        PlanesState.planes_filtrados.length() > 0,
        planes_tabla(),
        paginacion(
            PlanesState.pagina,
            PlanesState.total_paginas,
            PlanesState.pagina_anterior,
            PlanesState.pagina_siguiente,
        ),
        "No hay planes para mostrar.",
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


def _href_linea(linea) -> rx.Var:
    """URL de la línea en su página (form→form) para el ancla de cada fila.

    Convención genérica de apertura: ``?<clave>=<valor>``. La página destino
    lee ``?nro_linea=`` en su ``on_load``. ``use_json=False`` evita las comillas
    que ``to_string()`` agrega a los strings.
    """
    return "/catalogos/lineas?nro_linea=" + linea["nro_linea"].to_string(
        use_json=False
    )


def cobranzas_detalle_tabla_lineas() -> rx.Component:
    """Tabla de líneas del detalle de cobranza, con acción para abrir cada
    línea en su formulario (form→form)."""
    return tabla_lineas(
        CobranzasState.detalle_filas_pagina,
        CobranzasState.detalle_sort_col,
        CobranzasState.detalle_sort_dir,
        CobranzasState.set_detalle_sort,
        variante="detalle",
        href_abrir=_href_linea,
    )


def _href_equipo(equipo) -> rx.Var:
    """URL del equipo en su página (form→form) para el ancla de cada fila.

    Misma convención que ``_href_linea``: ``?<clave>=<valor>``, leída por la
    página destino en su ``on_load``. La clave es ``equipo_id`` y no
    ``nro_serie`` porque el nro. de serie es opcional (viene vacío en la mayor
    parte de la data). ``use_json=False`` evita las comillas que ``to_string()``
    agrega.
    """
    return "/equipos?equipo_id=" + equipo["equipo_id"].to_string(use_json=False)


def tabla_equipos(
    filas, sort_col, sort_dir, on_sort, *, href_abrir=None
) -> rx.Component:
    """Tabla de equipos (sin nro_serie), reutilizable por cualquier formulario.

    ``filas`` es una lista de dicts ya formateada con las claves
    ``nro_linea, descripcion, condicion, cant_cuotas, primera_cuota,
    valor_bruto``: la usan el detalle de cobranza y el de línea. El orden es
    responsabilidad del State que la invoca: recibe ``sort_col``/``sort_dir`` y
    el handler ``on_sort`` para que las cabeceras sean clicables.

    Con ``href_abrir`` (callable ``fila -> href``) agrega una columna de acción
    con un ancla nativa que abre el equipo en su formulario (form→form). La
    fila debe traer ``equipo_id``; si no lo trae, la celda muestra "—" en lugar
    de un link a una URL inválida.
    """
    columnas = [
        cabecera_ordenable("nro_linea", "nro_linea", sort_col, sort_dir, on_sort),
        cabecera_ordenable("Descripción", "descripcion", sort_col, sort_dir, on_sort),
        cabecera_ordenable("Condición", "condicion", sort_col, sort_dir, on_sort),
        cabecera_ordenable("Cant. cuotas", "cant_cuotas", sort_col, sort_dir, on_sort),
        cabecera_ordenable(
            "Primera cuota", "primera_cuota", sort_col, sort_dir, on_sort
        ),
        cabecera_ordenable("Valor bruto", "valor_bruto", sort_col, sort_dir, on_sort),
    ]
    if href_abrir is not None:
        columnas.append(rx.table.column_header_cell(""))

    def _celdas(equipo) -> list:
        """Celdas comunes a las dos variantes (sin la de acción)."""
        return [
            rx.table.row_header_cell(equipo["nro_linea"]),
            celda_texto_largo(equipo["descripcion"], max_width="18em"),
            rx.table.cell(equipo["condicion"]),
            rx.table.cell(equipo["cant_cuotas"]),
            rx.table.cell(equipo["primera_cuota"]),
            rx.table.cell(equipo["valor_bruto"]),
        ]

    def _fila_con_accion(equipo):
        return rx.table.row(
            *_celdas(equipo),
            rx.table.cell(
                rx.cond(
                    equipo["equipo_id"],
                    rx.link(
                        rx.button(
                            rx.icon("external-link", size=14),
                            "Abrir",
                            size="1",
                            variant="soft",
                        ),
                        href=href_abrir(equipo),
                        underline="none",
                    ),
                    rx.text("—", size="2", color=rx.color("gray", 11)),
                ),
            ),
        )

    def _fila_sin_accion(equipo):
        return rx.table.row(*_celdas(equipo))

    return rx.table.root(
        rx.table.header(rx.table.row(*columnas)),
        rx.table.body(
            rx.foreach(
                filas,
                _fila_sin_accion if href_abrir is None else _fila_con_accion,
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
    """Barra "Anterior · Página X de Y · Siguiente" (alias de ``paginacion``).

    El nombre se conserva porque ``pages/ciclos.py`` la importa de acá; el
    componente vive en ``components.filtros``.
    """
    return paginacion(pagina, total_paginas, on_anterior, on_siguiente)


def cobranzas_dialogo_detalle() -> rx.Component:
    """Sección "Detalle": combos y tabla de líneas/equipos/cuotas."""
    return rx.vstack(
        rx.text("Detalle", size="3", weight="bold"),
        rx.flex(
            campo("Vista", cobranzas_detalle_combo_vista()),
            rx.cond(
                CobranzasState.detalle_vista == DETALLE_VISTA_LINEAS,
                campo("Periodo", cobranzas_detalle_combo_periodo()),
                campo("Equipos / Cuotas", cobranzas_detalle_combo_subvista()),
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
        mensaje_error(CobranzasState.detalle_error),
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
                        href_abrir=_href_equipo,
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
    return dialogo_formulario(
        "Editar cobranza",
        CobranzasState.editando,
        CobranzasState.set_editando,
        campo_texto(
            "Descripción",
            CobranzasState.edit_descripcion,
            CobranzasState.set_edit_descripcion,
            placeholder="Descripción de la cobranza",
        ),
        cobranzas_dialogo_detalle(),
        mensaje_error(CobranzasState.error),
        acciones_dialogo(CobranzasState.guardando, CobranzasState.guardar_edicion),
        # Más ancho que el resto: tabla de detalle de 8 columnas + acción.
        ancho="76em",
    )


def cobranzas_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de cobranza (POST /cobranzas)."""
    return dialogo_formulario(
        "Nueva cobranza",
        CobranzasState.nuevo_abierto,
        CobranzasState.set_nuevo_abierto,
        campo_texto(
            "cod_cobranza",
            CobranzasState.nuevo_cod_cobranza,
            CobranzasState.set_nuevo_cod_cobranza,
            placeholder="Ej. COB_05 (3 a 12 caracteres)",
        ),
        campo_texto(
            "Descripción",
            CobranzasState.nuevo_descripcion,
            CobranzasState.set_nuevo_descripcion,
            placeholder="Descripción de la cobranza",
        ),
        mensaje_error(CobranzasState.nuevo_error),
        acciones_dialogo(CobranzasState.nuevo_guardando, CobranzasState.guardar_nuevo),
    )


def cobranzas_page() -> rx.Component:
    return pagina_catalogo(
        "Cobranzas",
        "Catálogo de cobranzas y medios de pago.",
        cobranzas_dialogo_nuevo(),
        cobranzas_dialogo_edicion(),
        CobranzasState.error,
        cobranzas_buscador(),
        "Nueva cobranza",
        CobranzasState.abrir_nuevo,
        CobranzasState.cargando,
        CobranzasState.cobranzas_filtradas.length() > 0,
        cobranzas_tabla(),
        paginacion(
            CobranzasState.pagina,
            CobranzasState.total_paginas,
            CobranzasState.pagina_anterior,
            CobranzasState.pagina_siguiente,
        ),
        "No hay cobranzas para mostrar.",
    )


def lineas_tabla() -> rx.Component:
    """Tabla de líneas de la página: columnas de catálogo + acciones por fila."""
    return tabla_lineas(
        LineasState.lineas_pagina,
        LineasState.sort_col,
        LineasState.sort_dir,
        LineasState.set_sort,
        variante="pagina",
        on_editar=LineasState.abrir_edicion,
        on_toggle=LineasState.toggle_activo,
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


def lineas_campos_texto(propietario, usuario, obs, on_propietario, on_usuario, on_obs):
    """Trío propietario/usuario/observación compartido por alta y edición."""
    return rx.vstack(
        campo_texto(
            "Propietario",
            propietario,
            on_propietario,
            placeholder="Propietario de la línea (opcional)",
        ),
        campo_texto(
            "Usuario",
            usuario,
            on_usuario,
            placeholder="Usuario de la línea (opcional)",
        ),
        campo_texto(
            "Observaciones",
            obs,
            on_obs,
            placeholder="Observaciones (opcional)",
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
                    celda_texto_largo(consumo["plan"]),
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
                    celda_texto_largo(consumo["plan"]),
                    rx.table.cell(consumo["id_concepto"]),
                    celda_texto_largo(consumo["concepto"]),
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
            campo("Vista", lineas_detalle_combo_vista()),
            rx.cond(
                LineasState.detalle_vista == LINEA_DETALLE_CONSUMOS,
                campo("Agrupación", lineas_consumos_combo_agrupacion()),
                rx.fragment(),
            ),
            rx.cond(
                LineasState.detalle_vista == LINEA_DETALLE_CONSUMOS,
                rx.cond(
                    LineasState.consumos_subvista
                    == CONSUMOS_SUBVISTA_POR_CONCEPTO,
                    campo("Ciclo", lineas_consumos_combo_ciclo()),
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
                mensaje_error(LineasState.equipos_error),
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
                mensaje_error(LineasState.consumos_error),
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


def lineas_select_cobranza(
    opciones, value, etiqueta, busqueda, abierto, handlers
) -> rx.Component:
    """Buscador de cobranza de los formularios de línea (alta y edición)."""
    return buscador_select(
        opciones=opciones,
        value=value,
        etiqueta=etiqueta,
        busqueda=busqueda,
        abierto=abierto,
        on_busqueda=handlers[0],
        on_elegir=handlers[1],
        on_abierto=handlers[2],
        icon="wallet",
        placeholder="Buscar por código o nombre…",
        texto_vacio="Elegir cobranza…",
        unidad="cobranzas",
    )


def lineas_dialogo_edicion() -> rx.Component:
    """Diálogo de edición (sin nro_linea ni suspendida, como LineaEdit)."""
    return dialogo_formulario(
        "Editar línea",
        LineasState.editando,
        LineasState.set_editando,
        campo(
            "Cobranza",
            lineas_select_cobranza(
                LineasState.edit_cobranza_opciones,
                LineasState.edit_cobranza,
                LineasState.edit_cobranza_etiqueta,
                LineasState.edit_cobranza_busqueda,
                LineasState.edit_cobranza_combo_abierto,
                (
                    LineasState.set_edit_cobranza_busqueda,
                    LineasState.elegir_edit_cobranza,
                    LineasState.set_edit_cobranza_combo_abierto,
                ),
            ),
        ),
        campo(
            "Condición",
            enum_select(
                CONDICION_OPCIONES,
                LineasState.edit_condicion,
                LineasState.set_edit_condicion,
            ),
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
        mensaje_error(LineasState.error),
        acciones_dialogo(LineasState.guardando, LineasState.guardar_edicion),
        ancho="72em",
        alto="85vh",
    )


def lineas_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de línea (POST /lineas) con todos los campos."""
    return dialogo_formulario(
        "Nueva línea",
        LineasState.nuevo_abierto,
        LineasState.set_nuevo_abierto,
        campo_texto(
            "nro_linea",
            LineasState.nuevo_nro_linea,
            LineasState.set_nuevo_nro_linea,
            placeholder="Solo dígitos, 4 a 25 (ej. 3511234567)",
        ),
        campo(
            "Cobranza",
            lineas_select_cobranza(
                LineasState.nuevo_cobranza_opciones,
                LineasState.nuevo_cobranza,
                LineasState.nuevo_cobranza_etiqueta,
                LineasState.nuevo_cobranza_busqueda,
                LineasState.nuevo_cobranza_combo_abierto,
                (
                    LineasState.set_nuevo_cobranza_busqueda,
                    LineasState.elegir_nuevo_cobranza,
                    LineasState.set_nuevo_cobranza_combo_abierto,
                ),
            ),
        ),
        campo(
            "Condición",
            enum_select(
                CONDICION_OPCIONES,
                LineasState.nuevo_condicion,
                LineasState.set_nuevo_condicion,
            ),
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
        mensaje_error(LineasState.nuevo_error),
        acciones_dialogo(LineasState.nuevo_guardando, LineasState.guardar_nuevo),
        ancho="34em",
        alto="85vh",
    )


def lineas_page() -> rx.Component:
    return pagina_catalogo(
        "Líneas",
        "Catálogo de líneas telefónicas.",
        lineas_dialogo_nuevo(),
        lineas_dialogo_edicion(),
        LineasState.error,
        lineas_filtro(),
        "Nueva línea",
        LineasState.abrir_nuevo,
        LineasState.cargando,
        LineasState.lineas_filtradas.length() > 0,
        lineas_tabla(),
        paginacion(
            LineasState.pagina,
            LineasState.total_paginas,
            LineasState.pagina_anterior,
            LineasState.pagina_siguiente,
        ),
        "No hay líneas para mostrar.",
    )
