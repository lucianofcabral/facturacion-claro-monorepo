"""Páginas de ciclos: listado de cards y detalle de un ciclo.

El detalle es el "hub" del ciclo: encabezado con las acciones globales
(factura y asiento) y pestañas para el resumen por línea, los cierres (con su
historial y la acción de cerrar/reabrir), los consumos, los importes del
ciclo, las cuotas de equipos, los archivos y la exportación por condición.
"""

import reflex as rx

from ..components.filtros import multiselect_combo, opciones_select
from ..components.layout import shell
from ..components.tablas import cabecera_ordenable
from ..state import (
    CONSUMOS_SUBVISTA_POR_COBRANZA,
    CONSUMOS_SUBVISTA_POR_CONCEPTO,
    CONSUMOS_SUBVISTA_POR_LINEA,
    CicloDetalleState,
    CiclosState,
    ImportarState,
)
from .catalogos import paginacion_detalle
from .importar import importar_dialog

# Valores de las pestañas del hub del ciclo (rx.tabs.trigger/content).
TAB_CIERRES = "cierres"
TAB_CONSUMOS = "consumos"
TAB_IMPORTES = "importes"
TAB_CUOTAS = "cuotas"
TAB_ARCHIVOS = "archivos"

# Id del ``rx.upload`` de la pestaña "Archivos" (los handlers reciben los
# archivos ya subidos por ``rx.upload_files(upload_id=...)``).
UPLOAD_DOCUMENTOS_ID = "ciclo_documentos"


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
        rx.hstack(
            rx.vstack(
                rx.heading("Ciclos", size="7", as_="h1"),
                rx.text(
                    "Ciclos de facturación y sus cierres.",
                    size="3",
                    color=rx.color("gray", 11),
                ),
                spacing="2",
                align="start",
            ),
            rx.spacer(),
            rx.button(
                rx.icon("upload", size=16),
                "Importar ciclo",
                on_click=ImportarState.abrir_importar,
                variant="soft",
            ),
            width="100%",
            align="center",
        ),
        importar_dialog(),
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
        rx.hstack(
            ciclo_detalle_boton_factura(),
            ciclo_detalle_boton_asiento(),
            spacing="3",
            wrap="wrap",
            width="100%",
            justify="start",
            padding_top="0.5em",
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


def ciclo_detalle_boton_asiento() -> rx.Component:
    """Genera y descarga el asiento contable (PDF) del cierre vigente."""
    return rx.button(
        rx.cond(
            CicloDetalleState.descargando_asiento,
            rx.spinner(size="1"),
            rx.icon("file-text", size=16),
        ),
        "Generar asiento PDF",
        on_click=CicloDetalleState.descargar_asiento,
        disabled=CicloDetalleState.descargando_asiento,
        variant="soft",
        size="3",
    )


def ciclo_detalle_boton_cerrar() -> rx.Component:
    """Botón "Cerrar ciclo" con diálogo de confirmación.

    Cerrar el ciclo persiste el snapshot de las planillas y genera factura y
    asiento, así que la acción pide confirmación antes de llamar a la API.
    """
    return rx.alert_dialog.root(
        rx.alert_dialog.trigger(
            rx.button(
                rx.icon("lock", size=16),
                "Cerrar ciclo",
                color_scheme="red",
                size="3",
                disabled=CicloDetalleState.cerrando,
            ),
        ),
        rx.alert_dialog.content(
            rx.alert_dialog.title("Cerrar el ciclo"),
            rx.alert_dialog.description(
                "Se guarda el snapshot de las planillas del ciclo y se "
                "generan la factura y el asiento. ¿Confirmás el cierre?",
                size="2",
            ),
            rx.hstack(
                rx.alert_dialog.cancel(
                    rx.button("Cancelar", variant="soft", color_scheme="gray")
                ),
                rx.alert_dialog.action(
                    rx.button(
                        "Cerrar ciclo",
                        color_scheme="red",
                        on_click=CicloDetalleState.cerrar_ciclo,
                    ),
                ),
                spacing="3",
                justify="end",
                width="100%",
                margin_top="1em",
            ),
        ),
    )


def ciclo_detalle_boton_reabrir() -> rx.Component:
    """Botón "Reabrir ciclo" con confirmación (desmarca el cierre vigente)."""
    return rx.alert_dialog.root(
        rx.alert_dialog.trigger(
            rx.button(
                rx.icon("lock_open", size=16),
                "Reabrir ciclo",
                color_scheme="amber",
                size="3",
                disabled=rx.cond(
                    CicloDetalleState.hay_cierre,
                    CicloDetalleState.reabriendo,
                    True,
                ),
            ),
        ),
        rx.alert_dialog.content(
            rx.alert_dialog.title("Reabrir el ciclo"),
            rx.alert_dialog.description(
                "Se desmarca el cierre vigente para poder corregir cuotas. "
                "El cierre anterior y sus snapshots quedan como historial. "
                "¿Confirmás?",
                size="2",
            ),
            rx.hstack(
                rx.alert_dialog.cancel(
                    rx.button("Cancelar", variant="soft", color_scheme="gray")
                ),
                rx.alert_dialog.action(
                    rx.button(
                        "Reabrir",
                        color_scheme="amber",
                        on_click=CicloDetalleState.reabrir_ciclo,
                    ),
                ),
                spacing="3",
                justify="end",
                width="100%",
                margin_top="1em",
            ),
        ),
    )


def ciclo_detalle_tab_cierres() -> rx.Component:
    """Pestaña Cierres: historial en tarjetas + acción de cerrar/reabrir.

    Arriba quedan las acciones del ciclo y el estado del cierre vigente; abajo
    las tarjetas del historial, con el cierre oficial destacado y el resto en
    segundo plano. Al abrir una tarjeta se ve el detalle del cierre (metadata,
    planillas con totales y documentos descargables).
    """
    return rx.vstack(
        rx.card(
            rx.vstack(
                rx.text("Cierre del ciclo", size="2", weight="medium"),
                rx.hstack(
                    rx.text(
                        "Fecha de cierre:",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    rx.text(
                        CicloDetalleState.cierre_fecha,
                        size="2",
                        weight="medium",
                    ),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                    width="100%",
                ),
                rx.hstack(
                    rx.text("Estado:", size="2", color=rx.color("gray", 11)),
                    rx.badge(
                        CicloDetalleState.cierre_estado_texto,
                        color_scheme=rx.cond(
                            CicloDetalleState.hay_cierre, "green", "gray"
                        ),
                        variant="soft",
                    ),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                    width="100%",
                ),
                rx.hstack(
                    ciclo_detalle_boton_cerrar(),
                    ciclo_detalle_boton_reabrir(),
                    ciclo_detalle_boton_actualizar(
                        CicloDetalleState.cargar_cierre,
                        CicloDetalleState.cierre_cargando,
                    ),
                    spacing="3",
                    wrap="wrap",
                    width="100%",
                    justify="start",
                ),
                spacing="3",
                width="100%",
                align="start",
            ),
            width="100%",
        ),
        rx.hstack(
            rx.text("Historial de cierres", size="2", weight="medium"),
            rx.spacer(),
            ciclo_detalle_boton_actualizar(
                CicloDetalleState.cargar_cierres,
                CicloDetalleState.cierres_cargando,
            ),
            spacing="2",
            width="100%",
            align="center",
            wrap="wrap",
        ),
        rx.cond(
            CicloDetalleState.cierres_cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CicloDetalleState.hay_cierres,
                rx.grid(
                    rx.foreach(
                        CicloDetalleState.cierres_tarjetas,
                        ciclo_detalle_card_cierre,
                    ),
                    columns=rx.breakpoints(initial="1", md="2"),
                    spacing="4",
                    width="100%",
                    align="start",
                ),
                ciclo_detalle_sin_datos("Este ciclo todavía no tiene cierres."),
            ),
        ),
        ciclo_detalle_exportar_planillas(),
        ciclo_detalle_dialogo_cierre(),
        spacing="4",
        width="100%",
    )


def ciclo_detalle_card_cierre(cierre) -> rx.Component:
    """Tarjeta de un cierre del historial.

    El cierre oficial (``vigente``) se destaca con borde y badge verde; los
    históricos quedan con badge gris. El botón abre el detalle del cierre.
    """
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.text("Cierre del ", cierre["fecha"], size="2", weight="medium"),
                    rx.text(
                        cierre["cant_planillas"].to_string(),
                        " planillas · ",
                        cierre["cant_documentos"].to_string(),
                        " documentos",
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    spacing="1",
                    align="start",
                ),
                rx.spacer(),
                rx.badge(
                    cierre["estado"],
                    color_scheme=rx.cond(cierre["vigente"], "green", "gray"),
                    variant=rx.cond(cierre["vigente"], "solid", "soft"),
                ),
                spacing="3",
                align="center",
                width="100%",
                wrap="wrap",
            ),
            rx.button(
                rx.icon("eye", size=16),
                rx.cond(cierre["vigente"], "Ver datos oficiales", "Ver datos"),
                on_click=CicloDetalleState.ver_cierre(cierre["id"]),
                variant="soft",
                color_scheme=rx.cond(cierre["vigente"], "green", "gray"),
                size="2",
                width="100%",
            ),
            spacing="3",
            width="100%",
            align="start",
        ),
        variant=rx.cond(cierre["vigente"], "surface", "ghost"),
        border=rx.cond(
            cierre["vigente"],
            f"2px solid {rx.color('green', 8)}",
            f"1px solid {rx.color('gray', 5)}",
        ),
        width="100%",
    )


