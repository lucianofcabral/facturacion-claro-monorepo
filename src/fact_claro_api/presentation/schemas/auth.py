"""Schemas de la API para autenticación.

Separados de los DTOs de dominio: `UserOut` nunca expone `password_hash`.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class UsuarioCreateRequest(BaseModel):
    """Alta de usuario: recibe la contraseña en claro (el use case la hashea)."""

    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="user", max_length=20)


class UsuarioPasswordUpdateRequest(BaseModel):
    """Cambio de contraseña: recibe la nueva contraseña en claro."""

    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    active: bool
    creado: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
