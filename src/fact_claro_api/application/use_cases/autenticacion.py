"""Use cases de autenticación: verificar credenciales y crear usuarios."""

import logging

import bcrypt

from fact_claro_api.domain.dto.create import UsuarioCreate
from fact_claro_api.domain.dto.edit import UsuarioPasswordEdit
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.domain.exceptions import (
    CredencialesInvalidasError,
    EntidadNoEncontradaError,
    EntidadYaExisteError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def validar_password(password: str) -> None:
    """Política de contraseñas: mínimo 8 caracteres con al menos una
    mayúscula, una minúscula, un dígito y un símbolo. Lanza ValueError con
    la primera regla incumplida. Reutilizable fuera del use case (p. ej. en
    scripts de creación de usuarios)."""
    if len(password) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres")
    if not any(c.isupper() for c in password):
        raise ValueError("La contraseña debe incluir al menos una letra mayúscula")
    if not any(c.islower() for c in password):
        raise ValueError("La contraseña debe incluir al menos una letra minúscula")
    if not any(c.isdigit() for c in password):
        raise ValueError("La contraseña debe incluir al menos un número")
    if not any(not c.isalnum() for c in password):
        raise ValueError("La contraseña debe incluir al menos un símbolo")


class AutenticarUsuarioUseCase:
    """Valida username+password contra el repo. Lanza
    CredencialesInvalidasError si no coincide (mismo mensaje para usuario
    inexistente o password incorrecto, para no filtrar existencia)."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, username: str, password: str) -> UsuarioEntity:
        with self.uow as uow:
            usuario = uow.usuarios.get_x_username(username)
            if usuario is None or not usuario.active:
                logger.warning(
                    "Login fallido: usuario inexistente o inactivo '%s'", username
                )
                raise CredencialesInvalidasError("Usuario o contraseña incorrectos")
            if not verificar_password(password, usuario.password_hash):
                logger.warning("Login fallido: password incorrecto para '%s'", username)
                raise CredencialesInvalidasError("Usuario o contraseña incorrectos")
            logger.info("Login exitoso de '%s'", username)
            return usuario


class CrearUsuarioUseCase:
    """Crea un usuario con password hasheado (bcrypt). Si el username ya
    existe, lanza EntidadYaExisteError."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(
        self, username: str, password: str, role: str = "user"
    ) -> UsuarioEntity:
        if len(username) < 3:
            logger.warning("Intento de crear usuario inválido (username muy corto)")
            raise ValueError("El usuario debe tener al menos 3 caracteres")
        try:
            validar_password(password)
        except ValueError:
            logger.warning(
                "Intento de crear usuario inválido (password no cumple política)"
            )
            raise
        with self.uow as uow:
            existente = uow.usuarios.get_x_username(username)
            if existente is not None:
                logger.warning("Intento de crear usuario existente '%s'", username)
                raise EntidadYaExisteError(f"El usuario '{username}' ya existe")
            usuario = uow.usuarios.add(
                UsuarioCreate(
                    username=username.strip(),
                    password_hash=hash_password(password),
                    role=role,
                )
            )
            uow.commit()
            logger.info(
                "Usuario creado: '%s' (id=%s, role=%s)",
                usuario.username,
                usuario.id,
                usuario.role,
            )
            return usuario


class ListarUsuariosUseCase:
    """Lista todos los usuarios del sistema (uso admin)."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self) -> list[UsuarioEntity]:
        with self.uow as uow:
            return uow.usuarios.list_all()


class CambiarPasswordUseCase:
    """Cambia la contraseña de un usuario existente. Valida la política de
    contraseñas y lanza EntidadNoEncontradaError si el usuario no existe."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, id: int, password: str) -> UsuarioEntity:
        dto = UsuarioPasswordEdit(id=id, password=password)
        validar_password(dto.password)
        with self.uow as uow:
            usuario = uow.usuarios.get_x_id(dto.id)
            if usuario is None:
                logger.warning(
                    "Intento de cambiar password de usuario inexistente id=%s", dto.id
                )
                raise EntidadNoEncontradaError(f"El usuario id={dto.id} no existe")
            actualizado = uow.usuarios.update_password(
                dto.id, hash_password(dto.password)
            )
            if actualizado is None:
                raise EntidadNoEncontradaError(f"El usuario id={dto.id} no existe")
            uow.commit()
            logger.info(
                "Password actualizado para usuario '%s' (id=%s)",
                usuario.username,
                dto.id,
            )
            return actualizado