def ciclo_detalle_dialogo_cierre() -> rx.Component:
    """Diálogo con la vista de datos del cierre abierto.

    Metadata (fecha y estado), planillas del snapshot con sus totales y los
    documentos del cierre. Cada planilla tiene su botón de descarga Excel y
    cada documento su botón de descarga (PDF de factura y asiento).
    """
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(
                "Cierre del ", CicloDetalleState.cierre_detalle_titulo
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Estado:", size="2", color=rx.color("gray", 11)),
                    rx.badge(
                        CicloDetalleState.cierre_detalle_estado_texto,
                        color_scheme=rx.cond(
                            CicloDetalleState.cierre_detalle_estado_texto
                            == "Oficial",
                            "green",
                            "gray",
                        ),
                        variant="soft",
                    ),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                    width="100%",
                ),
                rx.separator(width="100%"),
                rx.cond(
                    CicloDetalleState.cierre_detalle_cargando,
                    rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
                    rx.fragment(
                        ciclo_detalle_dialogo_planillas(),
                        ciclo_detalle_dialogo_documentos(),
                    ),
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button(
                            "Cerrar",
                            variant="soft",
                            color_scheme="gray",
                            on_click=CicloDetalleState.cerrar_detalle_cierre,
                        ),
                    ),
                    spacing="3",
                    justify="end",
                    width="100%",
                    margin_top="1em",
                ),
                spacing="3",
                width="100%",
                align="start",
            ),
            max_width="46em",
        ),
        open=CicloDetalleState.cierre_detalle_abierto > 0,
        on_open_change=CicloDetalleState.set_cierre_detalle_abierto,
    )


