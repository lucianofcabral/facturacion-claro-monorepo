"""Tests de los endpoints del hub de ciclo (T7 del feature ciclo-hub).

No tocan la base: se inyecta el `FakeUnitOfWork` en memoria de
`tests/application/fakes.py` en `get_uow` y un usuario autenticado falso en
`get_current_user`, igual que `tests/presentation/test_resumen.py` y
`tests/presentation/test_catalogos.py`. Cubren el cableado de cada endpoint
nuevo (`/ciclos/{id}/cierre`, `/asiento`, `/documentos`, `/exportar/{tipo}`,
`/cuotas` y `/consumos/{resumen,detalle}`), los status (200/201/404/422) y
las cabeceras de las descargas.
"""

import hashlib
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from fact_claro_api.application.use_cases.datasets import COLUMNAS_DATASET_GENERAL
from fact_claro_api.domain.domain_enums import CondicionEnum, TipoFacturaEnum
from fact_claro_api.domain.dto.create import DatasetCreate, DocumentoCreate
from fact_claro_api.domain.entities import (
    CicloEntity,
    CobranzaEntity,
    ConceptoEntity,
    ConsumoLineaEntity,
    CuotaEquipoEntity,
    EquipoEntity,
    FacturaEntity,
    LineaEntity,
    PlanEntity,
    PlanillaEntity,
    UsuarioEntity,
)
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.main import create_app
from fact_claro_api.presentation.security import get_current_user
from tests.application.fakes import FakeUnitOfWork

CICLO_ID = 1
ANIO_MES = 202610


# --- helpers ----------------------------------------------------------------


def _usuario() -> UsuarioEntity:
    return UsuarioEntity(
        id=1, username="admin", password_hash="x", role="admin", active=True
    )


def _uow() -> FakeUnitOfWork:
    """UoW con el ciclo 2026-10 ya seedeado (id 1)."""
    uow = FakeUnitOfWork()
    uow.ciclos.seed(2026, 10)
    return uow


def _client(uow: FakeUnitOfWork) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_current_user] = _usuario
    return TestClient(app)


def _documento(
    uow: FakeUnitOfWork,
    ciclo_id: int,
    *,
    contenido: bytes = b"%PDF-1.4 contenido",
    nombre: str = "nota.pdf",
    cierre_id: int | None = None,
):
    return uow.documentos.add(
        DocumentoCreate(
            document_hash=hashlib.sha256(contenido).hexdigest(),
            ciclo_id=ciclo_id,
            cierre_id=cierre_id,
            tipo="pdf",
            nombre=nombre,
            tamanio=len(contenido),
            contenido=contenido,
            mime="application/pdf",
            descripcion="",
        )
    )


def _cuota(
    uow: FakeUnitOfWork,
    ciclo: CicloEntity,
    *,
    nro_linea: str,
    nro_cuota: int,
) -> CuotaEquipoEntity:
    """Seed de una cuota con equipo y línea resueltos.

    Se inserta la entidad directo en `cuota_equipos._por_clave` (mismo
    patrón de seed interno que usan otros tests del repo) porque el
    `add(CuotaEquipoCreate(...))` del fake no propaga `condicion` a la
    entidad y acá se quiere ver la condición en la respuesta.
    """
    equipo = EquipoEntity(
        id=len(uow.cuota_equipos._por_clave) + 1,
        linea=LineaEntity(
            id=len(uow.cuota_equipos._por_clave) + 1, nro_linea=nro_linea
        ),
        descripcion="Equipo de prueba",
        aniomes_primera_cuota=202501,
        cant_cuotas=12,
    )
    cuota = CuotaEquipoEntity(
        equipo=equipo,
        ciclo=ciclo,
        nro_cuota=nro_cuota,
        condicion=CondicionEnum.SM,
        monto_cuota_neto=100.0,
        monto_cuota_impuestos=21.0,
        monto_cuota_bruto=121.0,
    )
    uow.cuota_equipos._por_clave[(equipo.id, ciclo.id)] = cuota
    return cuota


