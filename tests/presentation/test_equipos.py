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


def _seed_linea_y_cobranza(uow: FakeUnitOfWork) -> tuple[int, int]:
    cobranza = uow.cobranzas.seed("COB01", "Cobranza 1")
    linea = uow.lineas.seed(nro_linea="1122334455")
    return linea.id, cobranza.id


def _payload_equipo(linea_id: int, cobranza_id: int, **overrides) -> dict:
    datos = {
        "linea_id": linea_id,
        "descripcion": "iPhone 15",
        "nro_serie": "SN123",
        "cobranza_id": cobranza_id,
        "condicion": "SM",
        "aniomes_primera_cuota": 202601,
        "valor_equipo_neto": 300.0,
        "valor_equipo_impuestos": 63.0,
        "valor_equipo_bruto": 363.0,
        "cant_cuotas": 3,
    }
    datos.update(overrides)
    return datos


def test_post_equipo_con_cant_cuotas_genera_cuotas_uniformes() -> None:
    uow = FakeUnitOfWork()
    linea_id, cobranza_id = _seed_linea_y_cobranza(uow)
    for mes in (1, 2, 3):
        uow.ciclos.seed(2026, mes)
    client = _client_con_uow(uow)

    resp = client.post("/equipos", json=_payload_equipo(linea_id, cobranza_id))

    assert resp.status_code == 201
    cuerpo = resp.json()
    assert cuerpo["cant_cuotas"] == 3
    assert cuerpo["aniomes_ultima_cuota"] == 202603

    cuotas = client.get(f"/equipos/{cuerpo['id']}/cuotas").json()
    assert [c["nro_cuota"] for c in cuotas] == [1, 2, 3]
    assert [c["ciclo"] for c in cuotas] == [202601, 202602, 202603]
    assert [c["neto"] for c in cuotas] == [100.0, 100.0, 100.0]
    assert [c["impuestos"] for c in cuotas] == [21.0, 21.0, 21.0]
    assert [c["bruto"] for c in cuotas] == [121.0, 121.0, 121.0]


def test_post_equipo_division_no_exacta_ajusta_la_primera_cuota() -> None:
    uow = FakeUnitOfWork()
    linea_id, cobranza_id = _seed_linea_y_cobranza(uow)
    for mes in (1, 2, 3):
        uow.ciclos.seed(2026, mes)
    client = _client_con_uow(uow)

    resp = client.post(
        "/equipos",
        json=_payload_equipo(
            linea_id,
            cobranza_id,
            valor_equipo_neto=100.0,
            valor_equipo_impuestos=21.01,
            valor_equipo_bruto=121.01,
        ),
    )

    assert resp.status_code == 201
    cuerpo = resp.json()
    assert cuerpo["cant_cuotas"] == 3
    assert cuerpo["aniomes_ultima_cuota"] == 202603

    cuotas = client.get(f"/equipos/{cuerpo['id']}/cuotas").json()
    assert [c["nro_cuota"] for c in cuotas] == [1, 2, 3]
    # La cuota 1 absorbe el resto y la suma cuadra exacto con el total.
    assert [c["neto"] for c in cuotas] == [33.34, 33.33, 33.33]
    assert [c["impuestos"] for c in cuotas] == [7.01, 7.0, 7.0]
    assert [c["bruto"] for c in cuotas] == [40.35, 40.33, 40.33]
    assert round(sum(c["neto"] for c in cuotas), 2) == 100.00
    assert round(sum(c["impuestos"] for c in cuotas), 2) == 21.01
    assert round(sum(c["bruto"] for c in cuotas), 2) == 121.01