def ciclo_detalle_dialogo_planillas() -> rx.Component:
    """Planillas del cierre abierto: totales por columna y descarga Excel."""
    return rx.vstack(
        rx.text("Planillas del cierre", size="2", weight="medium"),
        rx.cond(
            CicloDetalleState.cierre_detalle_planillas.length() > 0,
            rx.foreach(
                CicloDetalleState.cierre_detalle_planillas,
                lambda planilla: rx.card(
                    rx.vstack(
                        rx.hstack(
                            rx.vstack(
                                rx.text(
                                    planilla["nombre"],
                                    size="2",
                                    weight="medium",
                                ),
                                rx.cond(
                                    planilla["descripcion"] != "",
                                    rx.text(
                                        planilla["descripcion"],
                                        size="1",
                                        color=rx.color("gray", 11),
                                    ),
                                    rx.fragment(),
                                ),
                                spacing="1",
                                align="start",
                            ),
                            rx.spacer(),
                            rx.button(
                                rx.cond(
                                    CicloDetalleState.descargando_planilla
                                    == planilla["planilla_id"].to_string(),
                                    rx.spinner(size="1"),
                                    rx.icon("download", size=16),
                                ),
                                "Excel",
                                on_click=CicloDetalleState.descargar_planilla_cierre(
                                    planilla["planilla_id"]
                                ),
                                disabled=CicloDetalleState.descargando_planilla
                                != "",
                                variant="soft",
                                color_scheme="gray",
                                size="1",
                            ),
                            spacing="2",
                            align="center",
                            width="100%",
                            wrap="wrap",
                        ),
                        rx.foreach(
                            planilla["totales"],
                            lambda fila: rx.hstack(
                                rx.text(
                                    fila["label"],
                                    size="1",
                                    color=rx.color("gray", 11),
                                ),
                                rx.spacer(),
                                rx.text(fila["valor"], size="1", weight="medium"),
                                spacing="2",
                                align="center",
                                width="100%",
                            ),
                        ),
                        spacing="2",
                        width="100%",
                        align="start",
                    ),
                    width="100%",
                ),
            ),
            ciclo_detalle_sin_datos(
                "Este cierre no tiene planillas guardadas."
            ),
        ),
        spacing="2",
        width="100%",
        align="start",
    )


def ciclo_detalle_dialogo_documentos() -> rx.Component:
    """Documentos del cierre abierto (factura y asiento PDF) con descarga."""
    return rx.vstack(
        rx.text("Documentos del cierre", size="2", weight="medium"),
        rx.cond(
            CicloDetalleState.cierre_detalle_documentos.length() > 0,
            rx.foreach(
                CicloDetalleState.cierre_detalle_documentos,
                lambda documento: rx.hstack(
                    rx.icon("file-text", size=16),
                    rx.vstack(
                        rx.text(documento["nombre"], size="2", weight="medium"),
                        rx.text(
                            documento["tamanio"],
                            size="1",
                            color=rx.color("gray", 11),
                        ),
                        spacing="1",
                        align="start",
                    ),
                    rx.spacer(),
                    rx.button(
                        rx.cond(
                            CicloDetalleState.descargando_documento
                            == documento["document_hash"],
                            rx.spinner(size="1"),
                            rx.icon("download", size=16),
                        ),
                        "Descargar",
                        on_click=CicloDetalleState.descargar_documento(documento),
                        disabled=CicloDetalleState.descargando_documento != "",
                        variant="soft",
                        color_scheme="gray",
                        size="1",
                    ),
                    spacing="2",
                    align="center",
                    width="100%",
                    wrap="wrap",
                ),
            ),
            ciclo_detalle_sin_datos("Este cierre no tiene documentos."),
        ),
        spacing="2",
        width="100%",
        align="start",
    )


def ciclo_detalle_sin_datos(mensaje: str) -> rx.Component:
    """Card de "sin datos" de las tablas del hub."""
    return rx.card(
        rx.text(mensaje, size="2", color=rx.color("gray", 11)),
        width="100%",
    )


def ciclo_detalle_boton_actualizar(on_click, cargando) -> rx.Component:
    """Botón "Actualizar" de una pestaña, con spinner mientras recarga."""
    return rx.button(
        rx.cond(cargando, rx.spinner(size="1"), rx.icon("refresh-cw", size=16)),
        "Actualizar",
        on_click=on_click,
        disabled=cargando,
        variant="soft",
        color_scheme="gray",
        size="2",
    )


# --- Pestaña "Archivos" ------------------------------------------------------


