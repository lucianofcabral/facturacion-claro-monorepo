"""Tests de los endpoints de resumen por línea de cobranzas de un ciclo.

No tocan la base: se inyecta el `FakeUnitOfWork` en memoria de
`tests/application/fakes.py` ya seedeado con un cierre vigente, su planilla
"general" y el snapshot persistido (mismas filas que el seed de dev: un
código por cobranza COB_01..COB_04).
"""

from fastapi.testclient import TestClient

from fact_claro_api.application.use_cases.datasets import COLUMNAS_DATASET_GENERAL
from fact_claro_api.application.use_cases.resumen import COLUMNAS_RESUMEN_LINEA
from fact_claro_api.domain.dto.create import DatasetCreate
from fact_claro_api.domain.entities import PlanillaEntity, UsuarioEntity
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork

COBRANZAS_SEED = ("COB_01", "COB_02", "COB_03", "COB_04")


def _fila_snapshot(nro_linea: str, cod_cobranza: str, cobranza: str) -> dict:
    """Fila del snapshot "general" con el shape que persiste CerrarCicloUseCase."""
    return {
        "Nro Linea": nro_linea,
        "Cod Cobranza": cod_cobranza,
        "Cobranza": cobranza,
        "Condicion": "P",
        "Propietario": f"Propietario {cod_cobranza}",
        "Usuario": f"Usuario {cod_cobranza}",
        "Monto Neto": 100.0,
        "Monto Impuestos": 21.0,
        "Monto Total": 121.0,
        "Equipos": 1,
        "Monto Cuota Neto": 50.0,
        "Monto Cuota Impuestos": 10.5,
        "Monto Cuota Total": 60.5,
    }


def _uow_con_snapshot() -> FakeUnitOfWork:
    """UoW falso con ciclo 1 + cierre vigente + snapshot de la planilla general."""
    uow = FakeUnitOfWork()
    ciclo = uow.ciclos.seed(2025, 11)
    cierre = uow.cierres.seed(ciclo, vigente=True)
    planilla = uow.planillas.seed(
        PlanillaEntity(id=1, nombre="general", descripcion="Dataset general por linea")
    )
    uow.datasets.add(
        DatasetCreate(
            cierre_id=cierre.id,
            planilla_id=planilla.id,
            datos={
                "columnas": COLUMNAS_DATASET_GENERAL,
                "filas": [
                    _fila_snapshot(f"112233440{cod[-1]}", cod, f"Cobranza {cod}")
                    for cod in COBRANZAS_SEED
                ],
            },
        )
    )
    return uow


def _client(uow: FakeUnitOfWork) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = lambda: UsuarioEntity(
        id=1, username="admin", password_hash="x", role="admin", active=True
    )
    return TestClient(app)


def test_resumen_devuelve_filas_de_las_cobranzas_seleccionadas() -> None:
    client = _client(_uow_con_snapshot())

    resp = client.get(
        "/ciclos/1/resumen",
        params=[("cod_cobranzas", "COB_01"), ("cod_cobranzas", "COB_02")],
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["columnas"] == COLUMNAS_RESUMEN_LINEA
    assert [fila["Cobranza"] for fila in body["filas"]] == [
        "Cobranza COB_01",
        "Cobranza COB_02",
    ]
    assert body["filas"][0] == {
        "Nro Linea": "1122334401",
        "Propietario": "Propietario COB_01",
        "Usuario": "Usuario COB_01",
        "Cobranza": "Cobranza COB_01",
        "Monto Bruto": 121.0,
        "Cant. Cuotas Equipos": 1,
        "Importe Bruto Cuotas": 60.5,
    }


def test_resumen_acepta_cod_cobranzas_separados_por_comas() -> None:
    client = _client(_uow_con_snapshot())

    resp = client.get("/ciclos/1/resumen", params={"cod_cobranzas": "COB_03,COB_04"})

    assert resp.status_code == 200
    assert [fila["Cobranza"] for fila in resp.json()["filas"]] == [
        "Cobranza COB_03",
        "Cobranza COB_04",
    ]


def test_resumen_sin_cobranzas_devuelve_sin_filas() -> None:
    client = _client(_uow_con_snapshot())

    resp = client.get("/ciclos/1/resumen")

    assert resp.status_code == 200
    assert resp.json() == {"columnas": COLUMNAS_RESUMEN_LINEA, "filas": []}


def test_resumen_cobranzas_devuelve_el_snapshot_ordenado() -> None:
    client = _client(_uow_con_snapshot())

    resp = client.get("/ciclos/1/resumen/cobranzas")

    assert resp.status_code == 200
    assert resp.json() == [
        {"cod_cobranza": cod, "cobranza": f"Cobranza {cod}"} for cod in COBRANZAS_SEED
    ]


def test_resumen_sin_token_devuelve_401() -> None:
    client = TestClient(create_app())

    assert client.get("/ciclos/1/resumen").status_code == 401


def test_resumen_cobranzas_sin_token_devuelve_401() -> None:
    client = TestClient(create_app())

    assert client.get("/ciclos/1/resumen/cobranzas").status_code == 401
