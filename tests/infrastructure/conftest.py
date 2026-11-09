"""Fixtures de integración contra Postgres real (descartable, via testcontainers).

NUNCA apuntan a la base de desarrollo del usuario (.env / DATABASE_URL):
se levanta un contenedor Postgres nuevo, efímero, con el mismo esquema
(sql/create_tables.sql), y se destruye al final de la sesión de tests.
"""

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from testcontainers.community.postgres import PostgresContainer

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"

TABLAS_EN_ORDEN_DE_CREACION = [
    "ciclo",
    "factura",
    "concepto",
    "plan",
    "cobranza",
    "linea",
    "equipo",
    "cuota_equipo",
    "cargo_ciclo",
    "consumo_linea",
    "documento",
    "cierre",
    "planilla",
    "dataset",
    "usuario",
]


@pytest.fixture(scope="session")
def postgres_engine():
    with PostgresContainer("postgres:16-alpine") as postgres:
        url = postgres.get_connection_url().replace(
            "postgresql+psycopg2://", "postgresql+psycopg://"
        )
        engine = create_engine(url)
        ddl = (SQL_DIR / "create_tables.sql").read_text()
        with engine.begin() as conn:
            conn.execute(text(ddl))
        yield engine
        engine.dispose()


@pytest.fixture
def db_session(postgres_engine):
    """Sesión real por test. TRUNCATE ... CASCADE al final para que cada
    test arranque con las tablas vacías, sin recrear el contenedor."""
    session_factory = sessionmaker(bind=postgres_engine)
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        with postgres_engine.begin() as conn:
            tablas = ", ".join(TABLAS_EN_ORDEN_DE_CREACION)
            conn.execute(text(f"TRUNCATE TABLE {tablas} RESTART IDENTITY CASCADE"))