def ciclo_detalle_tabla_archivos() -> rx.Component:
    """Tabla de documentos del ciclo, con descarga por fila."""
    return rx.box(
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    cabecera_ordenable(
                        "Nombre",
                        "nombre",
                        CicloDetalleState.documentos_sort_col,
                        CicloDetalleState.documentos_sort_dir,
                        CicloDetalleState.set_documentos_sort,
                    ),
                    cabecera_ordenable(
                        "Tipo",
                        "tipo",
                        CicloDetalleState.documentos_sort_col,
                        CicloDetalleState.documentos_sort_dir,
                        CicloDetalleState.set_documentos_sort,
                    ),
                    cabecera_ordenable(
                        "Tamaño",
                        "tamanio",
                        CicloDetalleState.documentos_sort_col,
                        CicloDetalleState.documentos_sort_dir,
                        CicloDetalleState.set_documentos_sort,
                    ),
                    cabecera_ordenable(
                        "Descripción",
                        "descripcion",
                        CicloDetalleState.documentos_sort_col,
                        CicloDetalleState.documentos_sort_dir,
                        CicloDetalleState.set_documentos_sort,
                    ),
                    cabecera_ordenable(
                        "Creado",
                        "creado",
                        CicloDetalleState.documentos_sort_col,
                        CicloDetalleState.documentos_sort_dir,
                        CicloDetalleState.set_documentos_sort,
                    ),
                    rx.table.column_header_cell(""),
                ),
            ),
            rx.table.body(
                rx.foreach(
                    CicloDetalleState.documentos_filas_pagina,
                    lambda documento: rx.table.row(
                        rx.table.row_header_cell(documento["nombre"]),
                        rx.table.cell(documento["tipo"]),
                        rx.table.cell(documento["tamanio"]),
                        rx.table.cell(documento["descripcion"]),
                        rx.table.cell(documento["creado"]),
                        rx.table.cell(
                            rx.button(
                                rx.cond(
                                    CicloDetalleState.descargando_documento
                                    == documento["document_hash"],
                                    rx.spinner(size="1"),
                                    rx.icon("download", size=14),
                                ),
                                "Descargar",
                                on_click=CicloDetalleState.descargar_documento(
                                    documento
                                ),
                                disabled=CicloDetalleState.descargando_documento
                                != "",
                                variant="soft",
                                size="1",
                            ),
                        ),
                    ),
                ),
            ),
            width="100%",
        ),
        width="100%",
        overflow_x="auto",
    )


def ciclo_detalle_upload_documento() -> rx.Component:
    """Zona de subida (drag & drop o selector) + descripción + botón."""
    return rx.card(
        rx.vstack(
            rx.text("Subir documento", size="2", weight="medium"),
            rx.upload(
                rx.vstack(
                    rx.icon("upload", size=24),
                    rx.text(
                        "Arrastrá el archivo o hacé click para elegirlo",
                        size="2",
                        weight="medium",
                    ),
                    rx.text(
                        "Se guarda atado a este ciclo",
                        size="1",
                        color=rx.color("gray", 11),
                    ),
                    spacing="1",
                    align="center",
                ),
                id=UPLOAD_DOCUMENTOS_ID,
                max_files=1,
                multiple=False,
                on_drop=CicloDetalleState.handle_upload(
                    rx.upload_files(upload_id=UPLOAD_DOCUMENTOS_ID)
                ),
                border=f"1px dashed {rx.color('gray', 7)}",
                border_radius="0.5em",
                padding="1.5em",
                width="100%",
                cursor="pointer",
            ),
            rx.cond(
                CicloDetalleState.subiendo_archivo != "",
                rx.text(
                    "Archivo: ",
                    rx.text(
                        CicloDetalleState.subiendo_archivo,
                        weight="bold",
                        as_="span",
                    ),
                    size="2",
                ),
                rx.text(
                    "Todavía no elegiste ningún archivo.",
                    size="2",
                    color=rx.color("gray", 11),
                ),
            ),
            rx.input(
                placeholder="Descripción (opcional)",
                value=CicloDetalleState.descripcion_documento,
                on_change=CicloDetalleState.set_descripcion_documento,
                width="100%",
            ),
            rx.button(
                rx.cond(
                    CicloDetalleState.subiendo,
                    rx.spinner(size="1"),
                    rx.icon("upload", size=16),
                ),
                "Subir documento",
                on_click=CicloDetalleState.subir_documento(
                    rx.upload_files(upload_id=UPLOAD_DOCUMENTOS_ID)
                ),
                disabled=CicloDetalleState.subiendo,
                size="2",
            ),
            spacing="3",
            width="100%",
            align="start",
        ),
        width="100%",
    )


def ciclo_detalle_tab_archivos() -> rx.Component:
    """Pestaña Archivos: subir, listar y descargar documentos del ciclo."""
    return rx.vstack(
        ciclo_detalle_upload_documento(),
        rx.hstack(
            rx.text("Documentos del ciclo", size="2", weight="medium"),
            rx.spacer(),
            ciclo_detalle_boton_actualizar(
                CicloDetalleState.cargar_documentos,
                CicloDetalleState.documentos_cargando,
            ),
            spacing="2",
            width="100%",
            align="center",
        ),
        rx.cond(
            CicloDetalleState.documentos_cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CicloDetalleState.documentos_filas.length() > 0,
                rx.vstack(
                    ciclo_detalle_tabla_archivos(),
                    paginacion_detalle(
                        CicloDetalleState.documentos_pagina,
                        CicloDetalleState.documentos_total_paginas,
                        CicloDetalleState.documentos_pagina_anterior,
                        CicloDetalleState.documentos_pagina_siguiente,
                    ),
                    spacing="3",
                    width="100%",
                ),
                ciclo_detalle_sin_datos("Este ciclo todavía no tiene documentos."),
            ),
        ),
        spacing="4",
        width="100%",
    )


