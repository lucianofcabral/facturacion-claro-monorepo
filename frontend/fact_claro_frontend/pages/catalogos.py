"""Páginas de catálogos.

Conceptos ya tiene su listado real, filtro y edición/borrado (slices 3b-1 y
3b-2); planes, cobranzas y líneas siguen como placeholders hasta sus slices.
"""

import reflex as rx

from ..components.layout import section_page, shell
from ..state import (
    TIPO_CONCEPTO_OPCIONES,
    TIPO_VACIO,
    ConceptosState,
)


def conceptos_tabla() -> rx.Component:
    """Tabla de conceptos con acciones de editar/borrar por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                rx.table.column_header_cell("id_concepto"),
                rx.table.column_header_cell("Concepto"),
                rx.table.column_header_cell("Tipo"),
                rx.table.column_header_cell("Extra factura"),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                ConceptosState.conceptos_filtrados,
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
                        rx.hstack(
                            rx.button(
                                rx.icon("pencil", size=14),
                                "Editar",
                                size="1",
                                variant="soft",
                                on_click=ConceptosState.abrir_edicion(concepto),
                            ),
                            rx.button(
                                rx.icon("trash-2", size=14),
                                "Borrar",
                                size="1",
                                variant="soft",
                                color_scheme="red",
                                on_click=ConceptosState.abrir_confirmacion(
                                    concepto["id_concepto"]
                                ),
                            ),
                            spacing="2",
                        )
                    ),
                ),
            ),
        ),
        width="100%",
    )


def conceptos_filtro() -> rx.Component:
    return rx.checkbox(
        "Sólo Extra Factura",
        checked=ConceptosState.solo_extra_factura,
        on_change=ConceptosState.set_solo_extra_factura,
        size="2",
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
                    rx.select.root(
                        rx.select.trigger(placeholder="—", width="100%"),
                        rx.select.content(
                            rx.select.group(
                                rx.select.item("—", value=TIPO_VACIO),
                                *[
                                    rx.select.item(tipo, value=tipo)
                                    for tipo in TIPO_CONCEPTO_OPCIONES
                                ],
                            ),
                            position="popper",
                        ),
                        value=ConceptosState.edit_tipo,
                        on_change=ConceptosState.set_edit_tipo,
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.hstack(
                    rx.text("Extra factura", size="2", weight="medium"),
                    rx.spacer(),
                    rx.switch(
                        checked=ConceptosState.edit_extra,
                        on_change=ConceptosState.set_edit_extra,
                    ),
                    width="100%",
                    align="center",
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


def conceptos_dialogo_borrado() -> rx.Component:
    """Confirmación de borrado (muestra el ``id_concepto`` afectado)."""
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title("Borrar concepto"),
            rx.alert_dialog.description(
                rx.text(
                    "¿Borrar el concepto ",
                    rx.text(
                        ConceptosState.borrar_id_concepto,
                        weight="bold",
                        as_="span",
                    ),
                    "? Esta acción no se puede deshacer.",
                )
            ),
            rx.flex(
                rx.alert_dialog.cancel(
                    rx.button("Cancelar", variant="soft", color_scheme="gray")
                ),
                rx.alert_dialog.action(
                    rx.button(
                        rx.cond(
                            ConceptosState.borrando,
                            rx.spinner(size="1"),
                            rx.text("Borrar"),
                        ),
                        color_scheme="red",
                        on_click=ConceptosState.borrar(
                            ConceptosState.borrar_id_concepto
                        ),
                        disabled=ConceptosState.borrando,
                    )
                ),
                spacing="3",
                justify="end",
                width="100%",
                margin_top="1em",
            ),
            max_width="30em",
        ),
        open=ConceptosState.confirmando_borrado,
        on_open_change=ConceptosState.set_confirmando_borrado,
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
        conceptos_dialogo_edicion(),
        conceptos_dialogo_borrado(),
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
        rx.hstack(conceptos_filtro(), width="100%", justify="start"),
        rx.cond(
            ConceptosState.cargando,
            rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
            rx.cond(
                ConceptosState.conceptos_filtrados.length() > 0,
                conceptos_tabla(),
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


def planes_page() -> rx.Component:
    return section_page(
        "Planes",
        "Catálogo de planes de telefonía.",
    )


def cobranzas_page() -> rx.Component:
    return section_page(
        "Cobranzas",
        "Catálogo de cobranzas y medios de pago.",
    )


def lineas_page() -> rx.Component:
    return section_page(
        "Líneas",
        "Catálogo de líneas telefónicas.",
    )
