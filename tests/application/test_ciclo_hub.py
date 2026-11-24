"""Tests de los use cases del hub de ciclo (T7 del feature ciclo-hub).

Cubren, con `FakeUnitOfWork` (sin Postgres):
- `EstadoCierreUseCase` (cierre vigente o None).
- `DocumentosCicloUseCase` (listar/subir/obtener + errores).
- `CuotasCicloUseCase` (filtro por ciclo, orden y error de ciclo inexistente).
- `CicloConsumosUseCase` (resumen por línea y detalle por plan/concepto).
- `ExportarDatasetExcelUseCase` (bytes + nombre por tipo, tipo inválido y
  ciclo inexistente).
"""

import hashlib
from io import BytesIO

import pytest
from openpyxl import load_workbook

from fact_claro_api.application.use_cases.cobranzas import CuotasCicloUseCase
from fact_claro_api.application.use_cases.consumos import CicloConsumosUseCase
from fact_claro_api.application.use_cases.datasets import (
    COLUMNAS_DATASET_COBRANZA,
    COLUMNAS_DATASET_CONCEJO,
    COLUMNAS_DATASET_EMPLEADOS,
    COLUMNAS_DATASET_GENERAL,
    COLUMNAS_DATASET_PRODUCTORES_OTROS,
    COLUMNAS_DATASET_SEGUROMETAL,
    EstadoCierreUseCase,
    ExportarDatasetExcelUseCase,
    ReabrirCicloUseCase,
)
from fact_claro_api.application.use_cases.documentos import DocumentosCicloUseCase
from fact_claro_api.domain.domain_enums import CondicionEnum, TipoFacturaEnum
from fact_claro_api.domain.dto.consultas import (
    CobranzaCuotaDetalle,
    ConsumoCicloCobranza,
    ConsumoCicloDetalle,
    ConsumoCicloResumen,
)
from fact_claro_api.domain.dto.create import DocumentoCreate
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
)
from fact_claro_api.domain.exceptions import (
    CierreVigenteNoEncontradoError,
    EntidadNoEncontradaError,
)
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


# --- helpers ----------------------------------------------------------------


_CONCEPTO_DATOS = ConceptoEntity(id=1, id_concepto="C01", concepto="Concepto 1")
_CONCEPTO_ABONO = ConceptoEntity(id=2, id_concepto="C02", concepto="Concepto 2")


def _linea(
    linea_id: int,
    nro_linea: str,
    *,
    condicion: CondicionEnum | None = None,
    propietario: str | None = None,
    usuario: str | None = None,
    cobranza: CobranzaEntity | None = None,
) -> LineaEntity:
    return LineaEntity(
        id=linea_id,
        nro_linea=nro_linea,
        condicion=condicion,
        propietario=propietario,
        usuario=usuario,
        cobranza=cobranza,
    )


def _consumo(
    uow: FakeUnitOfWork,
    consumo_id: int,
    linea: LineaEntity,
    ciclo: CicloEntity,
    *,
    plan: PlanEntity | None = None,
    concepto: ConceptoEntity = _CONCEPTO_DATOS,
    neto: float = 10.0,
    impuestos: float = 2.0,
    bruto: float = 12.0,
    equipo_id: int | None = None,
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
            concepto=concepto,
            plan=plan,
            equipo_id=equipo_id,
            cantidad=1.0,
            monto_neto=neto,
            monto_impuestos=impuestos,
            monto_bruto=bruto,
        )
    )


def _documento(
    uow: FakeUnitOfWork,
    ciclo_id: int,
    *,
    contenido: bytes = b"%PDF-1.4 contenido",
    nombre: str = "nota.pdf",
    descripcion: str = "",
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
            descripcion=descripcion,
        )
    )