# --- Pestaña "Exportación" ---------------------------------------------------


def ciclo_detalle_exportar_planillas() -> rx.Component:
    """Sección de la pestaña Cierres: botón de Excel por planilla del cierre."""
    return rx.card(
        rx.vstack(
            rx.text("Exportar planillas", size="2", weight="medium"),
            rx.text(
                "Genera el Excel de cada planilla del cierre por condición.",
                size="2",
                color=rx.color("gray", 11),
            ),
            rx.flex(
                rx.foreach(
                    CicloDetalleState.exportacion_opciones,
                    lambda opcion: rx.button(
                        rx.cond(
                            CicloDetalleState.exportando == opcion["tipo"],
                            rx.spinner(size="1"),
                            rx.icon("file-spreadsheet", size=16),
                        ),
                        opcion["label"],
                        on_click=CicloDetalleState.exportar(opcion["tipo"]),
                        disabled=CicloDetalleState.exportando != "",
                        variant="soft",
                        size="3",
                    ),
                ),
                wrap="wrap",
                spacing="3",
                width="100%",
            ),
            spacing="3",
            width="100%",
            align="start",
        ),
        width="100%",
    )


# --- Pestaña "Consumos" ------------------------------------------------------


def ciclo_detalle_tabla_consumos_resumen() -> rx.Component:
    """Consumos del ciclo consolidados por línea."""
    return rx.box(
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    cabecera_ordenable(
                        "Línea",
                        "nro_linea",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Código",
                        "cod_cobranza",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Cobranza",
                        "cobranza",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Condición",
                        "condicion",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Propietario",
                        "propietario",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Usuario",
                        "usuario",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Neto",
                        "neto",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Impuestos",
                        "impuestos",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                    cabecera_ordenable(
                        "Bruto",
                        "bruto",
                        CicloDetalleState.consumos_resumen_sort_col,
                        CicloDetalleState.consumos_resumen_sort_dir,
                        CicloDetalleState.set_sort_consumos_resumen,
                    ),
                ),
            ),
            rx.table.body(
                rx.foreach(
                    CicloDetalleState.consumos_filas_pagina,
                    lambda consumo: rx.table.row(
                        rx.table.row_header_cell(consumo["nro_linea"]),
                        rx.table.cell(consumo["cod_cobranza"]),
                        rx.table.cell(consumo["cobranza"]),
                        rx.table.cell(consumo["condicion"]),
                        rx.table.cell(consumo["propietario"]),
                        rx.table.cell(consumo["usuario"]),
                        rx.table.cell(consumo["neto"]),
                        rx.table.cell(consumo["impuestos"]),
                        rx.table.cell(consumo["bruto"]),
                    ),
                ),
            ),
            width="100%",
        ),
        width="100%",
        overflow_x="auto",
    )


def ciclo_detalle_tabla_consumos_detalle() -> rx.Component:
    """Consumos del ciclo desglosados por línea, plan y concepto."""
    return rx.box(
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    cabecera_ordenable(
                        "Línea",
                        "nro_linea",
                        CicloDetalleState.consumos_detalle_sort_col,
                        CicloDetalleState.consumos_detalle_sort_dir,
                        CicloDetalleState.set_sort_consumos_detalle,
                    ),
                    cabecera_ordenable(
                        "Plan",
                        "plan",
                        CicloDetalleState.consumos_detalle_sort_col,
                        CicloDetalleState.consumos_detalle_sort_dir,
                        CicloDetalleState.set_sort_consumos_detalle,
                    ),
                    cabecera_ordenable(
                        "Concepto",
                        "concepto",
                        CicloDetalleState.consumos_detalle_sort_col,
                        CicloDetalleState.consumos_detalle_sort_dir,
                        CicloDetalleState.set_sort_consumos_detalle,
                    ),
                    cabecera_ordenable(
                        "Neto",
                        "neto",
                        CicloDetalleState.consumos_detalle_sort_col,
                        CicloDetalleState.consumos_detalle_sort_dir,
                        CicloDetalleState.set_sort_consumos_detalle,
                    ),
                    cabecera_ordenable(
                        "Impuestos",
                        "impuestos",
                        CicloDetalleState.consumos_detalle_sort_col,
                        CicloDetalleState.consumos_detalle_sort_dir,
                        CicloDetalleState.set_sort_consumos_detalle,
                    ),
                    cabecera_ordenable(
                        "Bruto",
                        "bruto",
                        CicloDetalleState.consumos_detalle_sort_col,
                        CicloDetalleState.consumos_detalle_sort_dir,
                        CicloDetalleState.set_sort_consumos_detalle,
                    ),
                ),
            ),
            rx.table.body(
                rx.foreach(
                    CicloDetalleState.consumos_filas_pagina,
                    lambda consumo: rx.table.row(
                        rx.table.row_header_cell(consumo["nro_linea"]),
                        rx.table.cell(consumo["plan"]),
                        rx.table.cell(consumo["concepto"]),
                        rx.table.cell(consumo["neto"]),
                        rx.table.cell(consumo["impuestos"]),
                        rx.table.cell(consumo["bruto"]),
                    ),
                ),
            ),
            width="100%",
        ),
        width="100%",
        overflow_x="auto",
    )


