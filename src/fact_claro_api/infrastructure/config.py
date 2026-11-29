import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Carga las credenciales del .env del proyecto (sin pisar vars ya definidas).
# Los tests de integración usan testcontainers y NO importan este módulo.
load_dotenv(Path(__file__).resolve().parents[3] / ".env")


class SettingsError(ValueError):
    """Se lanza en el arranque cuando falta una variable de entorno requerida."""


# Piezas que la app usa para construir la URL del engine (docker-compose las
# inyecta vía environment). DATABASE_URL la consumen los scripts vía get_uri().
REQUIRED_DB_PIECES = (
    "DATABASE_USER",
    "DATABASE_PASSWORD",
    "DATABASE_HOST",
    "DATABASE_PORT",
    "DATABASE_SCHEMA",
)

REQUIRED_APP_ENV = ("APP_ENV",)

# Orígenes CORS permitidos por defecto (dev): el frontend Reflex local.
# En producción CORS_ORIGINS es obligatoria (ver validate_settings).
DEFAULT_CORS_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")


def _parse_cors_origins(raw: str) -> list[str]:
    """Parsea CORS_ORIGINS (separada por comas) ignorando vacíos."""
    return [origen.strip() for origen in raw.split(",") if origen.strip()]

# Secretos JWT que se consideran inseguros (placeholders de dev/ejemplos).
# En producción, cualquiera de estos valores se rechaza con fail-fast.
JWT_SECRETS_INSEGUROS = frozenset(
    {
        "dev-secret-cambiar-en-produccion",
        "dev-secret-cambialo-en-produccion",
        "cambia-esto-en-produccion",
    }
)


def _jwt_secret_inseguro(env: Mapping[str, str]) -> bool:
    """True si en producción el JWT_SECRET falta o es un placeholder conocido.

    En dev/test el secreto por defecto se tolera (warning en security.py); en
    producción el token se firmaría con un secreto público y cualquiera podría
    forjar un JWT de admin.
    """
    if (env.get("APP_ENV") or "").strip() != "prod":
        return False
    secreto = (env.get("JWT_SECRET") or "").strip()
    return not secreto or secreto in JWT_SECRETS_INSEGUROS


def validate_settings(env: Mapping[str, str] | None = None) -> list[str]:
    """Devuelve las variables requeridas ausentes o vacías (vacía si todo ok).

    DATABASE_URL puede reemplazar a las piezas individuales de la base: si
    está definida, las piezas no se exigen. APP_ENV siempre es requerida:
    controla si la app corre con hot-reload (dev) y el nivel de log por defecto.
    JWT_SECRET se exige en producción (y no puede ser un placeholder conocido).
    """
    env = os.environ if env is None else env
    faltantes: list[str] = []
    if not (env.get("DATABASE_URL") or "").strip():
        faltantes.extend(
            var for var in REQUIRED_DB_PIECES if not (env.get(var) or "").strip()
        )
    faltantes.extend(
        var for var in REQUIRED_APP_ENV if not (env.get(var) or "").strip()
    )
    if _jwt_secret_inseguro(env):
        faltantes.append("JWT_SECRET")
    if (env.get("APP_ENV") or "").strip() == "prod" and not (
        env.get("CORS_ORIGINS") or ""
    ).strip():
        faltantes.append("CORS_ORIGINS")
    return faltantes


def _url_engine(
    database_user: str,
    database_password: str,
    database_host: str,
    database_port: str,
    database_schema: str,
) -> str:
    """URL del engine a partir de las piezas (la app no usa DATABASE_URL)."""
    piezas = {
        "DATABASE_USER": database_user,
        "DATABASE_PASSWORD": database_password,
        "DATABASE_HOST": database_host,
        "DATABASE_PORT": database_port,
        "DATABASE_SCHEMA": database_schema,
    }
    faltantes = [var for var, valor in piezas.items() if not valor]
    if faltantes:
        raise SettingsError(
            "La app arma su engine con las piezas DATABASE_USER/PASSWORD/HOST/"
            "PORT/SCHEMA, y faltan: "
            + ", ".join(faltantes)
            + ". Si solo definiste DATABASE_URL, agregalas también (ver .env.example)."
        )
    return (
        f"postgresql+psycopg://{database_user}:{database_password}"
        f"@{database_host}:{database_port}/{database_schema}"
    )


def _entero_positivo(nombre: str, raw: str, default: int) -> int:
    """Parsea una variable de entorno entera con fail-fast claro.

    A diferencia del ``int()`` pelado (que lanzaba un ``ValueError`` crudo en el
    import), si el valor no es un entero positivo levanta ``SettingsError``
    nombrando la variable, consistente con el resto del fail-fast.
    """
    valor = (raw or "").strip()
    if not valor:
        return default
    try:
        entero = int(valor)
    except ValueError:
        raise SettingsError(
            f"La variable {nombre} debe ser un entero; se recibió {valor!r}"
        ) from None
    if entero < 1:
        raise SettingsError(
            f"La variable {nombre} debe ser un entero positivo; se recibió {entero}"
        )
    return entero


class Settings:
    # 1. Configuración leída del entorno (sin defaults inseguros)
    database_url = os.environ.get("DATABASE_URL", "").strip()
    database_user = os.environ.get("DATABASE_USER", "").strip()
    database_password = os.environ.get("DATABASE_PASSWORD", "").strip()
    database_host = os.environ.get("DATABASE_HOST", "").strip()
    database_schema = os.environ.get("DATABASE_SCHEMA", "").strip()
    database_port = os.environ.get("DATABASE_PORT", "").strip()

    # Auth JWT: el secreto se exige en producción (ver validate_settings).
    jwt_secret = os.environ.get("JWT_SECRET", "").strip()
    jwt_algorithm = os.environ.get("JWT_ALGORITHM", "HS256").strip()
    jwt_expire_minutes = _entero_positivo(
        "JWT_EXPIRE_MINUTES", os.environ.get("JWT_EXPIRE_MINUTES", ""), 480
    )

    # CORS: orígenes permitidos; en producción debe venir de CORS_ORIGINS.
    cors_origins = _parse_cors_origins(os.environ.get("CORS_ORIGINS", "")) or list(
        DEFAULT_CORS_ORIGINS
    )

    # Tamaño máximo del CSV de importación (bytes). Default 20 MiB.
    import_max_bytes = _entero_positivo(
        "IMPORT_MAX_BYTES", os.environ.get("IMPORT_MAX_BYTES", ""), 20 * 1024 * 1024
    )

    # 2. Fail fast: si falta config requerida, fallar acá y no en el primer query.
    _faltantes = validate_settings()
    if _faltantes:
        raise SettingsError(
            "Faltan variables de entorno requeridas: "
            + ", ".join(_faltantes)
            + ". Copiá .env.example a .env y completalas antes de arrancar."
        )

    # 3. El engine se arma SIEMPRE de las piezas (comportamiento histórico).
    _engine_url = _url_engine(
        database_user, database_password, database_host, database_port, database_schema
    )
    engine = create_engine(_engine_url, pool_pre_ping=True)
    # 4. sessionmaker es una "fábrica" de sesiones, atada a ese engine
    session_factory = sessionmaker(bind=engine)
