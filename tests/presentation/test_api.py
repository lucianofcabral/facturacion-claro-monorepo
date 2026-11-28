"""Tests de humo de la capa de presentación.

No tocan la base: los casos que llegan a un caso de uso se resuelven con un
UoW falso inyectado por `dependency_overrides`. Cubren el cableado de FastAPI:
health, gate de autenticación y mapeo de excepciones de dominio a HTTP.
"""

from fastapi.testclient import TestClient

from fact_claro_api.application.limitador_intentos import LimitadorIntentosLogin
from fact_claro_api.application.use_cases.autenticacion import hash_password
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.infrastructure.config import Settings
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.limitador import get_limitador
from fact_claro_api.presentation.main import create_app


class _FakeUsuariosRepo:
    def __init__(self, usuario: UsuarioEntity | None):
        self._usuario = usuario

    def get_x_username(self, username: str) -> UsuarioEntity | None:
        return self._usuario


class _FakeUow:
    """UoW mínimo: solo implementa lo que usa el caso de uso de login."""

    def __init__(self, usuario: UsuarioEntity | None):
        self._usuario = usuario

    def __enter__(self) -> _FakeUow:
        self.usuarios = _FakeUsuariosRepo(self._usuario)
        return self

    def __exit__(self, *args) -> None:
        return None

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


def _client(
    usuario: UsuarioEntity | None = None,
    limitador: LimitadorIntentosLogin | None = None,
) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: _FakeUow(usuario)
    if limitador is not None:
        app.dependency_overrides[get_limitador] = lambda: limitador
    return TestClient(app)


def test_health() -> None:
    client = _client()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_login_invalido_devuelve_401() -> None:
    client = _client(usuario=None)
    resp = client.post("/auth/login", json={"username": "admin", "password": "mal"})
    assert resp.status_code == 401
    assert "detail" in resp.json()


def test_login_ok_emite_token() -> None:
    usuario = UsuarioEntity(
        id=1,
        username="admin",
        password_hash=hash_password("secreta"),
        role="admin",
        active=True,
    )
    client = _client(usuario=usuario)
    resp = client.post("/auth/login", json={"username": "admin", "password": "secreta"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "admin"
    assert "password_hash" not in body["user"]


def test_me_sin_token_devuelve_401() -> None:
    client = _client()
    resp = client.get("/auth/me")
    assert resp.status_code == 401


def test_ciclos_sin_token_devuelve_401() -> None:
    client = _client()
    resp = client.get("/ciclos")
    assert resp.status_code == 401


def _usuario_admin() -> UsuarioEntity:
    return UsuarioEntity(
        id=1,
        username="admin",
        password_hash=hash_password("secreta"),
        role="admin",
        active=True,
    )


def test_login_bloquea_tras_cinco_fallos() -> None:
    limitador = LimitadorIntentosLogin()
    client = _client(usuario=_usuario_admin(), limitador=limitador)

    for _ in range(5):
        resp = client.post(
            "/auth/login", json={"username": "admin", "password": "mal"}
        )
        assert resp.status_code == 401

    # El sexto intento, aunque sea con la password correcta, está bloqueado.
    resp = client.post(
        "/auth/login", json={"username": "admin", "password": "secreta"}
    )
    assert resp.status_code == 429


def test_login_exitoso_resetea_el_contador() -> None:
    limitador = LimitadorIntentosLogin()
    client = _client(usuario=_usuario_admin(), limitador=limitador)

    for _ in range(4):
        resp = client.post(
            "/auth/login", json={"username": "admin", "password": "mal"}
        )
        assert resp.status_code == 401

    resp = client.post(
        "/auth/login", json={"username": "admin", "password": "secreta"}
    )
    assert resp.status_code == 200

    # Tras un éxito, un fallo nuevo no debe disparar el bloqueo.
    resp = client.post(
        "/auth/login", json={"username": "admin", "password": "mal"}
    )
    assert resp.status_code == 401


def test_cors_permite_origen_configurado_y_rechaza_otro(monkeypatch) -> None:
    monkeypatch.setattr(Settings, "cors_origins", ["http://localhost:3000"])
    client = _client()

    resp_ok = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert resp_ok.status_code == 200
    assert resp_ok.headers.get("access-control-allow-origin") == "http://localhost:3000"

    resp_otro = client.get("/health", headers={"Origin": "http://malicioso.example"})
    assert resp_otro.status_code == 200
    assert "access-control-allow-origin" not in resp_otro.headers