def ciclo_detalle_tabla_consumos_cobranza() -> rx.Component:
    """Consumos del ciclo consolidados por cobranza: líneas, equipos (cuotas)
    y los importes de consumos y cuotas por separado."""
    return rx.box(
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    cabecera_ordenable(
                        "Código",
                        "cod_cobranza",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Cobranza",
                        "cobranza",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Líneas",
                        "lineas",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Equipos",
                        "equipos",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Consumos Neto",
                        "consumos_neto",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Consumos Imp.",
                        "consumos_impuestos",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Consumos Total",
                        "consumos_bruto",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Cuotas Neto",
                        "cuotas_neto",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Cuotas Imp.",
                        "cuotas_impuestos",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                    cabecera_ordenable(
                        "Cuotas Total",
                        "cuotas_bruto",
                        CicloDetalleState.consumos_cobranza_sort_col,
                        CicloDetalleState.consumos_cobranza_sort_dir,
                        CicloDetalleState.set_sort_consumos_cobranza,
                    ),
                ),
            ),
            rx.table.body(
                rx.foreach(
                    CicloDetalleState.consumos_filas_pagina,
                    lambda consumo: rx.table.row(
                        rx.table.row_header_cell(consumo["cod_cobranza"]),
                        rx.table.cell(consumo["cobranza"]),
                        rx.table.cell(consumo["lineas"]),
                        rx.table.cell(consumo["equipos"]),
                        rx.table.cell(consumo["consumos_neto"]),
                        rx.table.cell(consumo["consumos_impuestos"]),
                        rx.table.cell(consumo["consumos_bruto"]),
                        rx.table.cell(consumo["cuotas_neto"]),
                        rx.table.cell(consumo["cuotas_impuestos"]),
                        rx.table.cell(consumo["cuotas_bruto"]),
                    ),
                ),
            ),
            width="100%",
        ),
        width="100%",
        overflow_x="auto",
    )


def ciclo_detalle_vista_consumos() -> rx.Component:
    """Combo Por línea / Por concepto / Por cobranza de la pestaña Consumos."""
    return rx.segmented_control.root(
        rx.segmented_control.item(
            "Por línea", value=CONSUMOS_SUBVISTA_POR_LINEA
        ),
        rx.segmented_control.item(
            "Por concepto", value=CONSUMOS_SUBVISTA_POR_CONCEPTO
        ),
        rx.segmented_control.item(
            "Por cobranza", value=CONSUMOS_SUBVISTA_POR_COBRANZA
        ),
        value=CicloDetalleState.consumos_vista,
        on_change=CicloDetalleState.set_vista_consumos,
        size="2",
    )


def ciclo_detalle_filtro_cobranza_consumos() -> rx.Component:
    """Combo multi-selección de cobranza reutilizable (patrón de Equipos/Líneas)."""
    return multiselect_combo(
        resumen=CicloDetalleState.consumos_cobranza_filtro_resumen,
        opciones=CicloDetalleState.consumos_cobranza_filtro_opciones,
        busqueda=CicloDetalleState.consumos_cobranza_busqueda,
        seleccion=CicloDetalleState.consumos_filtro_cobranzas,
        on_busqueda=CicloDetalleState.set_consumos_cobranza_busqueda,
        on_toggle=CicloDetalleState.toggle_consumos_cobranza,
        on_limpiar=CicloDetalleState.limpiar_consumos_cobranzas,
        icon="wallet",
        placeholder="Buscar cobranza…",
        unidad="cobranzas",
    )


def ciclo_detalle_filtros_consumos() -> rx.Component:
    """Búsqueda de texto + selects por vista de la pestaña Consumos."""
    return rx.hstack(
        rx.input(
            placeholder="Buscar…",
            value=CicloDetalleState.consumos_busqueda,
            on_change=CicloDetalleState.set_consumos_busqueda,
            size="2",
            width="240px",
        ),
        rx.cond(
            CicloDetalleState.consumos_vista == CONSUMOS_SUBVISTA_POR_LINEA,
            rx.hstack(
                rx.box(
                    opciones_select(
                        CicloDetalleState.consumos_opciones_condicion,
                        CicloDetalleState.consumos_filtro_condicion,
                        CicloDetalleState.set_consumos_filtro_condicion,
                    ),
                    width="180px",
                ),
                ciclo_detalle_filtro_cobranza_consumos(),
                spacing="2",
            ),
            rx.cond(
                CicloDetalleState.consumos_vista == CONSUMOS_SUBVISTA_POR_CONCEPTO,
                rx.hstack(
                    rx.box(
                        opciones_select(
                            CicloDetalleState.consumos_opciones_plan,
                            CicloDetalleState.consumos_filtro_plan,
                            CicloDetalleState.set_consumos_filtro_plan,
                        ),
                        width="200px",
                    ),
                    rx.box(
                        opciones_select(
                            CicloDetalleState.consumos_opciones_concepto,
                            CicloDetalleState.consumos_filtro_concepto,
                            CicloDetalleState.set_consumos_filtro_concepto,
                        ),
                        width="220px",
                    ),
                    spacing="2",
                ),
                ciclo_detalle_filtro_cobranza_consumos(),
            ),
        ),
        spacing="2",
        width="100%",
        align="center",
        wrap="wrap",
    )


