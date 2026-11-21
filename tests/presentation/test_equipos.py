"""Tests de los endpoints de equipos (lectura y escritura).

No tocan la base: se inyecta un UoW falso (repos vacíos para lectura y
``FakeUnitOfWork`` para escritura) y un usuario autenticado falso. Cubren el
cableado de los endpoints (200/201) y el rechazo de la condición prohibida
(ESE) en el DTO (422).
"""

from decimal import Decimal

from fastapi.testclient import TestClient

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import CuotaEquipoCreate, EquipoCreate
from fact_claro_api.domain.entities import (
    CobranzaEntity,
    EquipoEntity,
    LineaEntity,
    UsuarioEntity,
)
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


def _seed_equipo_con_cuotas(uow: FakeUnitOfWork):
    """Equipo con dos cuotas: una en ciclo cerrado y otra en ciclo abierto."""
    linea = uow.lineas.seed(nro_linea="1122334455")
    equipo = uow.equipos.add(
        EquipoCreate(
            linea_id=linea.id, descripcion="iPhone 15", aniomes_primera_cuota=202601
        )
    )
    c1 = uow.ciclos.seed(2026, 1)
    c2 = uow.ciclos.seed(2026, 2)
    for ciclo, nro in ((c1, 1), (c2, 2)):
        uow.cuota_equipos.add(
            CuotaEquipoCreate(
                equipo_id=equipo.id,
                ciclo_id=ciclo.id,
                cobranza_id=1,
                condicion=CondicionEnum.NO_EXISTE,
                nro_cuota=nro,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )
        )
    # Solo el primer ciclo tiene cierre vigente: la cuota 1 es "pagada".
    uow.cierres.seed(c1, vigente=True)
    return equipo


def test_get_equipo_cuotas_marca_pagada_por_cierre() -> None:
    uow = FakeUnitOfWork()
    equipo = _seed_equipo_con_cuotas(uow)

    resp = _client_con_uow(uow).get(f"/equipos/{equipo.id}/cuotas")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    por_cuota = {c["nro_cuota"]: c for c in body}
    assert por_cuota[1]["pagada"] is True
    assert por_cuota[1]["ciclo"] == 202601
    assert por_cuota[2]["pagada"] is False
    assert por_cuota[2]["ciclo"] == 202602


def test_get_equipo_cuotas_equipo_inexistente_404() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).get("/equipos/999/cuotas")

    assert resp.status_code == 404


def _seed_equipo_completo(uow: FakeUnitOfWork) -> EquipoEntity:
    """Equipo con cobranza y condición, listo para operar cuotas."""
    equipo = EquipoEntity(
        id=1,
        linea=LineaEntity(id=1, nro_linea="1122334455"),
        descripcion="iPhone 15",
        cobranza=CobranzaEntity(id=1, cod_cobranza="COB01"),
        condicion=CondicionEnum.NO_EXISTE,
        aniomes_primera_cuota=202601,
    )
    uow.equipos.set_directo(equipo)
    return equipo


def _seed_cuota(uow: FakeUnitOfWork, equipo_id: int, ciclo_id: int) -> None:
    uow.cuota_equipos.add(
        CuotaEquipoCreate(
            equipo_id=equipo_id,
            ciclo_id=ciclo_id,
            cobranza_id=1,
            condicion=CondicionEnum.NO_EXISTE,
            nro_cuota=1,
            monto_cuota_neto=Decimal("100.00"),
            monto_cuota_impuestos=Decimal("21.00"),
            monto_cuota_bruto=Decimal("121.00"),
        )
    )


def test_post_equipo_cuota_crea_201() -> None:
    uow = FakeUnitOfWork()
    equipo = _seed_equipo_completo(uow)
    ciclo = uow.ciclos.seed(2026, 3)

    resp = _client_con_uow(uow).post(
        f"/equipos/{equipo.id}/cuotas",
        json={
            "ciclo_id": ciclo.id,
            "monto_cuota_neto": 100.0,
            "monto_cuota_impuestos": 21.0,
            "monto_cuota_bruto": 121.0,
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["nro_cuota"] == 1
    assert body["monto_cuota_bruto"] == 121.0


def test_put_equipo_cuota_edita_200() -> None:
    uow = FakeUnitOfWork()
    equipo = _seed_equipo_completo(uow)
    ciclo = uow.ciclos.seed(2026, 3)
    _seed_cuota(uow, equipo.id, ciclo.id)

    resp = _client_con_uow(uow).put(
        f"/equipos/{equipo.id}/cuotas/{ciclo.id}",
        json={"monto_cuota_bruto": 150.0},
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["monto_cuota_bruto"] == 150.0
    assert body["nro_cuota"] == 1  # nro pinea del persistido


def test_delete_equipo_cuota_204() -> None:
    uow = FakeUnitOfWork()
    equipo = _seed_equipo_completo(uow)
    ciclo = uow.ciclos.seed(2026, 3)
    _seed_cuota(uow, equipo.id, ciclo.id)

    resp = _client_con_uow(uow).delete(f"/equipos/{equipo.id}/cuotas/{ciclo.id}")

    assert resp.status_code == 204
    assert uow.cuota_equipos.get_x_id(equipo.id, ciclo.id) is None
