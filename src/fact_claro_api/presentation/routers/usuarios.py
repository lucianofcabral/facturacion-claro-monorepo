"""Rutas de gestión de usuarios (solo admin).

Listar, crear y cambiar contraseña de usuarios. Reutiliza los use cases de
`application/use_cases/autenticacion.py`; las respuestas usan `UserOut` (que
nunca expone `password_hash`) y toda la ruta exige rol administrador.
"""

from fastapi import APIRouter, Depends, status

from fact_claro_api.application.use_cases.autenticacion import (
    CambiarPasswordUseCase,
    CrearUsuarioUseCase,
    ListarUsuariosUseCase,
)
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.auth import (
    UserOut,
    UsuarioCreateRequest,
    UsuarioPasswordUpdateRequest,
)
from fact_claro_api.presentation.security import get_current_admin

router = APIRouter(prefix="/usuarios", tags=["usuarios"])


@router.get("", response_model=list[UserOut])
def listar_usuarios(
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_admin),
) -> list[UsuarioEntity]:
    """Lista todos los usuarios (solo admin)."""
    return ListarUsuariosUseCase(uow).execute()


@router.post(
    "", response_model=UserOut, status_code=status.HTTP_201_CREATED
)
def crear_usuario(
    body: UsuarioCreateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_admin),
) -> UsuarioEntity:
    """Crea un usuario con contraseña hasheada (solo admin)."""
    return CrearUsuarioUseCase(uow).execute(
        username=body.username,
        password=body.password,
        role=body.role,
    )


@router.put("/{id}/password", response_model=UserOut)
def cambiar_password(
    id: int,
    body: UsuarioPasswordUpdateRequest,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: UsuarioEntity = Depends(get_current_admin),
) -> UsuarioEntity:
    """Cambia la contraseña de un usuario existente (solo admin)."""
    return CambiarPasswordUseCase(uow).execute(id, body.password)