def _consumo(
    uow: FakeUnitOfWork,
    consumo_id: int,
    linea: LineaEntity,
    ciclo: CicloEntity,
    *,
    plan: PlanEntity | None = None,
    concepto: ConceptoEntity | None = None,
    neto: float = 10.0,
    impuestos: float = 2.0,
    bruto: float = 12.0,
) -> ConsumoLineaEntity:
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
            concepto=concepto or ConceptoEntity(id=1, id_concepto="C01"),
            plan=plan,
            cantidad=1.0,
            monto_neto=neto,
            monto_impuestos=impuestos,
            monto_bruto=bruto,
        )
    )


def _raw_asiento() -> dict:
    return {
        "neto_consumos": 100,
        "imint": 10,
        "iva21_neto": 1000,
        "iva27_neto": 0,
        "iva10_5_neto": 0,
        "iibb": 5,
        "sm_cuotas_imp": 21,
        "sm_lineas_imp": 42,
    }


def _raw_factura() -> dict:
    return {
        "nro_factura": "910476",
        "consumo_movil": 5000,
        "consumo_fijo": 300,
        "cargo_neto": -7500,
        "cargo_imp": -1575,
        "cargo_bruto": -9075,
        "iva27_neto": 0,
        "iva21_neto": 1000,
        "iva10_5_neto": 0,
        "imint": 100,
        "cuota_equipos_bruto": 900,
        "cuota_equipos_neto": 850,
        "cuota_equipos_imp": 50,
        "cuota_smm_bruto": 600,
        "cuota_smm_neto": 550,
        "cuota_smm_imp": 50,
        "total_s_factura": -720,
    }


# --- GET/POST /ciclos/{id}/cierre -------------------------------------------


def test_get_cierre_sin_cierre_devuelve_null() -> None:
    resp = _client(_uow()).get(f"/ciclos/{CICLO_ID}/cierre")

    assert resp.status_code == 200
    assert resp.json() is None


def test_get_cierre_devuelve_el_cierre_vigente() -> None:
    uow = _uow()
    cierre = uow.cierres.seed(uow.ciclos.get_x_id(CICLO_ID), vigente=True)

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/cierre")

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == cierre.id
    assert body["vigente"] is True
    assert body["ciclo"]["id"] == CICLO_ID
    assert body["ciclo"]["anio_mes"] == ANIO_MES
    assert body["fecha_cierre"] == cierre.fecha_cierre.isoformat()


def test_get_cierre_de_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get("/ciclos/999/cierre")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


def test_post_cierre_crea_el_cierre_vigente_con_su_snapshot() -> None:
    uow = _uow()

    resp = _client(uow).post(f"/ciclos/{CICLO_ID}/cierre")

    assert resp.status_code == 201
    body = resp.json()
    assert body["vigente"] is True
    assert body["ciclo"]["id"] == CICLO_ID
    vigente = uow.cierres.get_cierre_vigente(CICLO_ID)
    assert vigente is not None
    assert vigente.id == body["id"]
    # El cierre persiste el snapshot de las seis planillas.
    assert len(uow.datasets.get_datasets()) == 6


def test_post_cierre_desmarca_el_cierre_previo() -> None:
    uow = _uow()
    previo = uow.cierres.seed(uow.ciclos.get_x_id(CICLO_ID), vigente=True)

    resp = _client(uow).post(f"/ciclos/{CICLO_ID}/cierre")

    assert resp.status_code == 201
    assert resp.json()["id"] != previo.id
    assert uow.cierres.get_cierre_x_id(previo.id).vigente is False


def test_post_cierre_de_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).post("/ciclos/999/cierre")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


def test_delete_cierre_reabre_el_ciclo() -> None:
    uow = _uow()
    cierre = uow.cierres.seed(uow.ciclos.get_x_id(CICLO_ID), vigente=True)

    resp = _client(uow).delete(f"/ciclos/{CICLO_ID}/cierre")

    assert resp.status_code == 204
    assert uow.cierres.get_cierre_vigente(CICLO_ID) is None
    assert uow.cierres.get_cierre_x_id(cierre.id).vigente is False


