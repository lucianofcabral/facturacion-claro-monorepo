"""Tests de los endpoints de catálogos (lectura y escritura).

No tocan la base: en lectura se inyecta un UoW falso (repos con `get_all()`
vacío) y en escritura el `FakeUnitOfWork` en memoria de
`tests/application/fakes.py`. En ambos casos se inyecta un usuario
autenticado falso. Cubren el cableado de los endpoints, los status de cada
operación (201/200/204) y el mapeo de errores de dominio (409/404/422).
"""

from fastapi.testclient import TestClient

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import ConceptoCreate, PlanCreate
from fact_claro_api.domain.entities import EquipoEntity, UsuarioEntity
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork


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


def _client_con_uow(uow: FakeUnitOfWork) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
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


# --- conceptos: POST / PUT / DELETE ---------------------------------------


def test_post_concepto_crea_y_devuelve_201() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).post(
        "/conceptos",
        json={
            "id_concepto": "CON01",
            "descripcion": "Abono mensual",
            "tipo_concepto": "Abonos y Servicios Mensuales",
            "extra_factura": True,
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["id_concepto"] == "CON01"
    assert body["concepto"] == "Abono mensual"
    assert body["tipo_concepto"] == "Abonos y Servicios Mensuales"
    assert body["extra_factura"] is True
    assert uow.conceptos.get_x_keys(id_concepto="CON01") is not None


def test_post_concepto_duplicado_devuelve_409() -> None:
    uow = FakeUnitOfWork()
    client = _client_con_uow(uow)
    payload = {"id_concepto": "CON01", "descripcion": "Abono mensual"}
    assert client.post("/conceptos", json=payload).status_code == 201

    resp = client.post("/conceptos", json=payload)

    assert resp.status_code == 409
    assert len(uow.conceptos.get_all()) == 1


def test_put_concepto_actualiza_descripcion() -> None:
    uow = FakeUnitOfWork()
    uow.conceptos.add(
        ConceptoCreate(id_concepto="CON01", descripcion="Descripción vieja")
    )
    client = _client_con_uow(uow)

    resp = client.put("/conceptos/1", json={"descripcion": "Descripción nueva"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == 1
    assert body["concepto"] == "Descripción nueva"
    assert uow.conceptos.get_x_id(1).concepto == "Descripción nueva"


def test_put_concepto_parcial_no_pisa_otros_campos() -> None:
    """Un PUT parcial no debe nullificar los campos omitidos (exclude_unset)."""
    uow = FakeUnitOfWork()
    uow.conceptos.add(
        ConceptoCreate(
            id_concepto="CON01",
            descripcion="Descripción vieja",
            tipo_concepto="Abonos y Servicios Mensuales",
            extra_factura=True,
        )
    )
    client = _client_con_uow(uow)

    resp = client.put("/conceptos/1", json={"descripcion": "Descripción nueva"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["concepto"] == "Descripción nueva"
    assert body["tipo_concepto"] == "Abonos y Servicios Mensuales"
    assert body["extra_factura"] is True


def test_put_concepto_inexistente_devuelve_404() -> None:
    resp = _client_con_uow(FakeUnitOfWork()).put(
        "/conceptos/99", json={"descripcion": "Descripción nueva"}
    )

    assert resp.status_code == 404


def test_put_concepto_descripcion_corta_devuelve_422() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).put("/conceptos/1", json={"descripcion": "ab"})

    assert resp.status_code == 422
    assert uow.conceptos.get_all() == []


def test_delete_concepto_es_idempotente() -> None:
    uow = FakeUnitOfWork()
    uow.conceptos.add(
        ConceptoCreate(id_concepto="CON01", descripcion="Abono mensual")
    )
    client = _client_con_uow(uow)

    assert client.delete("/conceptos/CON01").status_code == 204
    assert uow.conceptos.get_x_keys(id_concepto="CON01") is None
    assert client.delete("/conceptos/CON01").status_code == 204


# --- planes: POST / PUT / DELETE ------------------------------------------


def test_post_plan_crea_y_devuelve_201() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).post(
        "/planes",
        json={
            "id_plan": "PLN01",
            "descripcion": "Plan Móvil 10GB",
            "tipo_plan": "Servicios Móviles",
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["id_plan"] == "PLN01"
    assert body["descripcion"] == "Plan Móvil 10GB"
    assert body["tipo_plan"] == "Servicios Móviles"
    assert body["active"] is True
    assert uow.planes.get_x_keys(id_plan="PLN01") is not None


def test_post_plan_duplicado_devuelve_409() -> None:
    client = _client_con_uow(FakeUnitOfWork())
    payload = {"id_plan": "PLN01", "descripcion": "Plan Móvil 10GB"}
    assert client.post("/planes", json=payload).status_code == 201

    assert client.post("/planes", json=payload).status_code == 409


def test_put_plan_actualiza_descripcion() -> None:
    uow = FakeUnitOfWork()
    uow.planes.add(PlanCreate(id_plan="PLN01", descripcion="Plan viejo"))
    client = _client_con_uow(uow)

    resp = client.put("/planes/1", json={"descripcion": "Plan nuevo"})

    assert resp.status_code == 200
    assert resp.json()["descripcion"] == "Plan nuevo"
    assert uow.planes.get_x_id(1).descripcion == "Plan nuevo"


def test_put_plan_inexistente_devuelve_404() -> None:
    resp = _client_con_uow(FakeUnitOfWork()).put(
        "/planes/99", json={"descripcion": "Plan nuevo"}
    )

    assert resp.status_code == 404


def test_delete_plan_es_idempotente() -> None:
    uow = FakeUnitOfWork()
    uow.planes.add(PlanCreate(id_plan="PLN01", descripcion="Plan Móvil 10GB"))
    client = _client_con_uow(uow)

    assert client.delete("/planes/PLN01").status_code == 204
    assert uow.planes.get_x_keys(id_plan="PLN01") is None
    assert client.delete("/planes/PLN01").status_code == 204


# --- líneas: POST / PUT / DELETE ------------------------------------------


def test_post_linea_crea_y_devuelve_201() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).post(
        "/lineas",
        json={
            "nro_linea": "22110001",
            "propietario": "Propietario Uno",
            "usuario": "Usuario Uno",
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["nro_linea"] == "22110001"
    assert body["propietario"] == "Propietario Uno"
    assert body["usuario"] == "Usuario Uno"
    assert uow.lineas.get_x_keys(nro_linea="22110001") is not None


def test_post_linea_duplicada_devuelve_409() -> None:
    client = _client_con_uow(FakeUnitOfWork())
    payload = {"nro_linea": "22110001"}
    assert client.post("/lineas", json=payload).status_code == 201

    assert client.post("/lineas", json=payload).status_code == 409


def test_post_linea_nro_no_numerico_devuelve_422() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).post("/lineas", json={"nro_linea": "ABC12345"})

    assert resp.status_code == 422
    assert uow.lineas.get_all() == []


def test_put_linea_actualiza_propietario() -> None:
    uow = FakeUnitOfWork()
    uow.lineas.seed(nro_linea="22110001")
    client = _client_con_uow(uow)

    resp = client.put("/lineas/1", json={"propietario": "Propietario Nuevo"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == 1
    assert body["propietario"] == "Propietario Nuevo"
    assert uow.lineas.get_x_id(1).propietario == "Propietario Nuevo"


def test_put_linea_inexistente_devuelve_404() -> None:
    resp = _client_con_uow(FakeUnitOfWork()).put(
        "/lineas/99", json={"propietario": "Propietario Nuevo"}
    )

    assert resp.status_code == 404


def test_delete_linea_es_idempotente() -> None:
    uow = FakeUnitOfWork()
    uow.lineas.seed(nro_linea="22110001")
    client = _client_con_uow(uow)

    assert client.delete("/lineas/22110001").status_code == 204
    assert uow.lineas.get_x_keys(nro_linea="22110001") is None
    assert client.delete("/lineas/22110001").status_code == 204


# --- cobranzas: POST / PUT (sin DELETE) -----------------------------------


def test_post_cobranza_crea_y_devuelve_201() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).post(
        "/cobranzas",
        json={"cod_cobranza": "COB_05", "descripcion": "Cobranza nueva"},
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["cod_cobranza"] == "COB_05"
    assert body["cobranza"] == "Cobranza nueva"
    assert uow.cobranzas.get_x_keys(cod_cobranza="COB_05") is not None


def test_post_cobranza_duplicada_devuelve_409() -> None:
    client = _client_con_uow(FakeUnitOfWork())
    payload = {"cod_cobranza": "COB_05", "descripcion": "Cobranza nueva"}
    assert client.post("/cobranzas", json=payload).status_code == 201

    assert client.post("/cobranzas", json=payload).status_code == 409


def test_put_cobranza_actualiza_descripcion() -> None:
    uow = FakeUnitOfWork()
    uow.cobranzas.seed("COB_05", descripcion="Cobranza vieja")
    client = _client_con_uow(uow)

    resp = client.put("/cobranzas/1", json={"descripcion": "Cobranza nueva"})

    assert resp.status_code == 200
    assert resp.json()["cobranza"] == "Cobranza nueva"
    assert uow.cobranzas.get_x_id(1).cobranza == "Cobranza nueva"


def test_put_cobranza_inexistente_devuelve_404() -> None:
    resp = _client_con_uow(FakeUnitOfWork()).put(
        "/cobranzas/99", json={"descripcion": "Cobranza nueva"}
    )

    assert resp.status_code == 404


def test_put_cobranza_descripcion_corta_devuelve_422() -> None:
    resp = _client_con_uow(FakeUnitOfWork()).put(
        "/cobranzas/1", json={"descripcion": "ab"}
    )

    assert resp.status_code == 422


def test_delete_cobranza_no_esta_expuesto() -> None:
    """S2: EliminarCobranzaUseCase no existe, así que no hay verbo DELETE."""
    uow = FakeUnitOfWork()
    uow.cobranzas.seed("COB_05")

    resp = _client_con_uow(uow).delete("/cobranzas/COB_05")

    assert resp.status_code == 405
    assert uow.cobranzas.get_x_keys(cod_cobranza="COB_05") is not None


# --- detalle de cobranza: equipos (form→form) -----------------------------


def _uow_con_equipo() -> tuple[FakeUnitOfWork, EquipoEntity]:
    uow = FakeUnitOfWork()
    uow.cobranzas.seed("COB_05", descripcion="Segurometal")
    equipo = uow.cobranzas.seed_equipo(
        "COB_05",
        nro_linea="3416534986",
        descripcion="Motorola E13 64GB",
        condicion=CondicionEnum.SM,
        cant_cuotas=6,
        aniomes_primera_cuota=202406,
        valor_bruto=199999.3,
    )
    return uow, equipo


def test_detalle_cobranza_equipos_expone_equipo_id() -> None:
    """S6/T8: el detalle expone el id del equipo, clave del link form→form.

    ``nro_serie`` no sirve como clave: es opcional (y está vacío en la data
    real) mientras que ``equipo_id`` identifica de forma unívoca la fila.
    """
    uow, equipo = _uow_con_equipo()

    resp = _client_con_uow(uow).get("/cobranzas/COB_05/equipos")

    assert resp.status_code == 200
    assert resp.json()[0]["equipo_id"] == equipo.id


def test_detalle_cobranza_equipos_conserva_sus_campos() -> None:
    """El campo agregado no altera los que el detalle ya devolvía."""
    uow, _ = _uow_con_equipo()

    fila = _client_con_uow(uow).get("/cobranzas/COB_05/equipos").json()[0]

    assert fila["nro_linea"] == "3416534986"
    assert fila["descripcion"] == "Motorola E13 64GB"
    assert fila["condicion"] == "SM"
    assert fila["cant_cuotas"] == 6
    assert fila["primera_cuota"] == 202406
    assert fila["valor_bruto"] == 199999.3


# --- gate de autenticación en escritura -----------------------------------


def test_escritura_sin_token_devuelve_401() -> None:
    client = TestClient(create_app())

    assert (
        client.post(
            "/conceptos", json={"id_concepto": "CON01", "descripcion": "Abono"}
        ).status_code
        == 401
    )
