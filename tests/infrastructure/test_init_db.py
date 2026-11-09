"""Tests de init_db: la app crea el esquema con SQLAlchemy.

Verifica que create_all replica el esquema que antes vivía en
sql/create_tables.sql: tablas, enums y la extensión citext. Corre contra un
Postgres real (testcontainers).
"""

import pytest
from sqlalchemy import inspect, text
from testcontainers.community.postgres import PostgresContainer

from fact_claro_api.infrastructure.db import init_db


@pytest.fixture(scope="module")
def init_engine():
    """Un Postgres vacío sobre el que se corre init_db."""
    with PostgresContainer("postgres:16-alpine") as postgres:
        url = postgres.get_connection_url().replace(
            "postgresql+psycopg2://", "postgresql+psycopg://"
        )
        from sqlalchemy import create_engine

        engine = create_engine(url)
        yield engine
        engine.dispose()


def test_init_db_crea_todas_las_tablas(init_engine):
    init_db(init_engine)
    inspector = inspect(init_engine)
    tablas = set(inspector.get_table_names())
    assert {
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
    } <= tablas


def test_init_db_crea_extension_citext(init_engine):
    with init_engine.connect() as conn:
        existe = conn.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'citext'")
        ).scalar()
    assert existe == 1


def test_init_db_crea_enums(init_engine):
    inspector = inspect(init_engine)
    nombres = {e["name"] for e in inspector.get_enums()}
    assert {
        "enum_tipo_factura",
        "enum_tipo_plan",
        "enum_condiciones",
        "enum_tipo_concepto",
    } <= nombres


def test_init_db_es_idempotente(init_engine):
    init_db(init_engine)
    init_db(init_engine)
    inspector = inspect(init_engine)
    assert "ciclo" in inspector.get_table_names()


# Nota: el campo `active` y el índice parcial `idx_un_solo_ciclo_active` fueron
# eliminados de `ciclo`; el ciclo ahora se identifica por (anio, mes) y no
# existe un "ciclo activo" global.