def test_post_equipo_con_cuotas_editadas_usa_esos_montos() -> None:
    uow = FakeUnitOfWork()
    linea_id, cobranza_id = _seed_linea_y_cobranza(uow)
    for mes in (1, 2, 3):
        uow.ciclos.seed(2026, mes)
    client = _client_con_uow(uow)

    resp = client.post(
        "/equipos",
        json=_payload_equipo(
            linea_id,
            cobranza_id,
            cant_cuotas=None,
            cuotas=[
                {
                    "monto_cuota_neto": 90.0,
                    "monto_cuota_impuestos": 18.9,
                    "monto_cuota_bruto": 108.9,
                },
                {
                    "monto_cuota_neto": 105.0,
                    "monto_cuota_impuestos": 22.05,
                    "monto_cuota_bruto": 127.05,
                },
                {
                    "monto_cuota_neto": 105.0,
                    "monto_cuota_impuestos": 22.05,
                    "monto_cuota_bruto": 127.05,
                },
            ],
        ),
    )

    assert resp.status_code == 201
    cuerpo = resp.json()
    assert cuerpo["cant_cuotas"] == 3
    assert cuerpo["aniomes_ultima_cuota"] == 202603

    cuotas = client.get(f"/equipos/{cuerpo['id']}/cuotas").json()
    assert [c["nro_cuota"] for c in cuotas] == [1, 2, 3]
    assert [c["ciclo"] for c in cuotas] == [202601, 202602, 202603]
    assert [c["neto"] for c in cuotas] == [90.0, 105.0, 105.0]
    assert [c["impuestos"] for c in cuotas] == [18.9, 22.05, 22.05]
    assert [c["bruto"] for c in cuotas] == [108.9, 127.05, 127.05]


def test_post_equipo_sin_ciclo_futuro_422() -> None:
    uow = FakeUnitOfWork()
    linea_id, cobranza_id = _seed_linea_y_cobranza(uow)
    uow.ciclos.seed(2026, 1)

    resp = _client_con_uow(uow).post(
        "/equipos", json=_payload_equipo(linea_id, cobranza_id)
    )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "No existe ciclo para aniomes_cuota=202602"
    assert uow.equipos.get_equipos() == []


def test_post_equipo_sin_cant_cuotas_no_genera_cuotas() -> None:
    uow = FakeUnitOfWork()
    linea_id, cobranza_id = _seed_linea_y_cobranza(uow)

    resp = _client_con_uow(uow).post(
        "/equipos",
        json=_payload_equipo(
            linea_id,
            cobranza_id,
            cant_cuotas=None,
            valor_equipo_neto=None,
            valor_equipo_impuestos=None,
            valor_equipo_bruto=None,
        ),
    )

    assert resp.status_code == 201
    cuerpo = resp.json()
    assert cuerpo["cant_cuotas"] is None
    assert cuerpo["aniomes_ultima_cuota"] is None
    assert uow.cuota_equipos.get_cuotas(equipo_id=cuerpo["id"]) == []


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


