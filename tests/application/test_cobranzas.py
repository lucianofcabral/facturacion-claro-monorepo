"""Tests de application/use_cases/cobranzas.py con FakeUnitOfWork (sin Postgres).

Mismo patrón que test_catalogos.py: flujo end-to-end de crear/editar
sobre el fake, más los casos de error de dominio.
"""

import pytest
from pydantic import ValidationError

from fact_claro_api.application.use_cases.cobranzas import (
    CobranzaDetalleUseCase,
    CrearCobranzaUseCase,
    EditarCobranzaUseCase,
    EstadoCobranzasUseCase,
)
from fact_claro_api.domain.domain_enums import CondicionEnum, TipoFacturaEnum
from fact_claro_api.domain.dto.create import CobranzaCreate
from fact_claro_api.domain.dto.edit import CobranzaEdit
from fact_claro_api.domain.entities import (
    ConceptoEntity,
    ConsumoLineaEntity,
    EquipoEntity,
    FacturaEntity,
)
from fact_claro_api.domain.exceptions import (
    CobranzaNoEncontradaError,
    CobranzaYaExisteError,
    EntidadNoEncontradaError,
    LineaNoEncontradaError,
)
from tests.application.fakes import FakeUnitOfWork


@pytest.fixture
def uow():
    return FakeUnitOfWork()


class _EspiaRepo:
    """Envuelve un repo fake y cuenta las llamadas a cada método.

    Sirve para verificar que un use case batchea: cada método del port se
    llama una vez con todos los códigos, en lugar de una vez por cobranza.
    """

    def __init__(self, repo):
        self._repo = repo
        self.llamadas: dict[str, int] = {}

    def __getattr__(self, nombre: str):
        atributo = getattr(self._repo, nombre)
        if not callable(atributo):
            return atributo

        def _contar(*args, **kwargs):
            self.llamadas[nombre] = self.llamadas.get(nombre, 0) + 1
            return atributo(*args, **kwargs)

        return _contar

    def contar(self, nombre: str) -> int:
        return self.llamadas.get(nombre, 0)


class TestCobranzaCreateValidation:
    def test_rechaza_cod_cobranza_corto(self):
        with pytest.raises(ValidationError):
            CobranzaCreate(cod_cobranza="SM", descripcion="Segurometal")

    def test_rechaza_descripcion_corta(self):
        with pytest.raises(ValidationError):
            CobranzaCreate(cod_cobranza="SEG", descripcion="AB")


class TestCrearCobranza:
    def test_crea_cobranza_nueva(self, uow):
        resultado = CrearCobranzaUseCase(uow).execute(
            CobranzaCreate(cod_cobranza="COB001", descripcion="Cobranza principal")
        )

        assert resultado.cod_cobranza == "COB001"
        assert resultado.cobranza == "Cobranza principal"
        assert uow.committed is True

    def test_rechaza_cobranza_duplicada(self, uow):
        CrearCobranzaUseCase(uow).execute(
            CobranzaCreate(cod_cobranza="COB001", descripcion="Cobranza principal")
        )

        with pytest.raises(CobranzaYaExisteError):
            CrearCobranzaUseCase(uow).execute(
                CobranzaCreate(cod_cobranza="COB001", descripcion="Otra descripción")
            )


class TestEditarCobranza:
    def test_edita_cobranza_existente(self, uow):
        creada = CrearCobranzaUseCase(uow).execute(
            CobranzaCreate(cod_cobranza="COB001", descripcion="Cobranza principal")
        )

        resultado = EditarCobranzaUseCase(uow).execute(
            CobranzaEdit(id=creada.id, descripcion="Descripción actualizada")
        )

        assert resultado.cobranza == "Descripción actualizada"

    def test_rechaza_editar_cobranza_inexistente(self, uow):
        with pytest.raises(CobranzaNoEncontradaError):
            EditarCobranzaUseCase(uow).execute(
                CobranzaEdit(id=999, descripcion="Nadie")
            )