def test_delete_cierre_sin_cierre_vigente_devuelve_400() -> None:
    resp = _client(_uow()).delete(f"/ciclos/{CICLO_ID}/cierre")

    assert resp.status_code == 400
    assert resp.json() == {
        "detail": f"El ciclo id={CICLO_ID} no tiene un cierre vigente"
    }


# --- POST /ciclos/{id}/asiento ----------------------------------------------


def test_post_asiento_devuelve_el_pdf_del_cierre() -> None:
    uow = _uow()
    cierre = uow.cierres.seed(uow.ciclos.get_x_id(CICLO_ID), vigente=True)
    uow.datasets.seed_asiento(_raw_asiento())

    resp = _client(uow).post(f"/ciclos/{CICLO_ID}/asiento")

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="asiento_202610.pdf"'
    )
    assert resp.content.startswith(b"%PDF")
    documentos = uow.documentos.get_x_cierre(cierre.id)
    assert [d.nombre for d in documentos] == ["asiento_202610.pdf"]


def test_post_asiento_sin_cierre_vigente_devuelve_422() -> None:
    uow = _uow()

    resp = _client(uow).post(f"/ciclos/{CICLO_ID}/asiento")

    assert resp.status_code == 422
    assert resp.json() == {"detail": "El ciclo no tiene un cierre vigente"}


# --- GET /ciclos/{id}/importes ----------------------------------------------


def test_get_importes_devuelve_factura_y_asiento() -> None:
    uow = _uow()
    uow.datasets.seed_asiento(_raw_asiento())
    uow.datasets.seed_factura(_raw_factura())

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/importes")

    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"factura", "asiento"}
    assert body["factura"]["nro_factura"] == "910476"
    assert body["factura"]["total_final"] == "-720.00"
    assert body["asiento"]["total_iva"] == "210.00"
    assert body["asiento"]["haber"] == "325.00"


def test_get_importes_no_requiere_cierre_vigente() -> None:
    uow = _uow()
    uow.datasets.seed_asiento(_raw_asiento())
    uow.datasets.seed_factura(_raw_factura())

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/importes")

    assert resp.status_code == 200
    assert uow.cierres.get_cierre_vigente(CICLO_ID) is None


def test_get_importes_toma_el_no_computable_de_la_factura_del_asiento() -> None:
    uow = _uow()
    uow.datasets.seed_asiento(_raw_asiento())
    uow.datasets.seed_factura(_raw_factura())

    body = _client(uow).get(f"/ciclos/{CICLO_ID}/importes").json()

    assert body["asiento"]["no_computable"] == "147.00"
    assert body["factura"]["no_computable"] == body["asiento"]["no_computable"]


def test_get_importes_de_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get("/ciclos/999/importes")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


# --- /ciclos/{id}/documentos ------------------------------------------------


def test_get_documentos_lista_los_metadatos_sin_contenido() -> None:
    uow = _uow()
    otro = uow.ciclos.seed(2026, 11)
    documento = _documento(uow, CICLO_ID, contenido=b"uno", nombre="uno.pdf")
    _documento(uow, otro.id, contenido=b"dos", nombre="dos.pdf")

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/documentos")

    assert resp.status_code == 200
    assert resp.json() == [
        {
            "document_hash": documento.document_hash,
            "ciclo_id": CICLO_ID,
            "cierre_id": None,
            "tipo": "pdf",
            "nombre": "uno.pdf",
            "tamanio": len(b"uno"),
            "mime": "application/pdf",
            "descripcion": "",
            "creado": documento.creado.isoformat(),
        }
    ]


def test_get_documentos_de_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get("/ciclos/999/documentos")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


