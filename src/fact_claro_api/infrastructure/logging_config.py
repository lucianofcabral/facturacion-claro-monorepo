"""Configuración central del logging de la app.

Escribe a un archivo rotativo `logs/app.log` (default) y a la consola,
coordinado con los loggers de uvicorn para que toda la salida caiga en el
mismo formato y destino sin duplicar handlers en el hot-reload.

Env vars (todas opcionales):
    LOG_FILE          ruta del archivo (default: logs/app.log)
    LOG_MAX_BYTES     tamaño que dispara la rotación (default: 5_000_000)
    LOG_BACKUP_COUNT  archivos viejos conservados (default: 5)
    LOG_LEVEL         DEBUG | INFO | WARNING | ERROR (default: DEBUG en dev,
                      INFO en prod según APP_ENV)
"""

import logging
import logging.config
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

_FORMATO = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def _nivel_raiz() -> int:
    nivel = os.environ.get("LOG_LEVEL", "").strip().upper()
    if nivel:
        return getattr(logging, nivel, logging.INFO)
    return logging.DEBUG if os.environ.get("APP_ENV", "dev") != "prod" else logging.INFO


def configure_logging() -> None:
    """Configura root + uvicorn una única vez (dictConfig reemplaza handlers)."""
    log_file = Path(os.environ.get("LOG_FILE", "logs/app.log"))
    log_file.parent.mkdir(parents=True, exist_ok=True)
    max_bytes = int(os.environ.get("LOG_MAX_BYTES", "5_000_000"))
    backup_count = int(os.environ.get("LOG_BACKUP_COUNT", "5"))

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"default": {"format": _FORMATO}},
            "handlers": {
                "archivo": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": str(log_file),
                    "maxBytes": max_bytes,
                    "backupCount": backup_count,
                    "encoding": "utf-8",
                    "formatter": "default",
                },
                "consola": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                },
            },
            "root": {"level": _nivel_raiz(), "handlers": ["archivo", "consola"]},
            "loggers": {
                # uvicorn propaga al root: sus mensajes caen en el archivo.
                # handlers vacíos + propagate=True evita doble salida en consola.
                "uvicorn": {"level": "INFO", "handlers": [], "propagate": True},
                "uvicorn.error": {"level": "INFO", "handlers": [], "propagate": True},
                "uvicorn.access": {"level": "INFO", "handlers": [], "propagate": True},
            },
        }
    )
