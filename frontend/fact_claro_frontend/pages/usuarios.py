"""Página de gestión de usuarios (solo admin).

Lista los usuarios, permite crear uno nuevo y cambiar la contraseña de
cualquiera. El contenido solo se renderiza para administradores; el resto ve
un aviso. El backend además exige rol admin en cada endpoint.
"""

import reflex as rx

from ..components.layout import shell
from ..components.tablas import cabecera_ordenable
from ..state import UsuariosState


def role_select() -> rx.Component:
    """Select de rol para el alta de usuario (user / admin)."""
    return rx.select.root(
        rx.select.trigger(placeholder="Rol", width="100%"),
        rx.select.content(
            rx.select.group(
                rx.select.item("Usuario", value="user"),
                rx.select.item("Administrador", value="admin"),
            ),
            position="popper",
        ),
        value=UsuariosState.nuevo_role,
        on_change=UsuariosState.set_nuevo_role,
    )


def usuarios_tabla() -> rx.Component:
    """Tabla de usuarios con la acción de cambiar contraseña por fila."""
    return rx.table.root(
        rx.table.header(
            rx.table.row(
                cabecera_ordenable(
                    "Usuario",
                    "username",
                    UsuariosState.sort_col,
                    UsuariosState.sort_dir,
                    UsuariosState.set_sort,
                ),
                cabecera_ordenable(
                    "Rol",
                    "role",
                    UsuariosState.sort_col,
                    UsuariosState.sort_dir,
                    UsuariosState.set_sort,
                ),
                cabecera_ordenable(
                    "Estado",
                    "active",
                    UsuariosState.sort_col,
                    UsuariosState.sort_dir,
                    UsuariosState.set_sort,
                ),
                rx.table.column_header_cell("Acciones"),
            ),
        ),
        rx.table.body(
            rx.foreach(
                UsuariosState.usuarios_ordenados,
                lambda usuario: rx.table.row(
                    rx.table.row_header_cell(usuario["username"]),
                    rx.table.cell(
                        rx.cond(
                            usuario["role"] == "admin",
                            rx.badge(
                                "Administrador", color_scheme="purple", variant="soft"
                            ),
                            rx.badge("Usuario", color_scheme="gray", variant="soft"),
                        )
                    ),
                    rx.table.cell(
                        rx.cond(
                            usuario["active"],
                            rx.badge("Activo", color_scheme="green", variant="soft"),
                            rx.badge("Inactivo", color_scheme="gray", variant="soft"),
                        )
                    ),
                    rx.table.cell(
                        rx.button(
                            rx.icon("key", size=14),
                            "Cambiar contraseña",
                            size="1",
                            variant="soft",
                            on_click=UsuariosState.abrir_password(usuario),
                        ),
                    ),
                ),
            ),
        ),
        width="100%",
    )


def usuarios_dialogo_nuevo() -> rx.Component:
    """Diálogo de alta de usuario (POST /usuarios)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Nuevo usuario"),
            rx.vstack(
                rx.vstack(
                    rx.text("Usuario", size="2", weight="medium"),
                    rx.input(
                        value=UsuariosState.nuevo_username,
                        on_change=UsuariosState.set_nuevo_username,
                        placeholder="Nombre de usuario (mín. 3 caracteres)",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Contraseña", size="2", weight="medium"),
                    rx.input(
                        value=UsuariosState.nuevo_password,
                        on_change=UsuariosState.set_nuevo_password,
                        type="password",
                        placeholder="Mín. 8: mayúscula, minúscula, número y símbolo",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.vstack(
                    rx.text("Rol", size="2", weight="medium"),
                    role_select(),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.cond(
                    UsuariosState.nuevo_error != "",
                    rx.text(
                        UsuariosState.nuevo_error,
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
                            UsuariosState.nuevo_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=UsuariosState.guardar_nuevo,
                        disabled=UsuariosState.nuevo_guardando,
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
        open=UsuariosState.nuevo_abierto,
        on_open_change=UsuariosState.set_nuevo_abierto,
    )


def usuarios_dialogo_password() -> rx.Component:
    """Diálogo de cambio de contraseña (PUT /usuarios/{id}/password)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Cambiar contraseña"),
            rx.vstack(
                rx.text(
                    "Usuario: ",
                    rx.text(
                        UsuariosState.password_username,
                        weight="bold",
                        as_="span",
                    ),
                    size="2",
                ),
                rx.vstack(
                    rx.text("Nueva contraseña", size="2", weight="medium"),
                    rx.input(
                        value=UsuariosState.password_nueva,
                        on_change=UsuariosState.set_password_nueva,
                        type="password",
                        placeholder="Mín. 8: mayúscula, minúscula, número y símbolo",
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                    align="start",
                ),
                rx.cond(
                    UsuariosState.password_error != "",
                    rx.text(
                        UsuariosState.password_error,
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
                            UsuariosState.password_guardando,
                            rx.spinner(size="1"),
                            rx.text("Guardar"),
                        ),
                        on_click=UsuariosState.guardar_password,
                        disabled=UsuariosState.password_guardando,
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
        open=UsuariosState.cambiando_password,
        on_open_change=UsuariosState.set_cambiando_password,
    )


def usuarios_page() -> rx.Component:
    return shell(
        rx.vstack(
            rx.heading("Usuarios", size="7", as_="h1"),
            rx.text(
                "Gestión de usuarios del sistema.",
                size="3",
                color=rx.color("gray", 11),
            ),
            spacing="2",
            width="100%",
            align="start",
        ),
        usuarios_dialogo_nuevo(),
        usuarios_dialogo_password(),
        rx.cond(
            UsuariosState.es_admin,
            rx.fragment(
                rx.cond(
                    UsuariosState.error != "",
                    rx.text(
                        UsuariosState.error,
                        size="2",
                        color=rx.color("red", 11),
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.hstack(
                    rx.spacer(),
                    rx.button(
                        rx.icon("plus", size=16),
                        "Nuevo usuario",
                        size="2",
                        on_click=UsuariosState.abrir_nuevo,
                    ),
                    width="100%",
                    align="center",
                ),
                rx.cond(
                    UsuariosState.cargando,
                    rx.center(rx.spinner(size="3"), width="100%", padding="2em"),
                    rx.cond(
                        UsuariosState.usuarios.length() > 0,
                        usuarios_tabla(),
                        rx.card(
                            rx.text(
                                "No hay usuarios para mostrar.",
                                size="2",
                                color=rx.color("gray", 11),
                            ),
                            width="100%",
                        ),
                    ),
                ),
            ),
            rx.card(
                rx.text(
                    "Solo un administrador puede gestionar usuarios.",
                    size="2",
                    color=rx.color("gray", 11),
                ),
                width="100%",
            ),
        ),
    )