def _cuota(
    uow: FakeUnitOfWork,
    ciclo: CicloEntity,
    *,
    nro_linea: str,
    nro_cuota: int,
    cant_cuotas: int | None = 12,
    condicion: CondicionEnum = CondicionEnum.SM,
    bruto: float = 121.0,
) -> CuotaEquipoEntity:
    """Seed de una cuota de equipo con su línea/equipo ya resueltos.

    Se inserta la entidad directo en `cuota_equipos._por_clave` (mismo
    patrón de seed interno que usan otros tests del repo) porque el
    `add(CuotaEquipoCreate(...))` del fake no propaga `condicion` a la
    entidad, y acá se quiere cubrir el mapeo condicion -> DTO.
    """
    equipo = EquipoEntity(
        id=len(uow.cuota_equipos._por_clave) + 1,
        linea=LineaEntity(
            id=len(uow.cuota_equipos._por_clave) + 1, nro_linea=nro_linea
        ),
        descripcion="Equipo de prueba",
        aniomes_primera_cuota=202501,
        cant_cuotas=cant_cuotas,
    )
    cuota = CuotaEquipoEntity(
        equipo=equipo,
        ciclo=ciclo,
        nro_cuota=nro_cuota,
        condicion=condicion,
        monto_cuota_neto=100.0,
        monto_cuota_impuestos=21.0,
        monto_cuota_bruto=bruto,
    )
    uow.cuota_equipos._por_clave[(equipo.id, ciclo.id)] = cuota
    return cuota