def test_post_documentos_sube_el_archivo() -> None:
    uow = _uow()
    contenido = b"%PDF-1.4 subido"

    resp = _client(uow).post(
        f"/ciclos/{CICLO_ID}/documentos",
        files={"archivo": ("respaldo.pdf", contenido, "application/pdf")},
        data={"descripcion": "Respaldo del cierre"},
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["document_hash"] == hashlib.sha256(contenido).hexdigest()
    assert body["ciclo_id"] == CICLO_ID
    assert body["cierre_id"] is None
    assert body["tipo"] == "pdf"
    assert body["nombre"] == "respaldo.pdf"
    assert body["tamanio"] == len(contenido)
    assert body["mime"] == "application/pdf"
    assert body["descripcion"] == "Respaldo del cierre"
    assert uow.documentos.get_x_ciclo(CICLO_ID) != []


def test_post_documentos_de_ciclo_inexistente_devuelve_404() -> None:
    uow = _uow()

    resp = _client(uow).post(
        "/ciclos/999/documentos",
        files={"archivo": ("respaldo.pdf", b"%PDF-1.4", "application/pdf")},
    )

    assert resp.status_code == 404
    assert uow.documentos.get_x_ciclo(999) == []


def test_get_documento_descarga_el_contenido() -> None:
    uow = _uow()
    documento = _documento(uow, CICLO_ID, contenido=b"%PDF-1.4 descargable")

    resp = _client(uow).get(
        f"/ciclos/{CICLO_ID}/documentos/{documento.document_hash}"
    )

    assert resp.status_code == 200
    assert resp.content == b"%PDF-1.4 descargable"
    assert resp.headers["content-type"] == "application/pdf"
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="nota.pdf"'
    )


def test_get_documento_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get(f"/ciclos/{CICLO_ID}/documentos/{'a' * 64}")

    assert resp.status_code == 404
    assert resp.json() == {
        "detail": f"No existe el documento {'a' * 64} del ciclo {CICLO_ID}"
    }


# --- GET /ciclos/{id}/exportar/{tipo} --------------------------------------


def test_get_exportar_devuelve_el_xlsx_de_la_planilla() -> None:
    uow = _uow()
    uow.datasets.seed(
        [
            {
                "Nro Linea": "1122334455",
                "Cod Cobranza": "COB01",
                "Cobranza": "Cobranza 1",
                "Condicion": "SM",
                "Propietario": None,
                "Usuario": None,
                "Monto Neto": 100.0,
                "Monto Impuestos": 21.0,
                "Monto Total": 121.0,
                "Equipos": 1,
                "Monto Cuota Neto": 0,
                "Monto Cuota Impuestos": 0,
                "Monto Cuota Total": 0,
            }
        ]
    )

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/exportar/general")

    assert resp.status_code == 200
    assert (
        resp.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="Plantilla_General_202610.xlsx"'
    )
    ws = load_workbook(BytesIO(resp.content))["Plantilla_General_202610"]
    assert [celda.value for celda in ws[1]] == COLUMNAS_DATASET_GENERAL
    assert ws["A2"].value == "1122334455"


def test_get_exportar_tipo_desconocido_devuelve_422() -> None:
    resp = _client(_uow()).get(f"/ciclos/{CICLO_ID}/exportar/no-existe")

    assert resp.status_code == 422
    assert resp.json() == {
        "detail": "Tipo de exportación desconocido: no-existe"
    }


def test_get_exportar_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get("/ciclos/999/exportar/general")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


# --- GET /ciclos/{id}/cuotas ------------------------------------------------


def test_get_cuotas_devuelve_las_cuotas_del_ciclo() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    _cuota(uow, ciclo, nro_linea="9988776655", nro_cuota=2)
    _cuota(uow, ciclo, nro_linea="1122334455", nro_cuota=1)

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/cuotas")

    assert resp.status_code == 200
    assert resp.json() == [
        {
            "nro_cuota": 1,
            "cant_cuotas": 12,
            "ciclo": ANIO_MES,
            "descripcion": "Equipo de prueba",
            "nro_linea": "1122334455",
            "condicion": "SM",
            "bruto": 121.0,
            "equipo_id": 2,
        },
        {
            "nro_cuota": 2,
            "cant_cuotas": 12,
            "ciclo": ANIO_MES,
            "descripcion": "Equipo de prueba",
            "nro_linea": "9988776655",
            "condicion": "SM",
            "bruto": 121.0,
            "equipo_id": 1,
        },
    ]