def ciclo_detalle_tab_consumos() -> rx.Component:
    """Pestaña Consumos: filtros, Excel y las tres vistas conmutables."""
    return rx.vstack(
        rx.hstack(
            ciclo_detalle_vista_consumos(),
            rx.spacer(),
            rx.button(
                rx.icon("file-spreadsheet", size=16),
                "Excel",
                on_click=CicloDetalleState.descargar_consumos_excel,
                variant="soft",
                size="2",
            ),
            ciclo_detalle_boton_actualizar(
                CicloDetalleState.cargar_consumos,
                CicloDetalleState.consumos_cargando,
            ),
            spacing="2",
            width="100%",
            align="center",
            wrap="wrap",
        ),
        ciclo_detalle_filtros_consumos(),
        rx.cond(
            CicloDetalleState.consumos_cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CicloDetalleState.consumos_filas_actuales.length() > 0,
                rx.vstack(
                    rx.cond(
                        CicloDetalleState.consumos_vista
                        == CONSUMOS_SUBVISTA_POR_CONCEPTO,
                        ciclo_detalle_tabla_consumos_detalle(),
                        rx.cond(
                            CicloDetalleState.consumos_vista
                            == CONSUMOS_SUBVISTA_POR_COBRANZA,
                            ciclo_detalle_tabla_consumos_cobranza(),
                            ciclo_detalle_tabla_consumos_resumen(),
                        ),
                    ),
                    paginacion_detalle(
                        CicloDetalleState.consumos_pagina,
                        CicloDetalleState.consumos_total_paginas,
                        CicloDetalleState.consumos_pagina_anterior,
                        CicloDetalleState.consumos_pagina_siguiente,
                    ),
                    spacing="3",
                    width="100%",
                ),
                ciclo_detalle_sin_datos("Este ciclo no tiene consumos cargados."),
            ),
        ),
        spacing="4",
        width="100%",
    )


# --- Pestaña "Importes" ------------------------------------------------------


def ciclo_detalle_card_importes(titulo: str, descripcion: str, filas) -> rx.Component:
    """Card de un desglose de importes: etiqueta a la izquierda y monto a la
    derecha (los montos ya vienen formateados desde el estado).
    """
    return rx.card(
        rx.vstack(
            rx.heading(titulo, size="4", as_="h3"),
            rx.text(descripcion, size="2", color=rx.color("gray", 11)),
            rx.foreach(
                filas,
                lambda fila: rx.hstack(
                    rx.text(
                        fila["label"],
                        size="2",
                        color=rx.color("gray", 11),
                    ),
                    rx.spacer(),
                    rx.text(fila["valor"], size="2", weight="medium"),
                    spacing="2",
                    align="center",
                    width="100%",
                ),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        width="100%",
    )


def ciclo_detalle_tab_importes() -> rx.Component:
    """Pestaña Importes: desglose de la factura y del asiento del ciclo."""
    return rx.vstack(
        rx.hstack(
            rx.text("Importes del ciclo", size="2", weight="medium"),
            rx.spacer(),
            ciclo_detalle_boton_actualizar(
                CicloDetalleState.cargar_importes,
                CicloDetalleState.importes_cargando,
            ),
            spacing="2",
            width="100%",
            align="center",
            wrap="wrap",
        ),
        rx.cond(
            CicloDetalleState.importes_cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CicloDetalleState.hay_importes,
                rx.grid(
                    ciclo_detalle_card_importes(
                        "Factura",
                        "Desglose de la factura de Claro del ciclo.",
                        CicloDetalleState.importes_factura_filas,
                    ),
                    ciclo_detalle_card_importes(
                        "Asiento",
                        "Desglose del asiento contable del ciclo.",
                        CicloDetalleState.importes_asiento_filas,
                    ),
                    columns=rx.breakpoints(initial="1", lg="2"),
                    spacing="4",
                    width="100%",
                    align="start",
                ),
                ciclo_detalle_sin_datos(
                    "Este ciclo no tiene importes para mostrar."
                ),
            ),
        ),
        spacing="4",
        width="100%",
    )


# --- Pestaña "Equipos y cuotas" ----------------------------------------------


def _href_equipo_cuota(cuota) -> rx.Var:
    """URL del equipo de una cuota (form→form) para abrir su formulario.

    Misma convención que la apertura de equipos desde el detalle de cobranza
    (``/equipos?equipo_id=<id>``): la página de Equipos lee ``?equipo_id=`` en
    su ``on_load`` y abre el diálogo de edición. ``use_json=False`` evita las
    comillas que ``to_string()`` agrega a los strings.
    """
    return "/equipos?equipo_id=" + cuota["equipo_id"].to_string(use_json=False)


def ciclo_detalle_tabla_cuotas() -> rx.Component:
    """Cuotas de los equipos del ciclo."""
    return rx.box(
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    cabecera_ordenable(
                        "Cuota",
                        "nro_cuota",
                        CicloDetalleState.cuotas_sort_col,
                        CicloDetalleState.cuotas_sort_dir,
                        CicloDetalleState.set_sort_cuotas,
                    ),
                    cabecera_ordenable(
                        "Ciclo",
                        "ciclo",
                        CicloDetalleState.cuotas_sort_col,
                        CicloDetalleState.cuotas_sort_dir,
                        CicloDetalleState.set_sort_cuotas,
                    ),
                    cabecera_ordenable(
                        "Equipo",
                        "descripcion",
                        CicloDetalleState.cuotas_sort_col,
                        CicloDetalleState.cuotas_sort_dir,
                        CicloDetalleState.set_sort_cuotas,
                    ),
                    cabecera_ordenable(
                        "Línea",
                        "nro_linea",
                        CicloDetalleState.cuotas_sort_col,
                        CicloDetalleState.cuotas_sort_dir,
                        CicloDetalleState.set_sort_cuotas,
                    ),
                    cabecera_ordenable(
                        "Condición",
                        "condicion",
                        CicloDetalleState.cuotas_sort_col,
                        CicloDetalleState.cuotas_sort_dir,
                        CicloDetalleState.set_sort_cuotas,
                    ),
                    cabecera_ordenable(
                        "Bruto",
                        "bruto",
                        CicloDetalleState.cuotas_sort_col,
                        CicloDetalleState.cuotas_sort_dir,
                        CicloDetalleState.set_sort_cuotas,
                    ),
                    rx.table.column_header_cell(""),
                ),
            ),
            rx.table.body(
                rx.foreach(
                    CicloDetalleState.cuotas_filas_pagina,
                    lambda cuota: rx.table.row(
                        rx.table.row_header_cell(cuota["nro_cuota"]),
                        rx.table.cell(cuota["ciclo"]),
                        rx.table.cell(cuota["equipo"]),
                        rx.table.cell(cuota["nro_linea"]),
                        rx.table.cell(cuota["condicion"]),
                        rx.table.cell(cuota["bruto"]),
                        rx.table.cell(
                            rx.cond(
                                cuota["equipo_id"],
                                rx.link(
                                    rx.button(
                                        rx.icon("external-link", size=14),
                                        "Abrir",
                                        size="1",
                                        variant="soft",
                                    ),
                                    href=_href_equipo_cuota(cuota),
                                    underline="none",
                                ),
                                rx.text("—", size="2", color=rx.color("gray", 11)),
                            ),
                        ),
                    ),
                ),
            ),
            width="100%",
        ),
        width="100%",
        overflow_x="auto",
    )


