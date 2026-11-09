"""Tests de los endpoints de catálogos (lectura).

No tocan la base: se inyecta un UoW falso (repos con `get_all()` vacío) y un
usuario autenticado falso. Cubren el cableado de los 4 endpoints y el gate de
autenticación.
"""

from fastapi.testclient import TestClient

from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user


class _RepoVacio:
    def get_all(self) -> list:
        return []


class _FakeUowCatalogos:
    def __enter__(self) -> _FakeUowCatalogos:
        self.conceptos = self.planes = self.cobranzas = self.lineas = _RepoVacio()
        return self

    def __exit__(self, *args) -> None:
        return None

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


def _usuario() -> UsuarioEntity:
    return UsuarioEntity(
        id=1, username="admin", password_hash="x", role="admin", active=True
    )


def _client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: _FakeUowCatalogos()
    app.dependency_overrides[get_current_user] = lambda: _usuario()
    return TestClient(app)


def test_listar_conceptos_vacio() -> None:
    assert _client().get("/conceptos").json() == []


def test_listar_planes_vacio() -> None:
    assert _client().get("/planes").json() == []


def test_listar_cobranzas_vacio() -> None:
    assert _client().get("/cobranzas").json() == []


def test_listar_lineas_vacio() -> None:
    assert _client().get("/lineas").json() == []


def test_sin_token_devuelve_401() -> None:
    client = TestClient(create_app())
    assert client.get("/conceptos").status_code == 401
