"""Layout compartido: sidebar/navbar de navegación + área de contenido.

Las páginas privadas se envuelven con ``shell()``; la página de login no lo usa.
"""

import reflex as rx

from ..state import AuthState


def nav_link(label: str, icon: str, href: str) -> rx.Component:
    return rx.link(
        rx.hstack(
            rx.icon(icon, size=18),
            rx.text(label, size="3"),
            width="100%",
            padding_x="0.5rem",
            padding_y="0.5rem",
            align="center",
            spacing="3",
            border_radius="0.5em",
            style={
                "_hover": {
                    "bg": rx.color("accent", 4),
                    "color": rx.color("accent", 11),
                }
            },
        ),
        href=href,
        underline="none",
        weight="medium",
        width="100%",
    )


def nav_section(label: str) -> rx.Component:
    return rx.text(
        label,
        size="1",
        weight="bold",
        color=rx.color("gray", 11),
        padding_x="0.5rem",
        padding_top="0.75rem",
        text_transform="uppercase",
    )


def nav_items() -> rx.Component:
    """Navegación principal (compartida por sidebar y drawer móvil)."""
    return rx.vstack(
        nav_link("Inicio", "house", "/"),
        nav_section("Catálogos"),
        nav_link("Conceptos", "tag", "/catalogos/conceptos"),
        nav_link("Planes", "package", "/catalogos/planes"),
        nav_link("Cobranzas", "wallet", "/catalogos/cobranzas"),
        nav_link("Líneas", "smartphone", "/catalogos/lineas"),
        nav_link("Equipos", "hard-drive", "/equipos"),
        nav_section("Operación"),
        nav_link("Ciclos", "calendar", "/ciclos"),
        nav_link("Asociar consumos", "link", "/asociar"),
        nav_link("Resumen por línea", "chart-column", "/resumen"),
        nav_link("Importar", "upload", "/importar"),
        rx.cond(
            AuthState.es_admin,
            rx.fragment(
                nav_section("Administración"),
                nav_link("Usuarios", "users", "/usuarios"),
            ),
            rx.fragment(),
        ),
        spacing="1",
        width="100%",
        align="start",
    )


def logout_button() -> rx.Component:
    return rx.button(
        rx.icon("log-out", size=16),
        "Logout",
        on_click=AuthState.logout,
        variant="soft",
        color_scheme="gray",
        width="100%",
    )


def user_box() -> rx.Component:
    return rx.vstack(
        rx.text(AuthState.current_username, size="2", weight="bold"),
        rx.text(AuthState.current_role, size="1", color=rx.color("gray", 11)),
        spacing="0",
        align="start",
        width="100%",
    )


def sidebar() -> rx.Component:
    return rx.desktop_only(
        rx.vstack(
            rx.vstack(
                rx.hstack(
                    rx.icon("calculator", size=22),
                    rx.heading("Fact Claro", size="5", weight="bold"),
                    align="center",
                    spacing="2",
                ),
                rx.text("Facturación", size="1", color=rx.color("gray", 11)),
                spacing="0",
                align="start",
                width="100%",
                padding_x="0.5rem",
            ),
            rx.separator(width="100%"),
            nav_items(),
            rx.spacer(),
            rx.separator(width="100%"),
            user_box(),
            logout_button(),
            spacing="4",
            padding="1em",
            align="start",
            width="16em",
            height="100vh",
            position="sticky",
            top="0",
            bg=rx.color("gray", 2),
            border_right=f"1px solid {rx.color('gray', 5)}",
        ),
    )


def mobile_navbar() -> rx.Component:
    return rx.mobile_and_tablet(
        rx.hstack(
            rx.drawer.root(
                rx.drawer.trigger(
                    rx.icon_button(
                        rx.icon("align-justify"),
                        variant="soft",
                        color_scheme="gray",
                    )
                ),
                rx.drawer.overlay(z_index="5"),
                rx.drawer.portal(
                    rx.drawer.content(
                        rx.vstack(
                            rx.hstack(
                                rx.heading("Fact Claro", size="5"),
                                rx.spacer(),
                                rx.drawer.close(
                                    rx.icon_button(
                                        rx.icon("x"),
                                        variant="soft",
                                        color_scheme="gray",
                                    )
                                ),
                                width="100%",
                                align="center",
                            ),
                            rx.separator(width="100%"),
                            nav_items(),
                            rx.spacer(),
                            rx.separator(width="100%"),
                            user_box(),
                            logout_button(),
                            height="100%",
                            spacing="4",
                            align="start",
                        ),
                        top="auto",
                        right="auto",
                        height="100%",
                        width="20em",
                        padding="1.5em",
                        bg=rx.color("gray", 2),
                    ),
                ),
                direction="left",
            ),
            rx.heading("Fact Claro", size="4"),
            rx.spacer(),
            rx.icon_button(
                rx.icon("log-out", size=18),
                on_click=AuthState.logout,
                variant="soft",
                color_scheme="gray",
                aria_label="Logout",
            ),
            width="100%",
            padding="1em",
            align="center",
            bg=rx.color("gray", 2),
            border_bottom=f"1px solid {rx.color('gray', 5)}",
        ),
    )


def shell(*content: rx.Component) -> rx.Component:
    """Envuelve el contenido de una página privada con navegación y logout."""
    return rx.flex(
        sidebar(),
        rx.flex(
            mobile_navbar(),
            rx.box(
                rx.vstack(*content, spacing="6", width="100%", align="start"),
                width="100%",
                flex="1",
                padding_x="2em",
                padding_y="2em",
            ),
            direction="column",
            width="100%",
            min_height="100vh",
        ),
        direction="row",
        width="100%",
        min_height="100vh",
        bg=rx.color("gray", 1),
    )


def section_page(title: str, description: str = "") -> rx.Component:
    """Página placeholder estándar: título + descripción, dentro del layout."""
    return shell(
        rx.heading(title, size="7", as_="h1"),
        rx.cond(
            description != "",
            rx.text(description, size="3", color=rx.color("gray", 11)),
            rx.fragment(),
        ),
        rx.card(
            rx.text(
                "Sección en construcción (Fase 3b/3c).",
                size="2",
                color=rx.color("gray", 11),
            ),
            width="100%",
        ),
    )