def _seed_equipo_recalculo(
    uow: FakeUnitOfWork,
    *,
    neto: float = 300.01,
    impuestos: float = 63.0,
    bruto: float = 363.01,
    aniomes: tuple[int, ...] = (202601, 202602, 202603),
    cerrados: tuple[int, ...] = (202601,),
) -> int:
    """Equipo con totales, una cuota por ciclo y los cierres vigentes dados."""
    equipo = EquipoEntity(
        id=1,
        linea=LineaEntity(id=1, nro_linea="1122334455"),
        descripcion="iPhone 15",
        cobranza=CobranzaEntity(id=1, cod_cobranza="COB01"),
        condicion=CondicionEnum.NO_EXISTE,
        aniomes_primera_cuota=202601,
        cant_cuotas=len(aniomes),
        valor_equipo_neto=neto,
        valor_equipo_impuestos=impuestos,
        valor_equipo_bruto=bruto,
    )
    uow.equipos.set_directo(equipo)
    ciclos = {am: uow.ciclos.seed(am // 100, am % 100) for am in aniomes}
    for nro_cuota, am in enumerate(aniomes, start=1):
        uow.cuota_equipos.add(
            CuotaEquipoCreate(
                equipo_id=equipo.id,
                ciclo_id=ciclos[am].id,
                cobranza_id=1,
                condicion=CondicionEnum.NO_EXISTE,
                nro_cuota=nro_cuota,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )
        )
    for am in cerrados:
        uow.cierres.seed(ciclos[am], vigente=True)
    return equipo.id


def test_post_recalcular_cuotas_200_con_lista() -> None:
    uow = FakeUnitOfWork()
    equipo_id = _seed_equipo_recalculo(uow)

    resp = _client_con_uow(uow).post(f"/equipos/{equipo_id}/cuotas/recalcular")

    assert resp.status_code == 200
    body = resp.json()
    assert [c["ciclo"] for c in body] == [202601, 202602, 202603]
    assert [c["nro_cuota"] for c in body] == [1, 2, 3]
    assert [c["pagada"] for c in body] == [True, False, False]
    assert [c["cant_cuotas"] for c in body] == [3, 3, 3]
    assert [c["neto"] for c in body] == [100.0, 100.01, 100.0]
    assert [c["bruto"] for c in body] == [121.0, 121.01, 121.0]


def test_post_recalcular_cuotas_restante_negativo_422() -> None:
    uow = FakeUnitOfWork()
    equipo_id = _seed_equipo_recalculo(uow, neto=50.0, impuestos=10.5, bruto=60.5)
    client = _client_con_uow(uow)

    resp = client.post(f"/equipos/{equipo_id}/cuotas/recalcular")

    assert resp.status_code == 422
    assert "negativo" in resp.json()["detail"]
    # Ninguna cuota cambió.
    cuotas = client.get(f"/equipos/{equipo_id}/cuotas").json()
    assert [c["neto"] for c in cuotas] == [100.0, 100.0, 100.0]
    assert [c["bruto"] for c in cuotas] == [121.0, 121.0, 121.0]


def test_post_recalcular_cuotas_sin_no_pagadas_422() -> None:
    uow = FakeUnitOfWork()
    equipo_id = _seed_equipo_recalculo(uow, cerrados=(202601, 202602, 202603))

    resp = _client_con_uow(uow).post(f"/equipos/{equipo_id}/cuotas/recalcular")

    assert resp.status_code == 422
    assert "no pagadas" in resp.json()["detail"]


def test_post_recalcular_cuotas_equipo_inexistente_404() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).post("/equipos/999/cuotas/recalcular")

    assert resp.status_code == 404


def test_delete_equipo_cuota_204() -> None:
    uow = FakeUnitOfWork()
    equipo = _seed_equipo_completo(uow)
    ciclo = uow.ciclos.seed(2026, 3)
    _seed_cuota(uow, equipo.id, ciclo.id)

    resp = _client_con_uow(uow).delete(f"/equipos/{equipo.id}/cuotas/{ciclo.id}")

    assert resp.status_code == 204
    assert uow.cuota_equipos.get_x_id(equipo.id, ciclo.id) is None


def _seed_equipo_para_guardar(
    uow: FakeUnitOfWork, ams: tuple[int, ...] = (202601, 202602, 202603, 202604)
) -> tuple[int, dict[int, object]]:
    """Equipo completo con una cuota por ciclo y 202601/202602 pagadas."""
    equipo = _seed_equipo_completo(uow)
    ciclos = {am: uow.ciclos.seed(am // 100, am % 100) for am in ams}
    for nro_cuota, am in enumerate(ams, start=1):
        uow.cuota_equipos.add(
            CuotaEquipoCreate(
                equipo_id=equipo.id,
                ciclo_id=ciclos[am].id,
                cobranza_id=1,
                condicion=CondicionEnum.NO_EXISTE,
                nro_cuota=nro_cuota,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )
        )
    for am in (202601, 202602):
        if am in ciclos:
            uow.cierres.seed(ciclos[am], vigente=True)
    return equipo.id, ciclos


def _item_guardar(ciclo_id: int, **montos) -> dict:
    item = {
        "ciclo_id": ciclo_id,
        "monto_cuota_neto": 100.0,
        "monto_cuota_impuestos": 21.0,
        "monto_cuota_bruto": 121.0,
    }
    item.update(montos)
    return item


def test_put_guardar_cuotas_reemplaza_no_pagadas_200_ordenado() -> None:
    uow = FakeUnitOfWork()
    _, ciclos = _seed_equipo_para_guardar(
        uow, ams=(202601, 202602, 202603, 202604, 202605, 202607)
    )
    client = _client_con_uow(uow)

    resp = client.put(
        "/equipos/1/cuotas",
        json=[
            _item_guardar(
                ciclos[202607].id,
                monto_cuota_neto=111.11,
                monto_cuota_impuestos=2.22,
                monto_cuota_bruto=113.33,
            ),
            _item_guardar(ciclos[202603].id),
            _item_guardar(
                ciclos[202605].id,
                monto_cuota_neto=90.0,
                monto_cuota_impuestos=18.9,
                monto_cuota_bruto=108.9,
            ),
        ],
    )

    assert resp.status_code == 200
    body = resp.json()
    assert [c["ciclo"] for c in body] == [202601, 202602, 202603, 202605, 202607]
    assert [c["nro_cuota"] for c in body] == [1, 2, 3, 4, 5]
    assert [c["pagada"] for c in body] == [True, True, False, False, False]
    assert [c["cant_cuotas"] for c in body] == [5] * 5
    assert [c["neto"] for c in body] == [100.0, 100.0, 100.0, 90.0, 111.11]
    assert [c["impuestos"] for c in body] == [21.0, 21.0, 21.0, 18.9, 2.22]
    assert [c["bruto"] for c in body] == [121.0, 121.0, 121.0, 108.9, 113.33]
    # El detalle del GET coincide con lo devuelto por el PUT.
    assert client.get("/equipos/1/cuotas").json() == body


def test_put_guardar_cuotas_ciclo_cerrado_422_y_nada_cambia() -> None:
    uow = FakeUnitOfWork()
    _, ciclos = _seed_equipo_para_guardar(uow)
    client = _client_con_uow(uow)

    resp = client.put("/equipos/1/cuotas", json=[_item_guardar(ciclos[202601].id)])

    assert resp.status_code == 422
    assert "cierre vigente" in resp.json()["detail"]
    cuotas = client.get("/equipos/1/cuotas").json()
    assert [c["ciclo"] for c in cuotas] == [202601, 202602, 202603, 202604]
    assert [c["nro_cuota"] for c in cuotas] == [1, 2, 3, 4]
    assert [c["neto"] for c in cuotas] == [100.0] * 4


def test_put_guardar_cuotas_ciclo_duplicado_422() -> None:
    uow = FakeUnitOfWork()
    _, ciclos = _seed_equipo_para_guardar(uow)
    client = _client_con_uow(uow)

    resp = client.put(
        "/equipos/1/cuotas",
        json=[_item_guardar(ciclos[202603].id), _item_guardar(ciclos[202603].id)],
    )

    assert resp.status_code == 422
    assert "repetido" in resp.json()["detail"]
    assert len(client.get("/equipos/1/cuotas").json()) == 4


def test_put_guardar_cuotas_monto_negativo_422() -> None:
    uow = FakeUnitOfWork()
    _, ciclos = _seed_equipo_para_guardar(uow)
    client = _client_con_uow(uow)

    resp = client.put(
        "/equipos/1/cuotas",
        json=[_item_guardar(ciclos[202603].id, monto_cuota_bruto=-1.0)],
    )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Los montos de la cuota no pueden ser negativos"
    cuotas = client.get("/equipos/1/cuotas").json()
    assert [c["bruto"] for c in cuotas] == [121.0] * 4


def test_put_guardar_cuotas_equipo_inexistente_404() -> None:
    uow = FakeUnitOfWork()

    resp = _client_con_uow(uow).put("/equipos/999/cuotas", json=[])

    assert resp.status_code == 404
