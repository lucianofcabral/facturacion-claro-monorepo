"""Rutas de autenticación: login (emite JWT) y perfil del usuario actual."""

from fastapi import APIRouter, Depends

from fact_claro_api.application.use_cases.autenticacion import AutenticarUsuarioUseCase
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.auth import (
    LoginRequest,
    TokenResponse,
    UserOut,
)
from fact_claro_api.presentation.security import crear_access_token, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, uow=Depends(get_uow)) -> TokenResponse:
    """Valida credenciales y devuelve un access token más el usuario."""
    usuario = AutenticarUsuarioUseCase(uow).execute(body.username, body.password)
    token = crear_access_token(usuario.username, usuario.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(usuario))


@router.get("/me", response_model=UserOut)
def me(usuario: UsuarioEntity = Depends(get_current_user)) -> UserOut:
    """Devuelve el usuario autenticado del Bearer token."""
    return UserOut.model_validate(usuario)