def test_get_cuotas_de_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get("/ciclos/999/cuotas")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


# --- GET /ciclos/{id}/consumos/{resumen,detalle} ---------------------------


def test_get_consumos_resumen_consolida_por_linea() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    linea = LineaEntity(
        id=1,
        nro_linea="1122334455",
        condicion=CondicionEnum.SM,
        propietario="Acme SA",
        usuario="Juan Perez",
    )
    plan = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
    concepto = ConceptoEntity(id=1, id_concepto="C01")
    _consumo(uow, 1, linea, ciclo, plan=plan, concepto=concepto)
    _consumo(uow, 2, linea, ciclo, plan=plan, concepto=concepto)

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/consumos/resumen")

    assert resp.status_code == 200
    assert resp.json() == [
        {
            "nro_linea": "1122334455",
            "cod_cobranza": None,
            "cobranza": None,
            "condicion": "SM",
            "propietario": "Acme SA",
            "usuario": "Juan Perez",
            "neto": 20.0,
            "impuestos": 4.0,
            "bruto": 24.0,
        }
    ]


def test_get_consumos_detalle_desglosa_por_plan_y_concepto() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    linea = LineaEntity(id=1, nro_linea="1122334455", condicion=CondicionEnum.SM)
    plan = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
    datos = ConceptoEntity(id=1, id_concepto="C01", concepto="Datos")
    abono = ConceptoEntity(id=2, id_concepto="C02", concepto="Abono")
    _consumo(uow, 1, linea, ciclo, plan=plan, concepto=datos)
    _consumo(
        uow, 2, linea, ciclo, plan=plan, concepto=abono, neto=5.0, impuestos=1.0,
        bruto=6.0,
    )

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/consumos/detalle")

    assert resp.status_code == 200
    assert resp.json() == [
        {
            "nro_linea": "1122334455",
            "id_plan": "P001",
            "plan": "Plan A",
            "id_concepto": "C01",
            "concepto": "Datos",
            "neto": 10.0,
            "impuestos": 2.0,
            "bruto": 12.0,
        },
        {
            "nro_linea": "1122334455",
            "id_plan": "P001",
            "plan": "Plan A",
            "id_concepto": "C02",
            "concepto": "Abono",
            "neto": 5.0,
            "impuestos": 1.0,
            "bruto": 6.0,
        },
    ]


def test_get_consumos_cobranza_consolida_por_cobranza() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    cobranza = CobranzaEntity(id=1, cod_cobranza="CB1", cobranza="Cobranza Uno")
    linea_sm = LineaEntity(
        id=1, nro_linea="1122334455", condicion=CondicionEnum.SM, cobranza=cobranza
    )
    linea_prod = LineaEntity(
        id=2,
        nro_linea="9988776655",
        condicion=CondicionEnum.PRODUCTORES,
        cobranza=cobranza,
    )
    plan = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
    concepto = ConceptoEntity(id=1, id_concepto="C01")
    _consumo(uow, 1, linea_sm, ciclo, plan=plan, concepto=concepto)
    _consumo(uow, 2, linea_prod, ciclo, plan=plan, concepto=concepto)

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/consumos/cobranza")

    assert resp.status_code == 200
    assert resp.json() == [
        {
            "cod_cobranza": "CB1",
            "cobranza": "Cobranza Uno",
            "lineas": 2,
            "equipos": 0,
            "consumos_neto": 20.0,
            "consumos_impuestos": 4.0,
            "consumos_bruto": 24.0,
            "cuotas_neto": 0.0,
            "cuotas_impuestos": 0.0,
            "cuotas_bruto": 0.0,
        }
    ]


def test_get_consumos_de_ciclo_inexistente_devuelve_404() -> None:
    client = _client(_uow())

    assert client.get("/ciclos/999/consumos/resumen").status_code == 404
    assert client.get("/ciclos/999/consumos/detalle").status_code == 404
    assert client.get("/ciclos/999/consumos/cobranza").status_code == 404


