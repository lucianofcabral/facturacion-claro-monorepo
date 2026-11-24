"""Tests de los endpoints de asociación de consumos con equipos.

No tocan la base: inyectan `FakeUnitOfWork` (tests/application/fakes.py) en
`get_uow` y un usuario autenticado falso en `get_current_user`, igual que
`tests/presentation/test_ciclo_hub.py`. Cubren el cableado de
`GET /asociacion/consumos`, `GET /asociacion/equipos`, `POST /asociacion/asociar`
y `POST /asociacion/desasociar`, con sus status (200/204/400/404).
"""

from fastapi.testclient import TestClient

from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.entities import (
    ConceptoEntity,
    ConsumoLineaEntity,
    EquipoEntity,
    FacturaEntity,
    LineaEntity,
    UsuarioEntity,
)
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork


def _usuario() -> UsuarioEntity:
    return UsuarioEntity(
        id=1, username="admin", password_hash="x", role="admin", active=True
    )


def _uow() -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    uow.ciclos.seed(2026, 1)
    return uow


def _client(uow: FakeUnitOfWork) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = _usuario
    return TestClient(app)


def _linea(uow: FakeUnitOfWork, nro_linea: str) -> LineaEntity:
    return uow.lineas.seed(nro_linea)


def _equipo(
    uow: FakeUnitOfWork,
    linea: LineaEntity,
    *,
    equipo_id: int,
    descripcion: str = "iPhone 15",
    valor_bruto: float | None = 500.0,
) -> EquipoEntity:
    equipo = EquipoEntity(
        id=equipo_id,
        linea=linea,
        descripcion=descripcion,
        aniomes_primera_cuota=202601,
        valor_equipo_bruto=valor_bruto,
    )
    uow.equipos.set_directo(equipo)
    return equipo


def _consumo(
    uow: FakeUnitOfWork,
    linea: LineaEntity,
    *,
    consumo_id: int,
    equipo_id: int | None = None,
    equipo_descripcion: str | None = None,
    monto_bruto: float = 121.0,
) -> ConsumoLineaEntity:
    ciclo = uow.ciclos.seed(2026, 1)
    factura = FacturaEntity(
        id=consumo_id,
        ciclo=ciclo,
        nro_factura=f"F{consumo_id:05d}",
        tipo_factura=TipoFacturaEnum.CONSUMOS,
    )
    return uow.consumo_lineas.seed(
        ConsumoLineaEntity(
            id=consumo_id,
            factura=factura,
            linea=linea,
            concepto=ConceptoEntity(id=1, id_concepto="DAT001", concepto="Datos"),
            plan=None,
            equipo_id=equipo_id,
            equipo_descripcion=equipo_descripcion,
            monto_bruto=monto_bruto,
        )
    )


# --- GET /asociacion/consumos -----------------------------------------------


def test_get_consumos_sin_equipo() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    equipo = _equipo(uow, linea, equipo_id=1)
    _consumo(uow, linea, consumo_id=101)
    _consumo(uow, linea, consumo_id=102)
    _consumo(uow, linea, consumo_id=103, equipo_id=equipo.id)

    resp = _client(uow).get("/asociacion/consumos")

    assert resp.status_code == 200
    cuerpo = resp.json()
    assert cuerpo["total"] == 2
    assert {f["id"] for f in cuerpo["filas"]} == {101, 102}
    assert all(f["equipo_id"] is None for f in cuerpo["filas"])


def test_get_consumos_con_equipo_expone_equipo_descripcion() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    equipo = _equipo(uow, linea, equipo_id=1)
    _consumo(uow, linea, consumo_id=201)
    _consumo(
        uow,
        linea,
        consumo_id=202,
        equipo_id=equipo.id,
        equipo_descripcion="iPhone 15",
    )

    resp = _client(uow).get("/asociacion/consumos", params={"estado": "con_equipo"})

    assert resp.status_code == 200
    cuerpo = resp.json()
    assert cuerpo["total"] == 1
    fila = cuerpo["filas"][0]
    assert fila["id"] == 202
    assert fila["equipo_id"] == equipo.id
    assert fila["equipo_descripcion"] == "iPhone 15"


def test_get_consumos_estado_invalido_devuelve_422() -> None:
    resp = _client(_uow()).get(
        "/asociacion/consumos", params={"estado": "cualquiera"}
    )

    assert resp.status_code == 422


# --- GET /asociacion/equipos ------------------------------------------------


def test_get_equipos_resumen() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    _equipo(uow, linea, equipo_id=1, descripcion="iPhone 15", valor_bruto=500.0)

    resp = _client(uow).get("/asociacion/equipos")

    assert resp.status_code == 200
    cuerpo = resp.json()
    assert len(cuerpo) == 1
    assert cuerpo[0] == {
        "id": 1,
        "nro_linea": "1122334455",
        "descripcion": "iPhone 15",
        "valor_bruto": 500.0,
        "valor_cuota_bruto": None,
        "aniomes_primera_cuota": 202601,
    }


# --- POST /asociacion/asociar -----------------------------------------------


def test_post_asociar() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    equipo = _equipo(uow, linea, equipo_id=1)
    c1 = _consumo(uow, linea, consumo_id=301)
    c2 = _consumo(uow, linea, consumo_id=302)

    resp = _client(uow).post(
        "/asociacion/asociar",
        json={"consumo_ids": [c1.id, c2.id], "equipo_id": equipo.id},
    )

    assert resp.status_code == 204
    assert uow.consumo_lineas.get_x_id(301).equipo_id == equipo.id
    assert uow.consumo_lineas.get_x_id(302).equipo_id == equipo.id


def test_post_asociar_equipo_de_otra_linea_devuelve_400() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    otra_linea = _linea(uow, "9988776655")
    equipo = _equipo(uow, otra_linea, equipo_id=1)
    c1 = _consumo(uow, linea, consumo_id=311)

    resp = _client(uow).post(
        "/asociacion/asociar",
        json={"consumo_ids": [c1.id], "equipo_id": equipo.id},
    )

    assert resp.status_code == 400
    assert uow.consumo_lineas.get_x_id(311).equipo_id is None


def test_post_asociar_equipo_inexistente_devuelve_404() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    c1 = _consumo(uow, linea, consumo_id=321)

    resp = _client(uow).post(
        "/asociacion/asociar",
        json={"consumo_ids": [c1.id], "equipo_id": 999},
    )

    assert resp.status_code == 404


# --- POST /asociacion/desasociar --------------------------------------------


def test_post_desasociar() -> None:
    uow = _uow()
    linea = _linea(uow, "1122334455")
    equipo = _equipo(uow, linea, equipo_id=1)
    c1 = _consumo(uow, linea, consumo_id=401, equipo_id=equipo.id)

    resp = _client(uow).post(
        "/asociacion/desasociar", json={"consumo_ids": [c1.id]}
    )

    assert resp.status_code == 204
    assert uow.consumo_lineas.get_x_id(401).equipo_id is None


def test_post_desasociar_consumo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).post(
        "/asociacion/desasociar", json={"consumo_ids": [999]}
    )

    assert resp.status_code == 404
