"""Tests de autenticación (login y creación de usuarios) con FakeUnitOfWork."""

import pytest

from fact_claro_api.application.use_cases.autenticacion import (
    AutenticarUsuarioUseCase,
    CrearUsuarioUseCase,
    hash_password,
    validar_password,
    verificar_password,
)
from fact_claro_api.domain.exceptions import (
    CredencialesInvalidasError,
    EntidadYaExisteError,
)
from tests.application.fakes import FakeUnitOfWork

PASSWORD_OK = "Secreto123!"


@pytest.fixture
def uow():
    return FakeUnitOfWork()


class TestAutenticarUsuario:
    def test_login_ok(self, uow):
        uow.usuarios.seed("admin", hash_password(PASSWORD_OK))

        usuario = AutenticarUsuarioUseCase(uow).execute("admin", PASSWORD_OK)

        assert usuario.username == "admin"
        assert usuario.active is True

    def test_login_password_incorrecto(self, uow):
        uow.usuarios.seed("admin", hash_password(PASSWORD_OK))

        with pytest.raises(CredencialesInvalidasError):
            AutenticarUsuarioUseCase(uow).execute("admin", "Otraclave1!")

    def test_login_usuario_inexistente(self, uow):
        with pytest.raises(CredencialesInvalidasError):
            AutenticarUsuarioUseCase(uow).execute("no_existe", PASSWORD_OK)

    def test_login_usuario_inactivo(self, uow):
        uow.usuarios.seed("admin", hash_password(PASSWORD_OK), active=False)

        with pytest.raises(CredencialesInvalidasError):
            AutenticarUsuarioUseCase(uow).execute("admin", PASSWORD_OK)


class TestValidarPassword:
    @pytest.mark.parametrize("password", ["Clave123!", "Secreto123!", "Abcdef1!"])
    def test_password_cumple_politica(self, password):
        validar_password(password)

    @pytest.mark.parametrize(
        ("password", "mensaje"),
        [
            ("Ab1!xyz", "al menos 8 caracteres"),
            ("abc12345!", "mayúscula"),
            ("ABC12345!", "minúscula"),
            ("Abcdefgh!", "número"),
            ("Abcdefg1", "símbolo"),
        ],
    )
    def test_password_no_cumple_politica(self, password, mensaje):
        with pytest.raises(ValueError, match=mensaje):
            validar_password(password)


class TestCrearUsuario:
    def test_crear_usuario_hash_no_es_plano(self, uow):
        creado = CrearUsuarioUseCase(uow).execute("nuevo", PASSWORD_OK)

        assert creado.username == "nuevo"
        assert creado.password_hash != PASSWORD_OK
        assert verificar_password(PASSWORD_OK, creado.password_hash) is True
        assert uow.committed is True

    def test_crear_usuario_duplicado(self, uow):
        uow.usuarios.seed("admin", hash_password(PASSWORD_OK))

        with pytest.raises(EntidadYaExisteError):
            CrearUsuarioUseCase(uow).execute("admin", PASSWORD_OK)

    @pytest.mark.parametrize(
        "password",
        ["Ab1!xyz", "abc12345!", "ABC12345!", "Abcdefgh!", "Abcdefg1"],
    )
    def test_crear_usuario_password_no_cumple_politica(self, uow, password):
        with pytest.raises(ValueError):
            CrearUsuarioUseCase(uow).execute("nuevo", password)

    def test_crear_usuario_password_no_cumple_no_commitea(self, uow):
        with pytest.raises(ValueError):
            CrearUsuarioUseCase(uow).execute("nuevo", "abc12345!")

        assert uow.committed is False