def _snapshot_general(uow: FakeUnitOfWork, cierre, *, neto: float = 100.0):
    """Snapshot del cierre para la planilla "general" (como CerrarCiclo).

    Usa el mismo nombre descriptivo que la planilla real de la base: el
    nombre no es la clave de la planilla, lo es su id.
    """
    planilla = uow.planillas.seed(
        PlanillaEntity(
            id=1,
            nombre="Planilla General - Linea",
            descripcion="Planilla general por linea",
        )
    )
    return uow.datasets.add(
        DatasetCreate(
            cierre_id=cierre.id,
            planilla_id=planilla.id,
            datos={
                "columnas": ["Nro Linea", "Cobranza", "Monto Neto", "Monto Total"],
                "filas": [
                    {
                        "Nro Linea": "1122334455",
                        "Cobranza": "Cobranza 1",
                        "Monto Neto": neto,
                        "Monto Total": neto * 1.21,
                    },
                    {
                        "Nro Linea": "9988776655",
                        "Cobranza": "Cobranza 2",
                        "Monto Neto": 50.5,
                        "Monto Total": 61.11,
                    },
                ],
            },
        )
    )


# --- GET /ciclos/{id}/cierres -----------------------------------------------


def test_get_cierres_lista_el_historial_del_mas_reciente_al_mas_viejo() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    viejo = uow.cierres.seed(ciclo, vigente=False)
    nuevo = uow.cierres.seed(ciclo, vigente=True)
    _snapshot_general(uow, nuevo)
    _documento(
        uow, CICLO_ID, contenido=b"%PDF-1.4 factura", nombre="factura.pdf",
        cierre_id=nuevo.id,
    )

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/cierres")

    assert resp.status_code == 200
    assert resp.json() == [
        {
            "id": nuevo.id,
            "fecha_cierre": nuevo.fecha_cierre.isoformat(),
            "vigente": True,
            "cant_planillas": 1,
            "cant_documentos": 1,
        },
        {
            "id": viejo.id,
            "fecha_cierre": viejo.fecha_cierre.isoformat(),
            "vigente": False,
            "cant_planillas": 0,
            "cant_documentos": 0,
        },
    ]


def test_get_cierres_sin_cierres_devuelve_lista_vacia() -> None:
    resp = _client(_uow()).get(f"/ciclos/{CICLO_ID}/cierres")

    assert resp.status_code == 200
    assert resp.json() == []


def test_get_cierres_de_ciclo_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get("/ciclos/999/cierres")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "No existe el ciclo 999"}


# --- GET /ciclos/{id}/cierres/{cierre_id} -----------------------------------


def test_get_cierre_detalle_devuelve_planillas_totales_y_documentos() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    cierre = uow.cierres.seed(ciclo, vigente=True)
    _snapshot_general(uow, cierre)
    documento = _documento(
        uow, CICLO_ID, contenido=b"%PDF-1.4 factura", nombre="factura.pdf",
        cierre_id=cierre.id,
    )

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/cierres/{cierre.id}")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": cierre.id,
        "fecha_cierre": cierre.fecha_cierre.isoformat(),
        "vigente": True,
        "planillas": [
            {
                "planilla_id": 1,
                "nombre": "Planilla General - Linea",
                "descripcion": "Planilla general por linea",
                "totales": {"Monto Neto": "150.50", "Monto Total": "182.11"},
            }
        ],
        "documentos": [
            {
                "document_hash": documento.document_hash,
                "ciclo_id": CICLO_ID,
                "cierre_id": cierre.id,
                "tipo": "pdf",
                "nombre": "factura.pdf",
                "tamanio": documento.tamanio,
                "mime": "application/pdf",
                "descripcion": "",
                "creado": documento.creado.isoformat(),
            }
        ],
    }


def test_get_cierre_detalle_de_cierre_ajeno_devuelve_404() -> None:
    uow = _uow()
    otro = uow.ciclos.seed(2026, 11)
    cierre_ajeno = uow.cierres.seed(otro, vigente=True)

    resp = _client(uow).get(f"/ciclos/{CICLO_ID}/cierres/{cierre_ajeno.id}")

    assert resp.status_code == 404
    assert resp.json() == {"detail": f"El cierre id={cierre_ajeno.id} no existe"}


