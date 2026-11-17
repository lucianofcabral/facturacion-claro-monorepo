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
    # El backend HTTP (FastAPI de la API) vive en el 8000, así que el backend
    # interno de Reflex (estado/websocket) usa el 8001 de forma explícita para
    # no depender del fallback de puerto (que dejaba al frontend apuntando al
    # 8000 y rompía el websocket).
    backend_port=8001,
    plugins=[
        rx.plugins.SitemapPlugin(),
        # Tema global de Radix: tema claro con acento azul.
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(appearance="dark", accent_color="blue"),
        ),
    ],
)