class TestEstadoCobranzas:
    def test_cobranza_sin_lineas_ni_cuotas(self, uow):
        uow.cobranzas.seed("COB001")

        estados = EstadoCobranzasUseCase(uow).execute()

        assert len(estados) == 1
        assert estados[0].cod_cobranza == "COB001"
        assert estados[0].cant_lineas == 0
        assert estados[0].tiene_cuotas_pendientes is False

    def test_cuenta_lineas_de_cada_cobranza(self, uow):
        uow.cobranzas.seed("COB001")
        uow.cobranzas.seed_linea("COB001", "1111111111")
        uow.cobranzas.seed_linea("COB001", "2222222222")
        uow.cobranzas.seed("COB002")
        uow.cobranzas.seed_linea("COB002", "3333333333")

        estados = EstadoCobranzasUseCase(uow).execute()

        assert len(estados) == 2
        assert {e.cod_cobranza: e.cant_lineas for e in estados} == {
            "COB001": 2,
            "COB002": 1,
        }
        assert [e.id for e in estados] == sorted(e.id for e in estados)

    def test_cuota_con_cierre_activo_no_queda_pendiente(self, uow):
        uow.cobranzas.seed("COB001")
        ciclo = uow.ciclos.seed(2025, 1)
        uow.cierres.seed(ciclo, vigente=True)
        uow.cobranzas.seed_cuota("COB001", ciclo)

        estados = EstadoCobranzasUseCase(uow).execute()

        assert estados[0].tiene_cuotas_pendientes is False

    def test_cuota_sin_cierre_activo_queda_pendiente(self, uow):
        uow.cobranzas.seed("COB001")
        ciclo = uow.ciclos.seed(2025, 1)
        uow.cierres.seed(ciclo, vigente=False)
        uow.cobranzas.seed_cuota("COB001", ciclo)

        estados = EstadoCobranzasUseCase(uow).execute()

        assert estados[0].tiene_cuotas_pendientes is True

    def test_pendientes_ignora_las_cuotas_de_ciclos_cerrados(self, uow):
        uow.cobranzas.seed("COB001")
        cerrado_1 = uow.ciclos.seed(2025, 1)
        cerrado_2 = uow.ciclos.seed(2025, 2)
        abierto = uow.ciclos.seed(2025, 3)
        uow.cierres.seed(cerrado_1, vigente=True)
        uow.cierres.seed(cerrado_2, vigente=True)
        uow.cobranzas.seed_cuota("COB001", cerrado_1)
        uow.cobranzas.seed_cuota("COB001", cerrado_2)

        assert EstadoCobranzasUseCase(uow).execute()[0].tiene_cuotas_pendientes is False

        uow.cobranzas.seed_cuota("COB001", abierto)

        assert EstadoCobranzasUseCase(uow).execute()[0].tiene_cuotas_pendientes is True

    def test_sin_cobranzas_devuelve_lista_vacia(self, uow):
        assert EstadoCobranzasUseCase(uow).execute() == []

    def test_batchea_los_conteos_en_una_sola_llamada_por_repo(self, uow):
        uow.cobranzas.seed("COB001")
        uow.cobranzas.seed_linea("COB001", "1111111111")
        uow.cobranzas.seed_linea("COB001", "2222222222")
        uow.cobranzas.seed("COB002")
        uow.cobranzas.seed_linea("COB002", "3333333333")
        cerrado = uow.ciclos.seed(2025, 1)
        abierto = uow.ciclos.seed(2025, 2)
        uow.cierres.seed(cerrado, vigente=True)
        uow.cobranzas.seed_cuota("COB001", cerrado)
        uow.cobranzas.seed_cuota("COB001", abierto)
        uow.cobranzas.seed_cuota("COB002", cerrado)
        espia = _EspiaRepo(uow.cobranzas)
        uow.cobranzas = espia

        estados = EstadoCobranzasUseCase(uow).execute()

        # Una consulta batch por conteo, ninguna por cobranza.
        assert espia.contar("contar_lineas_por_cobranza") == 1
        assert espia.contar("contar_cuotas_pendientes_por_cobranza") == 1
        assert espia.contar("get_lineas") == 0
        assert espia.contar("get_cuotas_equipos") == 0
        # Los valores siguen siendo los de cada cobranza.
        por_codigo = {e.cod_cobranza: e for e in estados}
        assert por_codigo["COB001"].cant_lineas == 2
        assert por_codigo["COB001"].tiene_cuotas_pendientes is True
        assert por_codigo["COB002"].cant_lineas == 1
        assert por_codigo["COB002"].tiene_cuotas_pendientes is False
        assert [e.id for e in estados] == sorted(e.id for e in estados)


