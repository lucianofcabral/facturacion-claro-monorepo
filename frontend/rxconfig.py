"""Configuración de la app Reflex.

La URL de la API no se configura acá: se lee de la variable de entorno
``API_URL`` en ``fact_claro_frontend/config.py`` (default local).

Nota: el scaffold de `reflex init` incluía ``TailwindV4Plugin``, pero el
``reflex.lock`` generado no instala `@tailwindcss/postcss` y el build de
producción falla al cargar el PostCSS config. Como la UI usa Radix Themes,
el plugin se deja fuera.
"""

import reflex as rx

config = rx.Config(
    app_name="fact_claro_frontend",
    plugins=[
        rx.plugins.SitemapPlugin(),
        # Tema global de Radix: tema claro con acento azul.
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(appearance="light", accent_color="blue"),
        ),
    ],
)