class TestEstadoCierre:
    def test_devuelve_el_cierre_vigente(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        cierre = uow.cierres.seed(ciclo, vigente=True)

        resultado = EstadoCierreUseCase(uow).execute(ciclo.id)

        assert resultado is not None
        assert resultado.id == cierre.id
        assert resultado.ciclo.id == ciclo.id
        assert resultado.vigente is True

    def test_ignora_los_cierres_no_vigentes(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        uow.cierres.seed(ciclo, vigente=False)
        vigente = uow.cierres.seed(ciclo, vigente=True)

        resultado = EstadoCierreUseCase(uow).execute(ciclo.id)

        assert resultado is not None
        assert resultado.id == vigente.id

    def test_ciclo_sin_cierre_devuelve_none(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        uow.cierres.seed(ciclo, vigente=False)

        assert EstadoCierreUseCase(uow).execute(ciclo.id) is None

    def test_ciclo_inexistente_lanza_error(self, uow):
        uow.ciclos.seed(2026, 10)
        uow.cierres.seed(uow.ciclos.get_x_id(1), vigente=True)

        with pytest.raises(EntidadNoEncontradaError):
            EstadoCierreUseCase(uow).execute(999)

    def test_no_commitea(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        uow.cierres.seed(ciclo, vigente=True)

        EstadoCierreUseCase(uow).execute(ciclo.id)

        assert uow.commit_count == 0


class TestReabrirCiclo:
    def test_desmarca_el_cierre_vigente(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        cierre = uow.cierres.seed(ciclo, vigente=True)

        ReabrirCicloUseCase(uow).execute(ciclo.id)

        assert uow.cierres.get_cierre_vigente(ciclo.id) is None
        persistido = uow.cierres.get_cierre_x_id(cierre.id)
        assert persistido is not None
        assert persistido.vigente is False
        assert uow.commit_count == 1

    def test_sin_cierre_vigente_lanza_error(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        uow.cierres.seed(ciclo, vigente=False)

        with pytest.raises(CierreVigenteNoEncontradoError):
            ReabrirCicloUseCase(uow).execute(ciclo.id)

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            ReabrirCicloUseCase(uow).execute(999)


class TestDocumentosCicloListar:
    def test_lista_solo_los_documentos_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        otro = uow.ciclos.seed(2026, 11)
        propio = _documento(uow, ciclo.id, contenido=b"uno", nombre="uno.pdf")
        _documento(uow, otro.id, contenido=b"dos", nombre="dos.pdf")

        documentos = DocumentosCicloUseCase(uow).listar(ciclo.id)

        assert [d.document_hash for d in documentos] == [propio.document_hash]
        assert documentos[0].nombre == "uno.pdf"

    def test_ciclo_sin_documentos_devuelve_lista_vacia(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)

        assert DocumentosCicloUseCase(uow).listar(ciclo.id) == []

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            DocumentosCicloUseCase(uow).listar(999)


class TestDocumentosCicloSubir:
    def test_sube_documento_atado_al_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)

        documento = DocumentosCicloUseCase(uow).subir(
            ciclo.id,
            b"%PDF-1.4 nuevo",
            nombre="cierre.pdf",
            descripcion="Respaldo del cierre",
        )

        assert documento.ciclo_id == ciclo.id
        assert documento.nombre == "cierre.pdf"
        assert documento.tipo == "pdf"
        assert documento.mime == "application/pdf"
        assert documento.descripcion == "Respaldo del cierre"
        assert documento.tamanio == len(b"%PDF-1.4 nuevo")
        assert documento.contenido == b"%PDF-1.4 nuevo"
        assert documento.document_hash == hashlib.sha256(b"%PDF-1.4 nuevo").hexdigest()
        assert uow.committed is True
        assert DocumentosCicloUseCase(uow).listar(ciclo.id) == [documento]

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            DocumentosCicloUseCase(uow).subir(999, b"x", nombre="a.pdf")

    def test_no_inserta_nada_si_el_ciclo_no_existe(self, uow):
        with pytest.raises(EntidadNoEncontradaError):
            DocumentosCicloUseCase(uow).subir(999, b"x", nombre="a.pdf")

        assert uow.documentos.get_x_hash(hashlib.sha256(b"x").hexdigest()) is None


class TestDocumentosCicloObtener:
    def test_devuelve_el_documento_con_su_contenido(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        creado = _documento(uow, ciclo.id, contenido=b"contenido-real")

        documento = DocumentosCicloUseCase(uow).obtener(
            ciclo.id, creado.document_hash
        )

        assert documento.document_hash == creado.document_hash
        assert documento.contenido == b"contenido-real"
        assert documento.mime == "application/pdf"

    def test_documento_inexistente_lanza_error(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)

        with pytest.raises(EntidadNoEncontradaError, match="No existe el documento"):
            DocumentosCicloUseCase(uow).obtener(ciclo.id, "a" * 64)

    def test_documento_de_otro_ciclo_lanza_error(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        otro = uow.ciclos.seed(2026, 11)
        ajeno = _documento(uow, otro.id, contenido=b"ajeno")

        with pytest.raises(EntidadNoEncontradaError, match=f"del ciclo {ciclo.id}"):
            DocumentosCicloUseCase(uow).obtener(ciclo.id, ajeno.document_hash)


class TestCuotasCiclo:
    def test_devuelve_las_cuotas_ordenadas_por_linea_y_cuota(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        _cuota(uow, ciclo, nro_linea="9988776655", nro_cuota=2, bruto=242.0)
        _cuota(uow, ciclo, nro_linea="1122334455", nro_cuota=1, bruto=121.0)

        cuotas = CuotasCicloUseCase(uow).execute(ciclo.id)

        assert cuotas == [
            CobranzaCuotaDetalle(
                nro_cuota=1,
                cant_cuotas=12,
                ciclo=202610,
                descripcion="Equipo de prueba",
                nro_linea="1122334455",
                condicion="SM",
                bruto=121.0,
                equipo_id=2,
            ),
            CobranzaCuotaDetalle(
                nro_cuota=2,
                cant_cuotas=12,
                ciclo=202610,
                descripcion="Equipo de prueba",
                nro_linea="9988776655",
                condicion="SM",
                bruto=242.0,
                equipo_id=1,
            ),
        ]

    def test_filtra_por_anio_y_mes_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        otro = uow.ciclos.seed(2026, 11)
        _cuota(uow, ciclo, nro_linea="1122334455", nro_cuota=1, bruto=121.0)
        _cuota(uow, otro, nro_linea="1122334455", nro_cuota=2, bruto=242.0)

        cuotas = CuotasCicloUseCase(uow).execute(ciclo.id)

        assert [(c.ciclo, c.nro_cuota) for c in cuotas] == [(202610, 1)]

    def test_ciclo_sin_cuotas_devuelve_lista_vacia(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)

        assert CuotasCicloUseCase(uow).execute(ciclo.id) == []

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            CuotasCicloUseCase(uow).execute(999)


class TestCicloConsumosResumen:
    def test_agrupa_por_linea_y_suma_neto_impuestos_y_bruto(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        cobranza = CobranzaEntity(id=1, cod_cobranza="CB1", cobranza="Cobranza Uno")
        linea_concejo = _linea(
            1,
            "0011223344",
            condicion=CondicionEnum.CONCEJO,
            propietario="Concejo Deliberante",
            usuario="Maria Diaz",
            cobranza=cobranza,
        )
        linea_sm = _linea(
            2,
            "1122334455",
            condicion=CondicionEnum.SM,
            propietario="Acme SA",
            usuario="Juan Perez",
        )
        linea_sin_datos = _linea(3, "5566778899")
        plan = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
        _consumo(
            uow, 1, linea_concejo, ciclo, plan=plan, neto=100.0, impuestos=21.0, bruto=121.0
        )
        _consumo(
            uow, 2, linea_sm, ciclo, plan=plan, concepto=_CONCEPTO_ABONO,
            neto=10.0, impuestos=2.0, bruto=12.0,
        )
        _consumo(
            uow, 3, linea_sm, ciclo, plan=plan, neto=5.0, impuestos=1.0, bruto=6.0
        )
        _consumo(
            uow, 4, linea_sin_datos, ciclo, plan=plan, neto=2.0, impuestos=0.4,
            bruto=2.4,
        )

        resumen = CicloConsumosUseCase(uow).resumen(ciclo.id)

        assert resumen == [
            ConsumoCicloResumen(
                nro_linea="0011223344",
                cod_cobranza="CB1",
                cobranza="Cobranza Uno",
                condicion="Concejo",
                propietario="Concejo Deliberante",
                usuario="Maria Diaz",
                neto=100.0,
                impuestos=21.0,
                bruto=121.0,
            ),
            ConsumoCicloResumen(
                nro_linea="1122334455",
                cod_cobranza=None,
                cobranza=None,
                condicion="SM",
                propietario="Acme SA",
                usuario="Juan Perez",
                neto=15.0,
                impuestos=3.0,
                bruto=18.0,
            ),
            ConsumoCicloResumen(
                nro_linea="5566778899",
                cod_cobranza=None,
                cobranza=None,
                condicion=None,
                propietario=None,
                usuario=None,
                neto=2.0,
                impuestos=0.4,
                bruto=2.4,
            ),
        ]

    def test_solo_incluye_consumos_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        otro = uow.ciclos.seed(2026, 11)
        linea = _linea(1, "1122334455", condicion=CondicionEnum.SM)
        _consumo(uow, 1, linea, ciclo, neto=10.0, impuestos=2.0, bruto=12.0)
        _consumo(uow, 2, linea, otro, neto=1000.0, impuestos=210.0, bruto=1210.0)

        resumen = CicloConsumosUseCase(uow).resumen(ciclo.id)

        assert [(r.nro_linea, r.bruto) for r in resumen] == [("1122334455", 12.0)]

    def test_ciclo_sin_consumos_devuelve_lista_vacia(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)

        assert CicloConsumosUseCase(uow).resumen(ciclo.id) == []

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            CicloConsumosUseCase(uow).resumen(999)


class TestCicloConsumosDetalle:
    def test_desglosa_por_linea_plan_y_concepto(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        linea_a = _linea(1, "1122334455", condicion=CondicionEnum.SM)
        linea_b = _linea(2, "9988776655", condicion=CondicionEnum.PRODUCTORES)
        plan_a = PlanEntity(id=1, id_plan="P001", descripcion="Plan A")
        plan_b = PlanEntity(id=2, id_plan="P002", descripcion="Plan B")
        _consumo(
            uow, 1, linea_a, ciclo, plan=plan_a, neto=100.0, impuestos=21.0,
            bruto=121.0,
        )
        _consumo(
            uow, 2, linea_a, ciclo, plan=plan_b, neto=10.0, impuestos=2.0, bruto=12.0
        )
        _consumo(
            uow, 3, linea_a, ciclo, plan=plan_b, concepto=_CONCEPTO_ABONO,
            neto=5.0, impuestos=1.0, bruto=6.0,
        )
        _consumo(
            uow, 4, linea_b, ciclo, plan=plan_a, neto=1.0, impuestos=0.21, bruto=1.21
        )
        _consumo(uow, 5, linea_a, ciclo, plan=None, neto=2.0, impuestos=0.4, bruto=2.4)

        detalle = CicloConsumosUseCase(uow).detalle(ciclo.id)

        assert detalle == [
            ConsumoCicloDetalle(
                nro_linea="1122334455",
                id_plan=None,
                plan=None,
                id_concepto="C01",
                concepto="Concepto 1",
                neto=2.0,
                impuestos=0.4,
                bruto=2.4,
            ),
            ConsumoCicloDetalle(
                nro_linea="1122334455",
                id_plan="P001",
                plan="Plan A",
                id_concepto="C01",
                concepto="Concepto 1",
                neto=100.0,
                impuestos=21.0,
                bruto=121.0,
            ),
            ConsumoCicloDetalle(
                nro_linea="1122334455",
                id_plan="P002",
                plan="Plan B",
                id_concepto="C01",
                concepto="Concepto 1",
                neto=10.0,
                impuestos=2.0,
                bruto=12.0,
            ),
            ConsumoCicloDetalle(
                nro_linea="1122334455",
                id_plan="P002",
                plan="Plan B",
                id_concepto="C02",
                concepto="Concepto 2",
                neto=5.0,
                impuestos=1.0,
                bruto=6.0,
            ),
            ConsumoCicloDetalle(
                nro_linea="9988776655",
                id_plan="P001",
                plan="Plan A",
                id_concepto="C01",
                concepto="Concepto 1",
                neto=1.0,
                impuestos=0.21,
                bruto=1.21,
            ),
        ]

    def test_solo_incluye_consumos_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        otro = uow.ciclos.seed(2026, 11)
        linea = _linea(1, "1122334455", condicion=CondicionEnum.SM)
        _consumo(uow, 1, linea, ciclo, neto=10.0, impuestos=2.0, bruto=12.0)
        _consumo(uow, 2, linea, otro, neto=1000.0, impuestos=210.0, bruto=1210.0)

        detalle = CicloConsumosUseCase(uow).detalle(ciclo.id)

        assert [d.bruto for d in detalle] == [12.0]

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            CicloConsumosUseCase(uow).detalle(999)


class TestCicloConsumosCobranza:
    @staticmethod
    def _cuota(
        uow: FakeUnitOfWork,
        ciclo: CicloEntity,
        *,
        equipo_id: int,
        nro_linea: str,
        nro_cuota: int,
        cobranza: CobranzaEntity,
        neto: float = 50.0,
        impuestos: float = 10.0,
        bruto: float = 60.0,
    ) -> CuotaEquipoEntity:
        equipo = EquipoEntity(
            id=equipo_id,
            linea=LineaEntity(id=equipo_id, nro_linea=nro_linea, cobranza=cobranza),
            cobranza=cobranza,
            descripcion="Equipo de prueba",
            aniomes_primera_cuota=202501,
            cant_cuotas=12,
        )
        cuota = CuotaEquipoEntity(
            equipo=equipo,
            ciclo=ciclo,
            nro_cuota=nro_cuota,
            condicion=CondicionEnum.SM,
            monto_cuota_neto=neto,
            monto_cuota_impuestos=impuestos,
            monto_cuota_bruto=bruto,
        )
        uow.cuota_equipos._por_clave[(equipo_id, ciclo.id)] = cuota
        return cuota

    def test_agrupa_por_cobranza_consumos_y_cuotas_separados(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        cobranza_a = CobranzaEntity(id=1, cod_cobranza="CB1", cobranza="Cobranza Uno")
        cobranza_b = CobranzaEntity(id=2, cod_cobranza="CB2", cobranza="Cobranza Dos")
        # Dos líneas de distinta condición en la misma cobranza suman consumos.
        linea_sm = _linea(1, "1122334455", condicion=CondicionEnum.SM, cobranza=cobranza_a)
        linea_prod = _linea(
            2, "9988776655", condicion=CondicionEnum.PRODUCTORES, cobranza=cobranza_a
        )
        linea_concejo = _linea(3, "5566778899", condicion=CondicionEnum.CONCEJO, cobranza=cobranza_b)
        _consumo(uow, 1, linea_sm, ciclo, neto=10.0, impuestos=2.0, bruto=12.0)
        _consumo(uow, 2, linea_prod, ciclo, neto=100.0, impuestos=21.0, bruto=121.0)
        _consumo(uow, 3, linea_concejo, ciclo, neto=1.0, impuestos=0.21, bruto=1.21)
        # Cuotas: un equipo en cada cobranza.
        self._cuota(
            uow, ciclo, equipo_id=10, nro_linea="1122334455", nro_cuota=1,
            cobranza=cobranza_a,
        )
        self._cuota(
            uow, ciclo, equipo_id=11, nro_linea="5566778899", nro_cuota=1,
            cobranza=cobranza_b, neto=30.0, impuestos=6.0, bruto=36.0,
        )

        por_cobranza = CicloConsumosUseCase(uow).por_cobranza(ciclo.id)

        assert por_cobranza == [
            ConsumoCicloCobranza(
                cod_cobranza="CB1",
                cobranza="Cobranza Uno",
                lineas=2,
                equipos=1,
                consumos_neto=110.0,
                consumos_impuestos=23.0,
                consumos_bruto=133.0,
                cuotas_neto=50.0,
                cuotas_impuestos=10.0,
                cuotas_bruto=60.0,
            ),
            ConsumoCicloCobranza(
                cod_cobranza="CB2",
                cobranza="Cobranza Dos",
                lineas=1,
                equipos=1,
                consumos_neto=1.0,
                consumos_impuestos=0.21,
                consumos_bruto=1.21,
                cuotas_neto=30.0,
                cuotas_impuestos=6.0,
                cuotas_bruto=36.0,
            ),
        ]

    def test_consumos_de_equipo_no_van_al_cobrador(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        cobranza = CobranzaEntity(id=1, cod_cobranza="CB1", cobranza="Cobranza Uno")
        linea = _linea(1, "1122334455", condicion=CondicionEnum.SM, cobranza=cobranza)
        _consumo(uow, 1, linea, ciclo, neto=10.0, impuestos=2.0, bruto=12.0)
        # Consumo asociado a un equipo: no suma a los consumos del cobrador.
        _consumo(
            uow, 2, linea, ciclo, neto=1000.0, impuestos=210.0, bruto=1210.0,
            equipo_id=99,
        )

        por_cobranza = CicloConsumosUseCase(uow).por_cobranza(ciclo.id)

        assert por_cobranza == [
            ConsumoCicloCobranza(
                cod_cobranza="CB1",
                cobranza="Cobranza Uno",
                lineas=1,
                equipos=0,
                consumos_neto=10.0,
                consumos_impuestos=2.0,
                consumos_bruto=12.0,
                cuotas_neto=0.0,
                cuotas_impuestos=0.0,
                cuotas_bruto=0.0,
            )
        ]

    def test_lineas_sin_cobranza_se_agrupan_bajo_guion(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        linea_sin_cobranza = _linea(1, "1122334455", condicion=CondicionEnum.SM)
        _consumo(uow, 1, linea_sin_cobranza, ciclo, neto=10.0, impuestos=2.0, bruto=12.0)

        por_cobranza = CicloConsumosUseCase(uow).por_cobranza(ciclo.id)

        assert por_cobranza == [
            ConsumoCicloCobranza(
                cod_cobranza="—",
                cobranza=None,
                lineas=1,
                equipos=0,
                consumos_neto=10.0,
                consumos_impuestos=2.0,
                consumos_bruto=12.0,
                cuotas_neto=0.0,
                cuotas_impuestos=0.0,
                cuotas_bruto=0.0,
            )
        ]

    def test_solo_incluye_consumos_del_ciclo(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)
        otro = uow.ciclos.seed(2026, 11)
        cobranza = CobranzaEntity(id=1, cod_cobranza="CB1", cobranza="Cobranza Uno")
        linea = _linea(1, "1122334455", condicion=CondicionEnum.SM, cobranza=cobranza)
        _consumo(uow, 1, linea, ciclo, neto=10.0, impuestos=2.0, bruto=12.0)
        _consumo(uow, 2, linea, otro, neto=1000.0, impuestos=210.0, bruto=1210.0)

        por_cobranza = CicloConsumosUseCase(uow).por_cobranza(ciclo.id)

        assert [(r.cod_cobranza, r.consumos_bruto) for r in por_cobranza] == [
            ("CB1", 12.0)
        ]

    def test_ciclo_sin_consumos_devuelve_lista_vacia(self, uow):
        ciclo = uow.ciclos.seed(2026, 10)

        assert CicloConsumosUseCase(uow).por_cobranza(ciclo.id) == []

    def test_ciclo_inexistente_lanza_error(self, uow):
        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            CicloConsumosUseCase(uow).por_cobranza(999)


_EXPORTACIONES = [
    pytest.param(
        "general",
        COLUMNAS_DATASET_GENERAL,
        "seed",
        "Plantilla_General_202610.xlsx",
        "Plantilla_General_202610",
        id="general",
    ),
    pytest.param(
        "cobranza",
        COLUMNAS_DATASET_COBRANZA,
        "seed_cobranza",
        "Plantilla_Cobranza_202610.xlsx",
        "Plantilla_Cobranza_202610",
        id="cobranza",
    ),
    pytest.param(
        "concejo",
        COLUMNAS_DATASET_CONCEJO,
        "seed_concejo",
        "Plantilla_Concejo_202610.xlsx",
        "Plantilla_Concejo_202610",
        id="concejo",
    ),
    pytest.param(
        "empleados",
        COLUMNAS_DATASET_EMPLEADOS,
        "seed_empleados",
        "Plantilla_Empleados_202610.xlsx",
        "Plantilla_Empleados_202610",
        id="empleados",
    ),
    pytest.param(
        "segurometal",
        COLUMNAS_DATASET_SEGUROMETAL,
        "seed_segurometal",
        "Plantilla_Segurometal_202610.xlsx",
        "Plantilla_Segurometal_202610",
        id="segurometal",
    ),
    pytest.param(
        "productores_otros",
        COLUMNAS_DATASET_PRODUCTORES_OTROS,
        "seed_productores_otros",
        "Plantilla_Prod_y_Otros_202610.xlsx",
        "Plantilla_Prod_y_Otros_202610",
        id="productores_otros",
    ),
]


class TestExportarDatasetExcel:
    @pytest.mark.parametrize(
        "tipo, columnas, metodo_seed, nombre_archivo, hoja", _EXPORTACIONES
    )
    def test_exporta_cada_tipo_con_su_nombre_y_hoja(
        self, uow, tipo, columnas, metodo_seed, nombre_archivo, hoja
    ):
        uow.ciclos.seed(2026, 10)
        filas = [{columna: indice for indice, columna in enumerate(columnas)}]
        getattr(uow.datasets, metodo_seed)(filas)

        contenido, nombre = ExportarDatasetExcelUseCase(uow).execute(1, tipo)

        assert isinstance(contenido, bytes)
        assert contenido.startswith(b"PK")
        assert nombre == nombre_archivo
        wb = load_workbook(BytesIO(contenido))
        assert wb.sheetnames == [hoja]
        ws = wb[hoja]
        assert [celda.value for celda in ws[1]] == columnas
        assert [celda.value for celda in ws[2]] == list(range(len(columnas)))

    def test_tipo_desconocido_lanza_value_error(self, uow):
        uow.ciclos.seed(2026, 10)

        with pytest.raises(
            ValueError, match="Tipo de exportación desconocido: raro"
        ):
            ExportarDatasetExcelUseCase(uow).execute(1, "raro")

    def test_tipo_desconocido_no_abre_transaccion(self, uow):
        uow.ciclos.seed(2026, 10)

        with pytest.raises(ValueError):
            ExportarDatasetExcelUseCase(uow).execute(1, "raro")

        assert uow.commit_count == 0
        assert uow.rolled_back is False

    def test_ciclo_inexistente_lanza_error(self, uow):
        uow.datasets.seed([{"Nro Linea": "1122334455"}])

        with pytest.raises(EntidadNoEncontradaError, match="No existe el ciclo 999"):
            ExportarDatasetExcelUseCase(uow).execute(999, "general")

    def test_exporta_planilla_vacia_con_solo_encabezados(self, uow):
        uow.ciclos.seed(2026, 10)
        uow.datasets.seed([])

        contenido, nombre = ExportarDatasetExcelUseCase(uow).execute(1, "general")

        assert nombre == "Plantilla_General_202610.xlsx"
        ws = load_workbook(BytesIO(contenido))["Plantilla_General_202610"]
        assert [celda.value for celda in ws[1]] == COLUMNAS_DATASET_GENERAL
        assert ws.max_row == 1