class TestCobranzaDetalle:
    def _consumo(self, ciclo, linea, neto, impuestos, bruto, id_):
        """Arma una ConsumoLineaEntity con su factura/concepto mínimos."""
        factura = FacturaEntity(
            id=id_,
            ciclo=ciclo,
            nro_factura=f"F{id_:05d}",
            tipo_factura=TipoFacturaEnum.CONSUMOS,
        )
        concepto = ConceptoEntity(
            id=id_,
            id_concepto="CON001",
            concepto="Consumo",
            tipo_concepto=None,
            extra_factura=False,
        )
        return ConsumoLineaEntity(
            id=id_,
            factura=factura,
            linea=linea,
            concepto=concepto,
            plan=None,
            equipo_id=None,
            cantidad=1.0,
            monto_neto=neto,
            monto_impuestos=impuestos,
            monto_bruto=bruto,
        )

    def test_lineas_suma_consumos_por_linea(self, uow):
        uow.cobranzas.seed("COB001")
        ciclo = uow.ciclos.seed(2026, 10)
        l1 = uow.cobranzas.seed_linea("COB001", "1111111111")
        l2 = uow.cobranzas.seed_linea("COB001", "2222222222")
        uow.consumo_lineas.seed(self._consumo(ciclo, l1, 10.0, 2.1, 12.1, 1))
        uow.consumo_lineas.seed(self._consumo(ciclo, l1, 5.0, 1.05, 6.05, 2))
        uow.consumo_lineas.seed(self._consumo(ciclo, l2, 100.0, 21.0, 121.0, 3))

        detalle = CobranzaDetalleUseCase(uow).lineas("COB001", ciclo.id)

        assert [d.nro_linea for d in detalle] == ["1111111111", "2222222222"]
        assert detalle[0].ciclo == 202610
        assert detalle[0].neto == 15.0
        assert detalle[0].impuestos == 3.15
        assert detalle[0].bruto == 18.15
        assert detalle[1].neto == 100.0
        assert detalle[1].bruto == 121.0

    def test_lineas_filtra_por_cobranza_y_ciclo(self, uow):
        uow.cobranzas.seed("COB001")
        uow.cobranzas.seed("COB002")
        ciclo1 = uow.ciclos.seed(2026, 10)
        ciclo2 = uow.ciclos.seed(2026, 11)
        l_cob1 = uow.cobranzas.seed_linea("COB001", "1111111111")
        l_cob2 = uow.cobranzas.seed_linea("COB002", "9999999999")
        uow.consumo_lineas.seed(self._consumo(ciclo1, l_cob1, 1.0, 0.0, 1.0, 1))
        uow.consumo_lineas.seed(self._consumo(ciclo1, l_cob2, 2.0, 0.0, 2.0, 2))
        uow.consumo_lineas.seed(self._consumo(ciclo2, l_cob1, 3.0, 0.0, 3.0, 3))

        detalle = CobranzaDetalleUseCase(uow).lineas("COB001", ciclo1.id)

        assert [d.nro_linea for d in detalle] == ["1111111111"]
        assert detalle[0].neto == 1.0

    def test_lineas_cobranza_inexistente(self, uow):
        with pytest.raises(CobranzaNoEncontradaError):
            CobranzaDetalleUseCase(uow).lineas("NADA", 1)

    def test_lineas_ciclo_inexistente(self, uow):
        uow.cobranzas.seed("COB001")
        with pytest.raises(EntidadNoEncontradaError):
            CobranzaDetalleUseCase(uow).lineas("COB001", 999)

    def test_equipos(self, uow):
        uow.cobranzas.seed("COB001")
        uow.cobranzas.seed_equipo(
            "COB001",
            nro_linea="1111111111",
            descripcion="iPhone 15",
            condicion=CondicionEnum.SM,
            cant_cuotas=24,
            aniomes_primera_cuota=202610,
            valor_bruto=500000.0,
        )

        detalle = CobranzaDetalleUseCase(uow).equipos("COB001")

        assert len(detalle) == 1
        d = detalle[0]
        assert d.nro_linea == "1111111111"
        assert d.descripcion == "iPhone 15"
        assert d.condicion == "SM"
        assert d.cant_cuotas == 24
        assert d.primera_cuota == 202610
        assert d.valor_bruto == 500000.0

    def test_cuotas(self, uow):
        uow.cobranzas.seed("COB001")
        ciclo = uow.ciclos.seed(2026, 10)
        uow.cobranzas.seed_cuota(
            "COB001",
            ciclo,
            nro_cuota=3,
            condicion=CondicionEnum.EMPLEADOS,
            cant_cuotas=24,
        )

        detalle = CobranzaDetalleUseCase(uow).cuotas("COB001")

        assert len(detalle) == 1
        d = detalle[0]
        assert d.nro_cuota == 3
        assert d.cant_cuotas == 24
        assert d.ciclo == 202610
        assert d.descripcion == "equipo"
        assert d.condicion == "Empleados"
        assert d.bruto == 121.0

    def test_equipos_por_linea(self, uow):
        linea = uow.lineas.seed("1111111111")
        equipo = EquipoEntity(
            id=1,
            linea=linea,
            descripcion="iPhone 15",
            condicion=CondicionEnum.SM,
            aniomes_primera_cuota=202610,
            cant_cuotas=24,
            valor_equipo_bruto=500000.0,
        )
        uow.equipos.set_directo(equipo)

        detalle = CobranzaDetalleUseCase(uow).equipos_por_linea("1111111111")

        assert len(detalle) == 1
        d = detalle[0]
        assert d.nro_linea == "1111111111"
        assert d.descripcion == "iPhone 15"
        assert d.condicion == "SM"
        assert d.cant_cuotas == 24
        assert d.primera_cuota == 202610
        assert d.valor_bruto == 500000.0

    def test_equipos_por_linea_inexistente(self, uow):
        with pytest.raises(LineaNoEncontradaError):
            CobranzaDetalleUseCase(uow).equipos_por_linea("9999999999")
