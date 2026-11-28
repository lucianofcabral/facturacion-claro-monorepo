"""Rutas de autenticación: login (emite JWT) y perfil del usuario actual."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from fact_claro_api.application.limitador_intentos import (
    IP_DESCONOCIDA,
    LimitadorIntentosLogin,
)
from fact_claro_api.application.use_cases.autenticacion import AutenticarUsuarioUseCase
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.domain.exceptions import CredencialesInvalidasError
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.limitador import get_limitador
from fact_claro_api.presentation.schemas.auth import (
    LoginRequest,
    TokenResponse,
    UserOut,
)
from fact_claro_api.presentation.security import crear_access_token, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _ip_del_request(request: Request) -> str:
    """IP del cliente; ``unknown`` si no hay client disponible (tests/edge)."""
    return request.client.host if request.client else IP_DESCONOCIDA


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    request: Request,
    uow=Depends(get_uow),
    limitador: LimitadorIntentosLogin = Depends(get_limitador),
) -> TokenResponse:
    """Valida credenciales y devuelve un access token más el usuario.

    Aplica rate limiting por ``usuario@ip``: tras 5 fallos dentro de la
    ventana, bloquea nuevos intentos con 429 durante el bloqueo.
    """
    ip = _ip_del_request(request)
    if limitador.esta_bloqueado(body.username, ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos fallidos; reintentá más tarde",
        )
    try:
        usuario = AutenticarUsuarioUseCase(uow).execute(body.username, body.password)
    except CredencialesInvalidasError:
        limitador.registrar_fallo(body.username, ip)
        raise
    limitador.registrar_exito(body.username, ip)
    token = crear_access_token(usuario.username, usuario.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(usuario))


@router.get("/me", response_model=UserOut)
def me(usuario: UsuarioEntity = Depends(get_current_user)) -> UserOut:
    """Devuelve el usuario autenticado del Bearer token."""
    return UserOut.model_validate(usuario)
