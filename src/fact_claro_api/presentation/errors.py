"""Mapeo de excepciones de dominio a respuestas HTTP.

La capa de presentación traduce las excepciones de dominio (que el core lanza
sin conocer HTTP) a códigos de estado y un cuerpo ``{"detail": ...}`` estable,
el formato estándar de FastAPI.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from fact_claro_api.domain import exceptions as ex

_STATUS_POR_EXCEPCION: dict[type[ex.DomainError], int] = {
    ex.CredencialesInvalidasError: 401,
    ex.EntidadNoEncontradaError: 404,
    ex.EntidadYaExisteError: 409,
    ex.EntidadNoEliminableError: 409,
    ex.EntidadNoEditableError: 422,
    ex.FilaCsvInvalidaError: 422,
    ex.CuotaEquipoRestanteNegativoError: 422,
    ex.CuotaEquipoSinCuotasNoPagadasError: 422,
    ex.CicloYaImportadoError: 409,
    ex.CicloTieneDatosError: 409,
    ex.CicloSiguienteNoDisponibleError: 422,
}


def _status_para(exc: ex.DomainError) -> int:
    for clase, codigo in _STATUS_POR_EXCEPCION.items():
        if isinstance(exc, clase):
            return codigo
    return 400


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ex.DomainError)
    async def _handler_dominio(request: Request, exc: ex.DomainError) -> JSONResponse:
        return JSONResponse(status_code=_status_para(exc), content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def _handler_valor(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})
