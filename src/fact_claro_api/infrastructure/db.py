"""Inicialización del esquema de base de datos.

La app crea el esquema con SQLAlchemy (`Base.metadata.create_all`) en lugar de
depender de los scripts de `docker-entrypoint-initdb.d`, que solo corren la
primera vez que se inicializa el volumen de Postgres. Esto permite levantar la
app contra una base ya existente (ej. con un backup restaurado) sin DDL manual.
"""

import logging

from sqlalchemy import Engine, text

from fact_claro_api.infrastructure.adapters.modelos_orm import Base

logger = logging.getLogger(__name__)


def init_db(engine: Engine) -> None:
    """Crea la extensión citext y las tablas si no existen (idempotente)."""
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS citext"))
        conn.commit()
    Base.metadata.create_all(engine)
    logger.info("Esquema de base de datos verificado (create_all)")