def ciclo_detalle_tab_cuotas() -> rx.Component:
    """Pestaña Equipos y cuotas: cuotas de equipos del ciclo."""
    return rx.vstack(
        rx.hstack(
            rx.text("Cuotas de equipos", size="2", weight="medium"),
            rx.spacer(),
            ciclo_detalle_boton_actualizar(
                CicloDetalleState.cargar_cuotas,
                CicloDetalleState.cuotas_cargando,
            ),
            spacing="2",
            width="100%",
            align="center",
        ),
        rx.cond(
            CicloDetalleState.cuotas_cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                CicloDetalleState.cuotas_filas.length() > 0,
                rx.vstack(
                    ciclo_detalle_tabla_cuotas(),
                    paginacion_detalle(
                        CicloDetalleState.cuotas_pagina,
                        CicloDetalleState.cuotas_total_paginas,
                        CicloDetalleState.cuotas_pagina_anterior,
                        CicloDetalleState.cuotas_pagina_siguiente,
                    ),
                    spacing="3",
                    width="100%",
                ),
                ciclo_detalle_sin_datos(
                    "Este ciclo no tiene cuotas de equipos."
                ),
            ),
        ),
        spacing="4",
        width="100%",
    )


def ciclo_detalle_tabs() -> rx.Component:
    """Pestañas del hub del ciclo (el encabezado queda fuera)."""
    return rx.tabs.root(
        rx.tabs.list(
            rx.tabs.trigger("Cierres", value=TAB_CIERRES),
            rx.tabs.trigger("Consumos", value=TAB_CONSUMOS),
            rx.tabs.trigger("Importes", value=TAB_IMPORTES),
            rx.tabs.trigger("Equipos y cuotas", value=TAB_CUOTAS),
            rx.tabs.trigger("Archivos del ciclo", value=TAB_ARCHIVOS),
        ),
        rx.tabs.content(ciclo_detalle_tab_cierres(), value=TAB_CIERRES),
        rx.tabs.content(ciclo_detalle_tab_consumos(), value=TAB_CONSUMOS),
        rx.tabs.content(ciclo_detalle_tab_importes(), value=TAB_IMPORTES),
        rx.tabs.content(ciclo_detalle_tab_cuotas(), value=TAB_CUOTAS),
        rx.tabs.content(ciclo_detalle_tab_archivos(), value=TAB_ARCHIVOS),
        default_value=TAB_CIERRES,
        width="100%",
    )


def ciclo_detalle_page() -> rx.Component:
    return shell(
        ciclo_detalle_encabezado(),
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
        ciclo_detalle_tabs(),
    )
