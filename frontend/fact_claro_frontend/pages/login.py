"""Página de login: autentica contra la API y guarda el JWT."""

import reflex as rx

from ..state import AuthState


def login_page() -> rx.Component:
    """Formulario de login sin layout: solo se ve el formulario centrado."""
    return rx.center(
        rx.card(
            rx.vstack(
                rx.vstack(
                    rx.hstack(
                        rx.icon("calculator", size=24),
                        rx.heading("Fact Claro", size="6", weight="bold"),
                        align="center",
                        spacing="2",
                    ),
                    rx.text(
                        "Ingresá con tu usuario para administrar la facturación.",
                        size="2",
                        color=rx.color("gray", 11),
                        text_align="center",
                    ),
                    spacing="2",
                    align="center",
                    width="100%",
                ),
                rx.form(
                    rx.vstack(
                        rx.vstack(
                            rx.text("Usuario", size="2", weight="medium"),
                            rx.input(
                                placeholder="usuario",
                                name="username",
                                size="3",
                                width="100%",
                                required=True,
                                auto_complete="username",
                            ),
                            spacing="1",
                            width="100%",
                            align="start",
                        ),
                        rx.vstack(
                            rx.text("Contraseña", size="2", weight="medium"),
                            rx.input(
                                placeholder="contraseña",
                                name="password",
                                type="password",
                                size="3",
                                width="100%",
                                required=True,
                                auto_complete="current-password",
                            ),
                            spacing="1",
                            width="100%",
                            align="start",
                        ),
                        rx.cond(
                            AuthState.error != "",
                            rx.text(
                                AuthState.error,
                                size="2",
                                color=rx.color("red", 11),
                                width="100%",
                            ),
                            rx.fragment(),
                        ),
                        rx.button(
                            rx.cond(
                                AuthState.loading,
                                rx.spinner(size="1"),
                                rx.text("Ingresar"),
                            ),
                            type="submit",
                            size="3",
                            width="100%",
                            disabled=AuthState.loading,
                        ),
                        spacing="4",
                        width="100%",
                        align="start",
                    ),
                    on_submit=AuthState.login,
                    reset_on_submit=False,
                    width="100%",
                ),
                spacing="6",
                width="100%",
            ),
            size="4",
            max_width="26em",
            width="100%",
        ),
        width="100%",
        min_height="100vh",
        bg=rx.color("gray", 1),
        padding="1em",
    )
