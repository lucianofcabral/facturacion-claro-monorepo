"""Tests de los endpoints de equipos (lectura y escritura).

No tocan la base: se inyecta un UoW falso (repos vacíos para lectura y
``FakeUnitOfWork`` para escritura) y un usuario autenticado falso. Cubren el
cableado de los endpoints (200/201) y el rechazo de la condición prohibida
(ESE) en el DTO (422).
"""

from fastapi.testclient import TestClient

from fact_claro_api.domain.dto.create import EquipoCreate
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork


class _RepoVacio:
    def get_equipos(self, **kwargs) -> list:
        return []


class _FakeUowEquipos:
    def __enter__(self) -> _FakeUowEquipos:
        self.equipos = _RepoVacio()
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
    app.dependency_overrides[get_uow] = lambda: _FakeUowEquipos()
    app.dependency_overrides[get_current_user] = lambda: _usuario()
    return TestClient(app)


def _client_con_uow(uow: FakeUnitOfWork) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = lambda: _usuario()
    return TestClient(app)


def test_listar_equipos_vacio() -> None:
    assert _client().get("/equipos").json() == []


def test_post_equipo_crea_y_devuelve_201() -> None:
    uow = FakeUnitOfWork()
    linea = uow.lineas.seed(nro_linea="1122334455")

    resp = _client_con_uow(uow).post(
        "/equipos",
        json={
            "linea_id": linea.id,
            "descripcion": "iPhone 15",
            "nro_serie": "SN123",
            "aniomes_primera_cuota": 202601,
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["descripcion"] == "iPhone 15"
    assert body["nro_serie"] == "SN123"


def test_post_equipo_condicion_ese_devuelve_422() -> None:
    uow = FakeUnitOfWork()
    linea = uow.lineas.seed(nro_linea="1122334455")

    resp = _client_con_uow(uow).post(
        "/equipos",
        json={
            "linea_id": linea.id,
            "descripcion": "Equipo",
            "condicion": "Empleados Solo Excedentes",
            "aniomes_primera_cuota": 202601,
        },
    )

    # El validator del DTO EquipoCreate rechaza la ESE antes del use case.
    assert resp.status_code == 422


def test_put_equipo_actualiza_y_devuelve_200() -> None:
    uow = FakeUnitOfWork()
    linea = uow.lineas.seed(nro_linea="1122334455")
    equipo = uow.equipos.add(
        EquipoCreate(linea_id=linea.id, descripcion="Viejo", aniomes_primera_cuota=202601)
    )

    resp = _client_con_uow(uow).put(
        f"/equipos/{equipo.id}", json={"descripcion": "Nuevo"}
    )

    assert resp.status_code == 200
    assert resp.json()["descripcion"] == "Nuevo"
