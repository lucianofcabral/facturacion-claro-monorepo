"""Página de importación de un ciclo desde un CSV comprimido (.gz)."""

import reflex as rx

from ..state import ImportarState

UPLOAD_ID = "importar_ciclo"


def importar_dropzone() -> rx.Component:
    """Zona de arrastrar/soltar (o click) para un único archivo .gz."""
    return rx.upload(
        rx.vstack(
            rx.icon("upload", size=28),
            rx.text(
                "Arrastrá el archivo .gz o hacé click para elegirlo",
                size="3",
                weight="medium",
            ),
            rx.text(
                "CSV comprimido (.gz) con las facturas del ciclo",
                size="1",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            align="center",
        ),
        id=UPLOAD_ID,
        accept={
            "application/gzip": [".gz"],
            "application/x-gzip": [".gz"],
            "application/octet-stream": [".gz"],
        },
        max_files=1,
        multiple=False,
        on_drop=ImportarState.handle_upload(rx.upload_files(upload_id=UPLOAD_ID)),
        border=f"1px dashed {rx.color('gray', 7)}",
        border_radius="0.5em",
        padding="2.5em",
        width="100%",
        cursor="pointer",
    )


def importar_opciones() -> rx.Component:
    """Nombre del archivo elegido + checkbox de reemplazo (sólo admin)."""
    return rx.vstack(
        rx.cond(
            ImportarState.archivo_nombre != "",
            rx.text(
                "Archivo: ",
                rx.text(
                    ImportarState.archivo_nombre,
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
        rx.cond(
            ImportarState.es_admin,
            rx.checkbox(
                "Forzar reemplazo (borra los datos del ciclo)",
                checked=ImportarState.forzar,
                on_change=ImportarState.set_forzar,
                size="2",
            ),
            rx.text(
                "Sólo un administrador puede forzar el reemplazo de un ciclo "
                "que ya tiene datos.",
                size="1",
                color=rx.color("gray", 11),
            ),
        ),
        spacing="2",
        width="100%",
        align="start",
    )


def importar_resultado() -> rx.Component:
    """Tarjeta con el resumen devuelto por la importación."""
    return rx.card(
        rx.vstack(
            rx.heading("Resultado de la importación", size="4", as_="h2"),
            rx.vstack(
                rx.foreach(
                    ImportarState.resultado_items,
                    lambda item: rx.hstack(
                        rx.text(
                            item["label"],
                            size="2",
                            weight="medium",
                            width="9em",
                        ),
                        rx.text(item["valor"], size="2"),
                        spacing="2",
                        align="center",
                        width="100%",
                    ),
                ),
                spacing="1",
                width="100%",
                align="start",
            ),
            spacing="3",
            width="100%",
            align="start",
        ),
        width="100%",
    )


def importar_dialog() -> rx.Component:
    """Diálogo de importación de un ciclo, abierto desde Inicio."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Importar ciclo"),
            rx.vstack(
                rx.text(
                    "Subí el CSV comprimido (.gz) de un ciclo para cargar sus "
                    "facturas, líneas y consumos.",
                    size="2",
                    color=rx.color("gray", 11),
                ),
                importar_dropzone(),
                importar_opciones(),
                rx.button(
                    rx.cond(
                        ImportarState.importando,
                        rx.spinner(size="1"),
                        rx.icon("upload", size=16),
                    ),
                    "Importar",
                    on_click=ImportarState.importar(
                        rx.upload_files(upload_id=UPLOAD_ID)
                    ),
                    disabled=ImportarState.importando,
                    size="3",
                ),
                rx.cond(
                    ImportarState.error != "",
                    rx.text(
                        ImportarState.error,
                        size="2",
                        color=rx.color("red", 11),
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    ImportarState.resultado_items.length() > 0,
                    importar_resultado(),
                    rx.fragment(),
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button("Cerrar", variant="soft", color_scheme="gray")
                    ),
                    justify="end",
                    width="100%",
                ),
                spacing="4",
                width="100%",
                align="start",
            ),
        ),
        open=ImportarState.importar_abierto,
        on_open_change=ImportarState.set_importar_abierto,
    )
