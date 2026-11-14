"""Tests de los endpoints de gestión de usuarios (solo admin).

No tocan la base: inyectan `FakeUnitOfWork` (con `FakeUsuarioRepo` en memoria)
y un usuario autenticado falso (admin o común según el caso). Cubren el
cableado de los endpoints, el guard de admin (403), los status de cada
operación (200/201) y el mapeo de errores de dominio (409/404/422).
"""

from fastapi.testclient import TestClient

from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork

PASSWORD_OK = "Clave1#segura"


def _usuario(role: str = "admin") -> UsuarioEntity:
    return UsuarioEntity(
        id=1, username="admin", password_hash="x", role=role, active=True
    )


def _client(role: str = "admin") -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: FakeUnitOfWork()
    app.dependency_overrides[get_current_user] = lambda: _usuario(role)
    return TestClient(app)


def test_listar_usuarios_vacio() -> None:
    assert _client().get("/usuarios").json() == []


def test_listar_usuarios_como_usuario_comun_devuelve_403() -> None:
    resp = _client(role="user").get("/usuarios")
    assert resp.status_code == 403
    assert resp.json() == {"detail": "Se requiere rol administrador"}


def test_crear_usuario_devuelve_201_sin_password_hash() -> None:
    resp = _client().post(
        "/usuarios",
        json={"username": "operador", "password": PASSWORD_OK, "role": "user"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["username"] == "operador"
    assert body["role"] == "user"
    assert body["active"] is True
    assert "password_hash" not in body
    assert "password" not in body


def test_crear_usuario_duplicado_devuelve_409() -> None:
    uow = FakeUnitOfWork()
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = lambda: _usuario("admin")
    client = TestClient(app)
    payload = {"username": "operador", "password": PASSWORD_OK, "role": "user"}
    assert client.post("/usuarios", json=payload).status_code == 201
    resp = client.post("/usuarios", json=payload)
    assert resp.status_code == 409


def test_crear_usuario_password_invalida_devuelve_422() -> None:
    resp = _client().post(
        "/usuarios", json={"username": "operador", "password": "corta", "role": "user"}
    )
    assert resp.status_code == 422


def test_crear_usuario_como_usuario_comun_devuelve_403() -> None:
    resp = _client(role="user").post(
        "/usuarios",
        json={"username": "operador", "password": PASSWORD_OK, "role": "user"},
    )
    assert resp.status_code == 403


def test_cambiar_password_devuelve_200() -> None:
    uow = FakeUnitOfWork()
    uow.usuarios.seed("operador", "hash-viejo", role="user")
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = lambda: _usuario("admin")
    resp = TestClient(app).put(
        "/usuarios/1/password", json={"password": PASSWORD_OK}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "operador"
    assert "password_hash" not in body
    assert uow.usuarios.get_x_id(1).password_hash != "hash-viejo"


def test_cambiar_password_usuario_inexistente_devuelve_404() -> None:
    resp = _client().put("/usuarios/999/password", json={"password": PASSWORD_OK})
    assert resp.status_code == 404


def test_cambiar_password_como_usuario_comun_devuelve_403() -> None:
    resp = _client(role="user").put(
        "/usuarios/1/password", json={"password": PASSWORD_OK}
    )
    assert resp.status_code == 403


def test_usuarios_sin_token_devuelve_401() -> None:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: FakeUnitOfWork()
    resp = TestClient(app).get("/usuarios")
    assert resp.status_code == 401
