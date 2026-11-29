"""Tests del endpoint de importación de ciclo (`POST /ciclos/importar`).

No tocan la base: se inyecta el `FakeUnitOfWork` en memoria de
`tests/application/fakes.py` (soporta el flujo completo del import de ciclo)
y un usuario autenticado falso, admin o común según el caso. El archivo es un
`.gz` real armado en memoria con el formato del CSV de Claro.
"""

import gzip

from fastapi.testclient import TestClient

from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.infrastructure.config import Settings
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.schemas.ciclos import ImportarCicloResponse
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork

HEADER = (
    "CUENTA;NRO_FACTURA;DESC_FACTURA;INICIO_CICLO;FIN_CICLO;LINEA;ID_PLAN;"
    "ID_CONCEPTO;DESCRIPCION_CONCEPTO;FIN_BONIFICACION;CANTIDAD;MONTO_NETO;"
    "MONTO_IMPUESTOS;MONTO_TOTAL\r\n"
)


def _fila(
    cuenta: str = "317695922",
    nro: str = "376246",
    desc: str = "Factura",
    inicio: str = "02/01/2024",
    fin: str = "01/02/2024",
    linea: str = "2634719032",
    plan: str = "PC93R",
    concepto: str = "5GCDA",
    descripcion: str = "5 GB Internet",
    fin_bonif: str = "",
    cantidad: str = "30",
    neto: str = "4450",
    imp: str = "934,5",
    total: str = "5384,5",
) -> str:
    """Una fila de datos con el shape real: 14 campos y un ';' final."""
    vals = [
        cuenta,
        nro,
        desc,
        inicio,
        fin,
        linea,
        plan,
        concepto,
        descripcion,
        fin_bonif,
        cantidad,
        neto,
        imp,
        total,
    ]
    return '"' + '";"'.join(vals) + '";\r\n'


def _gz(*filas: str) -> bytes:
    """Comprime el CSV completo (header + filas) en latin-1."""
    return gzip.compress((HEADER + "".join(filas)).encode("latin-1"))


def _usuario(role: str = "admin") -> UsuarioEntity:
    return UsuarioEntity(
        id=1, username="admin", password_hash="x", role=role, active=True
    )


def _client(uow: FakeUnitOfWork, role: str = "admin") -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = lambda: _usuario(role)
    return TestClient(app)


def _archivo(contenido: bytes) -> dict:
    return {"archivo": ("ciclo.csv.gz", contenido, "application/gzip")}


def test_importar_archivo_mayor_al_limite_devuelve_413(monkeypatch) -> None:
    monkeypatch.setattr(Settings, "import_max_bytes", 64)
    uow = FakeUnitOfWork()
    client = _client(uow)

    resp = client.post("/ciclos/importar", files=_archivo(_gz(_fila())))

    assert resp.status_code == 413
    assert uow.commit_count == 0
    assert uow.ciclos.get_x_keys(2024, 1) is None


def test_importar_gz_valido_devuelve_200_con_los_conteos() -> None:
    uow = FakeUnitOfWork()
    client = _client(uow)

    resp = client.post("/ciclos/importar", files=_archivo(_gz(_fila())))

    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == set(ImportarCicloResponse.model_fields)
    respuesta = ImportarCicloResponse(**body)
    ciclo = uow.ciclos.get_x_keys(2024, 1)
    assert ciclo is not None
    assert respuesta.ciclo_id == ciclo.id
    assert respuesta.facturas == 1
    assert respuesta.conceptos == 1
    assert respuesta.planes == 1
    assert respuesta.lineas == 1
    assert respuesta.consumos == 1
    assert respuesta.cargos == 0
    assert respuesta.reemplazado is False
    assert uow.commit_count == 1


def test_importar_forzar_reemplazo_como_usuario_comun_devuelve_403() -> None:
    uow = FakeUnitOfWork()
    client = _client(uow, role="user")

    resp = client.post(
        "/ciclos/importar",
        params={"forzar_reemplazo": "true"},
        files=_archivo(_gz(_fila())),
    )

    assert resp.status_code == 403
    assert resp.json() == {"detail": "Solo administradores pueden reemplazar un ciclo"}
    # Nada se importó ni se commiteó: el gate corta antes del caso de uso
    assert uow.commit_count == 0
    assert uow.ciclos.get_x_keys(2024, 1) is None
    assert uow.consumo_lineas.creados == []


def test_importar_admin_forzar_reemplazo_devuelve_reemplazado_true() -> None:
    uow = FakeUnitOfWork()
    client = _client(uow)
    primero = client.post("/ciclos/importar", files=_archivo(_gz(_fila())))
    assert primero.status_code == 200

    resp = client.post(
        "/ciclos/importar",
        params={"forzar_reemplazo": "true"},
        files=_archivo(_gz(_fila())),
    )

    assert resp.status_code == 200
    assert resp.json()["reemplazado"] is True
    assert resp.json()["consumos"] == 1
    assert len(uow.consumo_lineas.creados) == 1


def test_importar_sin_archivo_devuelve_422() -> None:
    uow = FakeUnitOfWork()
    client = _client(uow)

    resp = client.post("/ciclos/importar")

    assert resp.status_code == 422
    assert uow.commit_count == 0


def test_importar_sin_token_devuelve_401() -> None:
    resp = TestClient(create_app()).post(
        "/ciclos/importar", files=_archivo(_gz(_fila()))
    )

    assert resp.status_code == 401


def test_importar_archivo_igual_al_limite_devuelve_200(monkeypatch) -> None:
    """El límite es inclusivo: un archivo exactamente de max_bytes se acepta."""
    contenido = _gz(_fila())
    monkeypatch.setattr(Settings, "import_max_bytes", len(contenido))
    uow = FakeUnitOfWork()
    client = _client(uow)

    resp = client.post("/ciclos/importar", files=_archivo(contenido))

    assert resp.status_code == 200
    assert uow.commit_count == 1
