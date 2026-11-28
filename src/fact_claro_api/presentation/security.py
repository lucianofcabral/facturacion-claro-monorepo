"""Seguridad de la capa de presentación: emisión y validación de JWT.

El token es stateless (HS256) y lleva ``sub`` (username) y ``role``. La
verificación de credenciales sigue en el caso de uso de dominio (bcrypt);
acá solo se emite y se valida el token de acceso.
"""

import logging
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.infrastructure.adapters.uow import SqlAlchemyUnitOfWork
from fact_claro_api.infrastructure.config import JWT_SECRETS_INSEGUROS, Settings

logger = logging.getLogger(__name__)

# El secreto/vencimiento vienen de Settings (validados al arranque: en producción
# un JWT_SECRET ausente o placeholder hace fallar el import de la app).
JWT_ALGORITHM = Settings.jwt_algorithm
JWT_SECRET = Settings.jwt_secret
JWT_EXPIRE_MINUTES = Settings.jwt_expire_minutes

if JWT_SECRET in JWT_SECRETS_INSEGUROS or not JWT_SECRET:
    logger.warning(
        "JWT_SECRET vacío o placeholder; en producción la app no arranca "
        "(definí JWT_SECRET en el entorno)"
    )

_bearer = HTTPBearer(auto_error=False)

_UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}


def crear_access_token(username: str, role: str) -> str:
    """Emite un JWT de acceso con vencimiento configurable."""
    ahora = datetime.now(UTC)
    payload = {
        "sub": username,
        "role": role,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _decodificar(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers=_UNAUTHORIZED,
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> UsuarioEntity:
    """Dependencia que resuelve el usuario autenticado desde el Bearer token."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No autenticado",
            headers=_UNAUTHORIZED,
        )
    payload = _decodificar(credentials.credentials)
    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sin sujeto",
            headers=_UNAUTHORIZED,
        )
    uow = SqlAlchemyUnitOfWork(Settings.session_factory)
    with uow as uow:
        usuario = uow.usuarios.get_x_username(username)
    if usuario is None or not usuario.active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario inexistente o inactivo",
            headers=_UNAUTHORIZED,
        )
    return usuario


def get_current_admin(
    usuario: UsuarioEntity = Depends(get_current_user),
) -> UsuarioEntity:
    """Dependencia que exige rol administrador (403 si no lo es)."""
    if usuario.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere rol administrador",
        )
    return usuario
