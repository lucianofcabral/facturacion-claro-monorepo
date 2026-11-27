"""Tests de application/use_cases/ciclos.py con FakeUnitOfWork (sin Postgres)."""

from datetime import date
from decimal import Decimal

import pytest

from fact_claro_api.application.use_cases.ciclos import (
    ListarCiclosConCierreActivo,
    ListarCiclosConTotalesUseCase,
)
from tests.application.fakes import FakeUnitOfWork


class _EspiaRepo:
    """Envuelve un repo fake y cuenta las llamadas a cada método.

    Sirve para verificar que un use case batchea: cada método del port se
    llama una vez con todos los ids, en lugar de una vez por entidad.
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


@pytest.fixture
def uow():
    return FakeUnitOfWork()


def _raw_factura() -> dict:
    return {
        "nro_factura": "910476",
        "consumo_movil": 5000,
        "consumo_fijo": 300,
        "cargo_neto": -7500,
        "cargo_imp": -1575,
        "cargo_bruto": -9075,
        "iva27_neto": 1000,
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


class TestListarCiclosConCierreActivo:
    def test_devuelve_solo_ciclos_con_cierre_activo(self, uow):
        c1 = uow.ciclos.seed(2025, 1)
        c2 = uow.ciclos.seed(2025, 2)
        c3 = uow.ciclos.seed(2025, 3)
        uow.ciclos.seed(2025, 4)
        uow.cierres.seed(c1, vigente=True)
        uow.cierres.seed(c2, vigente=False)
        uow.cierres.seed(c3, vigente=True)

        resultado = ListarCiclosConCierreActivo(uow).execute()

        assert len(resultado) == 2
        assert {c.anio_mes for c in resultado} == {202501, 202503}

    def test_ordena_por_anio_mes_descendente(self, uow):
        c1 = uow.ciclos.seed(2025, 3)
        c2 = uow.ciclos.seed(2024, 11)
        c3 = uow.ciclos.seed(2025, 1)
        for ciclo in (c1, c2, c3):
            uow.cierres.seed(ciclo, vigente=True)

        resultado = ListarCiclosConCierreActivo(uow).execute()

        assert [c.anio_mes for c in resultado] == [202503, 202501, 202411]

    def test_mapea_los_campos_del_ciclo_y_el_cierre(self, uow):
        ciclo = uow.ciclos.seed(2025, 1).model_copy(
            update={
                "nombre_largo": "Enero 2025",
                "fecha_inicio": date(2025, 1, 1),
                "fecha_fin": date(2025, 1, 31),
            }
        )
        uow.cierres.seed(ciclo, vigente=True)

        resultado = ListarCiclosConCierreActivo(uow).execute()

        assert len(resultado) == 1
        item = resultado[0]
        assert item.id == ciclo.id
        assert item.anio == 2025
        assert item.mes == 1
        assert item.anio_mes == 202501
        assert item.nombre_largo == "Enero 2025"
        assert item.fecha_inicio == date(2025, 1, 1)
        assert item.fecha_fin == date(2025, 1, 31)
        assert item.fecha_cierre == date.today()


class TestListarCiclosConTotalesUseCase:
    def test_batchea_cierres_vigentes_y_valores_de_factura(self, uow):
        ciclos = [uow.ciclos.seed(2026, mes) for mes in (1, 2, 3)]
        for ciclo in ciclos:
            uow.ciclos.seed_lineas(ciclo.id, 1)
            uow.cierres.seed(ciclo, vigente=True)
        # Solo el primer ciclo tiene importes: los demás valen cero.
        uow.datasets.seed_factura(_raw_factura(), ciclo_id=ciclos[0].id)
        espia_cierres = _EspiaRepo(uow.cierres)
        espia_datasets = _EspiaRepo(uow.datasets)
        uow.cierres, uow.datasets = espia_cierres, espia_datasets

        _, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        # Una consulta batch por repo, ninguna por ciclo.
        assert espia_cierres.contar("get_cierres_vigentes") == 1
        assert espia_cierres.contar("get_cierre_vigente") == 0
        assert espia_datasets.contar("get_factura_valores_batch") == 1
        assert espia_datasets.contar("get_factura_valores") == 0
        # Los valores siguen siendo los de cada ciclo.
        por_anio_mes = {tarjeta.anio_mes: tarjeta for tarjeta in resultado}
        assert por_anio_mes[202601].iva27 == Decimal("270.00")
        assert por_anio_mes[202601].total_factura == Decimal("-720.00")
        assert por_anio_mes[202602].iva27 == Decimal("0.00")
        assert por_anio_mes[202602].total_factura == Decimal("0.00")
        # La fecha de cierre sigue siendo la del cierre vigente de cada ciclo.
        assert all(tarjeta.fecha_cierre == date.today() for tarjeta in resultado)

    def test_sin_ciclos_no_consulta_los_cierres(self, uow):
        espia_cierres = _EspiaRepo(uow.cierres)
        espia_datasets = _EspiaRepo(uow.datasets)
        uow.cierres, uow.datasets = espia_cierres, espia_datasets

        total, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        assert (total, resultado) == (0, [])
        assert espia_cierres.contar("get_cierre_vigente") == 0
        assert espia_datasets.contar("get_factura_valores") == 0

    def test_devuelve_total_y_pagina_ordenada_descendente(self, uow):
        for mes in range(1, 5):
            ciclo = uow.ciclos.seed(2025, mes)
            uow.ciclos.seed_lineas(ciclo.id, 1)

        total, resultado = ListarCiclosConTotalesUseCase(
            uow, pagina=1, por_pagina=2
        ).execute()

        assert total == 4
        assert len(resultado) == 2
        assert [c.anio_mes for c in resultado] == [202504, 202503]

    def test_pagina_dos_desplaza_el_offset(self, uow):
        for mes in range(1, 5):
            ciclo = uow.ciclos.seed(2025, mes)
            uow.ciclos.seed_lineas(ciclo.id, 1)

        total, resultado = ListarCiclosConTotalesUseCase(
            uow, pagina=2, por_pagina=2
        ).execute()

        assert total == 4
        assert [c.anio_mes for c in resultado] == [202502, 202501]

    def test_incluye_cant_lineas_y_total_de_factura(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.cierres.seed(ciclo, vigente=True)
        uow.ciclos.seed_lineas(ciclo.id, 3)
        uow.ciclos.seed_documentos(ciclo.id, 2)
        uow.ciclos.seed_cuotas(ciclo.id, 4)
        uow.datasets.seed_factura(_raw_factura())

        _, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        assert len(resultado) == 1
        item = resultado[0]
        assert item.cant_lineas == 3
        assert item.cant_documentos == 2
        assert item.cant_cuotas == 4
        # iva27_neto=1000 -> 270.00; iva21_neto=1000 -> 210.00; iva10_5=0
        assert item.iva27 == Decimal("270.00")
        assert item.iva21 == Decimal("210.00")
        assert item.iva10_5 == Decimal("0.00")
        # total_final proviene de total_s_factura (la suma bruta de la query)
        assert item.total_factura == Decimal("-720.00")

    def test_ceros_sin_documentos_cuotas(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.cierres.seed(ciclo, vigente=True)
        uow.ciclos.seed_lineas(ciclo.id, 0)

        _, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        assert len(resultado) == 1
        item = resultado[0]
        assert item.cant_documentos == 0
        assert item.cant_lineas == 0
        assert item.cant_cuotas == 0
        assert item.iva27 == Decimal("0.00")
        assert item.iva21 == Decimal("0.00")
        assert item.iva10_5 == Decimal("0.00")
        assert item.total_factura == Decimal("0.00")

    def test_sin_factura_total_cero(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.cierres.seed(ciclo, vigente=True)
        uow.ciclos.seed_lineas(ciclo.id, 0)

        _, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        assert resultado[0].cant_lineas == 0
        assert resultado[0].total_factura == Decimal("0.00")

    def test_fecha_cierre_nula_sin_cierre(self, uow):
        ciclo = uow.ciclos.seed(2026, 1)
        uow.ciclos.seed_lineas(ciclo.id, 1)

        _, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        assert resultado[0].fecha_cierre is None

    def test_oculta_ciclos_sin_facturas_por_defecto(self, uow):
        con_facturas = uow.ciclos.seed(2026, 3)
        uow.ciclos.seed_lineas(con_facturas.id, 5)
        uow.ciclos.seed(2026, 2)
        uow.ciclos.seed(2026, 1)

        total, resultado = ListarCiclosConTotalesUseCase(uow).execute()

        assert total == 1
        assert [c.anio_mes for c in resultado] == [202603]

    def test_solo_con_facturas_false_incluye_todos(self, uow):
        con_facturas = uow.ciclos.seed(2026, 3)
        uow.ciclos.seed_lineas(con_facturas.id, 5)
        uow.ciclos.seed(2026, 2)
        uow.ciclos.seed(2026, 1)

        total, resultado = uow.ciclos.listar_todos(0, 10, solo_con_facturas=False)

        assert total == 3
        assert [c.anio_mes for c in resultado] == [202603, 202602, 202601]
