"""Tests de la validación de Settings (fail fast en el arranque).

Importan src/infrastructure/config.py aislado del .env real: cada test
controla `os.environ` y neutraliza `dotenv.load_dotenv` antes de reimportar
el módulo, para que el resultado sea determinista en cualquier entorno.
"""

import importlib
import sys
from types import ModuleType

import dotenv
import pytest

REQUIRED_DB_PIECES = (
    "DATABASE_USER",
    "DATABASE_PASSWORD",
    "DATABASE_HOST",
    "DATABASE_PORT",
    "DATABASE_SCHEMA",
)

ENV_MINIMO = {
    "DATABASE_USER": "usuario",
    "DATABASE_PASSWORD": "clave",
    "DATABASE_HOST": "localhost",
    "DATABASE_PORT": "5432",
    "DATABASE_SCHEMA": "fact_claro",
    "APP_ENV": "test",
}


def _reimportar_config(monkeypatch) -> ModuleType:
    """Importa config.py con load_dotenv neutralizado y módulo fresco."""
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    sys.modules.pop("fact_claro_api.infrastructure.config", None)
    importlib.invalidate_caches()
    return importlib.import_module("fact_claro_api.infrastructure.config")


def _setenv_minimo(monkeypatch) -> None:
    for var, valor in ENV_MINIMO.items():
        monkeypatch.setenv(var, valor)


def test_validate_settings_devuelve_vacio_con_config_completa(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    assert config.validate_settings() == []


def test_validate_settings_detecta_piezas_db_faltantes(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = {"APP_ENV": "prod"}
    faltantes = config.validate_settings(env)
    assert set(faltantes) == set(REQUIRED_DB_PIECES) | {"JWT_SECRET", "CORS_ORIGINS"}


def test_validate_settings_database_url_reemplaza_las_piezas(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = {
        "DATABASE_URL": "postgresql+psycopg://u:p@db:5432/fact_claro",
        "APP_ENV": "prod",
        "JWT_SECRET": "un-secreto-real-y-largo",
        "CORS_ORIGINS": "http://localhost:3000",
    }
    assert config.validate_settings(env) == []


def test_validate_settings_exige_app_env(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = dict(ENV_MINIMO)
    env["APP_ENV"] = ""
    assert config.validate_settings(env) == ["APP_ENV"]


def test_import_falla_fast_sin_app_env(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.delenv("APP_ENV", raising=False)
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    assert "APP_ENV" in str(exc_info.value)


def test_import_falla_fast_sin_piezas_db(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    for var in REQUIRED_DB_PIECES:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    for var in ("DATABASE_USER", "DATABASE_PASSWORD", "DATABASE_HOST"):
        assert var in str(exc_info.value)


def test_validate_settings_pide_jwt_secret_en_prod(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = dict(ENV_MINIMO)
    env["APP_ENV"] = "prod"
    env["JWT_SECRET"] = ""
    assert "JWT_SECRET" in config.validate_settings(env)


def test_validate_settings_rechaza_jwt_secret_placeholder_en_prod(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = dict(ENV_MINIMO)
    env["APP_ENV"] = "prod"
    env["JWT_SECRET"] = "dev-secret-cambialo-en-produccion"
    assert "JWT_SECRET" in config.validate_settings(env)


def test_validate_settings_permite_jwt_secret_real_en_prod(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = dict(ENV_MINIMO)
    env["APP_ENV"] = "prod"
    env["JWT_SECRET"] = "un-secreto-real-y-largo"
    env["CORS_ORIGINS"] = "http://localhost:3000"
    assert config.validate_settings(env) == []


def test_import_falla_fast_con_jwt_secret_placeholder_en_prod(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("JWT_SECRET", "dev-secret-cambialo-en-produccion")
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    assert "JWT_SECRET" in str(exc_info.value)


def test_import_ok_y_engine_disponible(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    assert config.Settings.engine.url
    assert config.Settings.session_factory
    assert config.Settings.database_schema == "fact_claro"


def test_settings_parsea_cors_origins(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000, http://otro:8000")
    config = _reimportar_config(monkeypatch)
    assert config.Settings.cors_origins == [
        "http://localhost:3000",
        "http://otro:8000",
    ]


def test_settings_cors_origins_default_acotado_sin_variable(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    config = _reimportar_config(monkeypatch)
    assert "*" not in config.Settings.cors_origins


def test_validate_settings_pide_cors_origins_en_prod(monkeypatch):
    _setenv_minimo(monkeypatch)
    config = _reimportar_config(monkeypatch)
    env = dict(ENV_MINIMO)
    env["APP_ENV"] = "prod"
    env["JWT_SECRET"] = "un-secreto-real-y-largo"
    assert "CORS_ORIGINS" in config.validate_settings(env)


def test_engine_usa_piezas_y_no_database_url(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://usuario:clave@db-ejemplo:5433/fact_claro"
    )
    config = _reimportar_config(monkeypatch)
    assert config.Settings.engine.url.render_as_string(hide_password=False) == (
        "postgresql+psycopg://usuario:clave@localhost:5432/fact_claro"
    )


def test_database_url_sola_no_alcanza_para_el_engine(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://usuario:clave@db-ejemplo:5433/fact_claro"
    )
    monkeypatch.setenv("APP_ENV", "test")
    for var in REQUIRED_DB_PIECES:
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    assert "DATABASE_USER" in str(exc_info.value)


def test_import_falla_fast_con_import_max_bytes_no_numerico(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.setenv("IMPORT_MAX_BYTES", "20MB")
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    assert "IMPORT_MAX_BYTES" in str(exc_info.value)


def test_import_falla_fast_con_import_max_bytes_negativo(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.setenv("IMPORT_MAX_BYTES", "-1")
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    assert "IMPORT_MAX_BYTES" in str(exc_info.value)


def test_import_falla_fast_con_jwt_expire_minutes_no_numerico(monkeypatch):
    _setenv_minimo(monkeypatch)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "abc")
    with pytest.raises(ValueError) as exc_info:
        _reimportar_config(monkeypatch)
    assert exc_info.value.__class__.__name__ == "SettingsError"
    assert "JWT_EXPIRE_MINUTES" in str(exc_info.value)
