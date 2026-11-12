"""Página de inicio (post-login)."""

import reflex as rx

from ..components.layout import shell
from ..state import AuthState


def home_page() -> rx.Component:
    return shell(
        rx.heading("Inicio", size="7", as_="h1"),
        rx.card(
            rx.vstack(
                rx.text(
                    "Bienvenido/a, ",
                    rx.text(AuthState.current_username, weight="bold", as_="span"),
                    size="4",
                ),
                rx.text(
                    "Rol: ",
                    rx.text(AuthState.current_role, weight="bold", as_="span"),
                    size="2",
                    color=rx.color("gray", 11),
                ),
                spacing="2",
                align="start",
                width="100%",
            ),
            width="100%",
        ),
        rx.card(
            rx.vstack(
                rx.heading("Fase 3a", size="4", as_="h2"),
                rx.text(
                    "Esqueleto del frontend: login con JWT, layout y navegación. "
                    "Las pantallas de catálogos, ciclos y resumen por línea llegan "
                    "en las fases 3b/3c.",
                    size="2",
                    color=rx.color("gray", 11),
                ),
                spacing="2",
                align="start",
                width="100%",
            ),
            width="100%",
        ),
    )
