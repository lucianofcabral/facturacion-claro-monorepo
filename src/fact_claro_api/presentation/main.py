"""Fábrica de la aplicación FastAPI.

Arma la app, registra CORS, el mapeo de excepciones de dominio a HTTP y los
routers de la capa de presentación. No importa la UI (no existe): el core
(`domain` / `application` / `infrastructure`) no conoce HTTP.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fact_claro_api.infrastructure.config import Settings
from fact_claro_api.presentation.errors import register_exception_handlers
from fact_claro_api.presentation.routers import (
    asociacion,
    auth,
    catalogos,
    ciclo_hub,
    ciclos,
    equipos,
    facturas,
    resumen,
    usuarios,
)


def create_app() -> FastAPI:
    app = FastAPI(title="Fact Claro API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=Settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(auth.router)
    app.include_router(asociacion.router)
    app.include_router(ciclos.router)
    app.include_router(facturas.router)
    app.include_router(resumen.router)
    app.include_router(ciclo_hub.router)
    app.include_router(catalogos.router)
    app.include_router(equipos.router)
    app.include_router(usuarios.router)

    @app.get("/health", tags=["health"])
    def health() -> dict:
        return {"status": "ok"}

    return app
