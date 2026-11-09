"""Entorno mínimo para toda la suite.

Los tests de UI importan paquetes que llegan a `fact_claro_api.infrastructure.config`
(Settings) de forma transitiva, y ese módulo ahora falla rápido si faltan las
variables requeridas. Fijamos valores mínimos dummy (nadie conecta con ellos:
la integración usa testcontainers) para que la suite no dependa del .env del
desarrollador ni de un APP_ENV en particular.
"""

import os

os.environ.setdefault("DATABASE_USER", "test")
os.environ.setdefault("DATABASE_PASSWORD", "test")
os.environ.setdefault("DATABASE_HOST", "localhost")
os.environ.setdefault("DATABASE_PORT", "5432")
os.environ.setdefault("DATABASE_SCHEMA", "fact_claro")
os.environ.setdefault("APP_ENV", "test")