def test_get_cierre_detalle_inexistente_devuelve_404() -> None:
    resp = _client(_uow()).get(f"/ciclos/{CICLO_ID}/cierres/999")

    assert resp.status_code == 404
    assert resp.json() == {"detail": "El cierre id=999 no existe"}


# --- GET /ciclos/{id}/cierres/{cierre_id}/exportar/{planilla_id} -----------


def test_get_cierre_exportar_devuelve_el_xlsx_del_snapshot() -> None:
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    cierre = uow.cierres.seed(ciclo, vigente=True)
    _snapshot_general(uow, cierre)

    resp = _client(uow).get(
        f"/ciclos/{CICLO_ID}/cierres/{cierre.id}/exportar/1"
    )

    assert resp.status_code == 200
    assert (
        resp.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="Planilla_General_-_Linea_202610.xlsx"'
    )
    ws = load_workbook(BytesIO(resp.content))["Planilla General - Linea_202610"]
    assert [celda.value for celda in ws[1]] == [
        "Nro Linea",
        "Cobranza",
        "Monto Neto",
        "Monto Total",
    ]
    assert ws["A2"].value == "1122334455"
    assert ws.max_row == 3


def test_get_cierre_exportar_planilla_ausente_devuelve_404() -> None:
    uow = _uow()
    cierre = uow.cierres.seed(uow.ciclos.get_x_id(CICLO_ID), vigente=True)
    _snapshot_general(uow, cierre)

    resp = _client(uow).get(
        f"/ciclos/{CICLO_ID}/cierres/{cierre.id}/exportar/99"
    )

    assert resp.status_code == 404
    assert resp.json() == {
        "detail": f"El cierre id={cierre.id} no tiene la planilla id=99"
    }


def test_get_cierre_exportar_cierre_ajeno_devuelve_404() -> None:
    uow = _uow()
    otro = uow.ciclos.seed(2026, 11)
    cierre_ajeno = uow.cierres.seed(otro, vigente=True)

    resp = _client(uow).get(
        f"/ciclos/{CICLO_ID}/cierres/{cierre_ajeno.id}/exportar/1"
    )

    assert resp.status_code == 404
    assert resp.json() == {"detail": f"El cierre id={cierre_ajeno.id} no existe"}


# --- comportamiento previo preservado ---------------------------------------


def test_el_cierre_vigente_sigue_siendo_el_ultimo_de_la_historia() -> None:
    """Agregar el historial no cambia ``GET /cierre`` (solo el vigente)."""
    uow = _uow()
    ciclo = uow.ciclos.get_x_id(CICLO_ID)
    uow.cierres.seed(ciclo, vigente=False)
    vigente = uow.cierres.seed(ciclo, vigente=True)
    client = _client(uow)

    assert client.get(f"/ciclos/{CICLO_ID}/cierre").json()["id"] == vigente.id
    assert len(client.get(f"/ciclos/{CICLO_ID}/cierres").json()) == 2


# --- autenticación ----------------------------------------------------------

_PATHS_GET = [
    f"/ciclos/{CICLO_ID}/cierre",
    f"/ciclos/{CICLO_ID}/cierres",
    f"/ciclos/{CICLO_ID}/cierres/1",
    f"/ciclos/{CICLO_ID}/cierres/1/exportar/1",
    f"/ciclos/{CICLO_ID}/documentos",
    f"/ciclos/{CICLO_ID}/documentos/{'a' * 64}",
    f"/ciclos/{CICLO_ID}/exportar/general",
    f"/ciclos/{CICLO_ID}/cuotas",
    f"/ciclos/{CICLO_ID}/importes",
    f"/ciclos/{CICLO_ID}/consumos/resumen",
    f"/ciclos/{CICLO_ID}/consumos/detalle",
]


@pytest.mark.parametrize("path", _PATHS_GET)
def test_endpoints_del_hub_sin_token_devuelven_401(path: str) -> None:
    assert TestClient(create_app()).get(path).status_code == 401
