"""Tests de importar-ciclo: parser CSV (stdlib csv) y use case ImportarCicloUseCase.

Los tests del parser cubren el formato real del archivo Claro:
- encoding fijo latin-1 (á/ñ en bytes), sin detección chardet
- delimitador ';' y decimales con coma
- filas de datos terminadas con ';' extra (campo vacío al final)
- footer GLOSARIO descartado (incluida la fila con '\r' fusionado)
- fechas permisivas: 'CANCELADA' -> None
- tipos de factura desconocidos -> FilaCsvInvalidaError; consumo sin ID_PLAN
  (prorrateo) se preserva con plan None
"""

import gzip
from datetime import date
from decimal import Decimal
from unittest.mock import patch

import pytest

from fact_claro_api.application.importadores.importer_csv import (
    LIMITE_DESCOMPRESSED_BYTES,
    CsvParseResult,
    parse_csv,
)
from fact_claro_api.application.use_cases.importar_ciclo import ImportarCicloUseCase
from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.exceptions import (
    CicloTieneDatosError,
    FilaCsvInvalidaError,
)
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
    """Una fila de datos en el formato real: 14 campos entre comillas y un ';' final."""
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
    """Comprime el CSV completo (header + filas) como latin-1, como el archivo real."""
    return gzip.compress((HEADER + "".join(filas)).encode("latin-1"))


class TestParserCsv:
    def test_parsea_registro_completo_latin1(self):
        # 'ó' y 'ñ' viajan en latin-1 (0xF3 / 0xF1); sin chardet el decode es fijo
        csv_bytes = _gz(
            _fila(
                descripcion="Bonificación Ñandú",
                cantidad="30",
                neto="4450",
                imp="934,5",
                total="5384,5",
            )
        )

        resultado: CsvParseResult = parse_csv(csv_bytes)

        assert len(resultado.records) == 1
        rec = resultado.records[0]
        assert rec.cuenta == "317695922"
        assert rec.nro_factura == "376246"
        assert rec.tipo_factura == TipoFacturaEnum.CONSUMOS
        assert rec.inicio_ciclo == date(2024, 1, 2)
        assert rec.fin_ciclo == date(2024, 2, 1)
        assert rec.nro_linea == "2634719032"
        assert rec.id_plan == "PC93R"
        assert rec.id_concepto == "5GCDA"
        assert rec.concepto == "Bonificación Ñandú"
        assert rec.fin_bonif is None
        assert rec.cantidad == Decimal("30")
        assert rec.monto_neto == Decimal("4450")
        assert rec.monto_impuestos == Decimal("934.5")
        assert rec.monto_bruto == Decimal("5384.5")

    def test_decimales_con_coma_se_convierten_a_punto(self):
        resultado = parse_csv(
            _gz(_fila(cantidad="1,5", neto="1000,25", imp="0", total="1000,25"))
        )

        rec = resultado.records[0]
        assert rec.cantidad == Decimal("1.5")
        assert rec.monto_neto == Decimal("1000.25")

    def test_inicio_fin_ciclo_salen_del_primer_registro(self):
        resultado = parse_csv(_gz(_fila(), _fila(concepto="CUCPL", descripcion="Plan")))

        assert resultado.inicio_ciclo == date(2024, 1, 2)
        assert resultado.fin_ciclo == date(2024, 2, 1)

    def test_fin_bonificacion_se_parsea_como_date(self):
        resultado = parse_csv(_gz(_fila(fin_bonif="01/06/2024")))

        assert resultado.records[0].fin_bonif == date(2024, 6, 1)

    def test_fin_bonificacion_cancelada_se_parsea_como_none(self):
        resultado = parse_csv(_gz(_fila(fin_bonif="CANCELADA")))

        assert resultado.records[0].fin_bonif is None

    def test_tipo_factura_cargos_y_otros(self):
        resultado = parse_csv(
            _gz(
                _fila(nro="5980", desc="Factura Cargos", linea="", plan=""),
                _fila(nro="7777", desc="Otros"),
            )
        )

        assert [r.tipo_factura for r in resultado.records] == [
            TipoFacturaEnum.EQUIPOS,
            TipoFacturaEnum.OTROS,
        ]

    def test_descarta_footer_glosario_y_fila_con_cr_fusionada(self):
        # El bloque GLOSARIO real viaja fusionado en una sola fila con '\r'
        glosario = "\rGLOSARIO\r------------\rCUENTA:;Su n\xfamero de cuenta.-\rNRO_FACTURA:;N\xfamero del comprobante.-\r"
        csv_bytes = _gz(_fila(), _fila(concepto="CUCPL", descripcion="Plan"))
        csv_bytes = gzip.compress(
            (
                HEADER
                + "".join(
                    [
                        _fila(),
                        _fila(concepto="CUCPL", descripcion="Plan"),
                        glosario,
                    ]
                )
            ).encode("latin-1")
        )

        resultado = parse_csv(csv_bytes)

        assert len(resultado.records) == 2
        assert all(r.nro_factura == "376246" for r in resultado.records)

    def test_descarta_fila_con_cuenta_glosario_defensivo(self):
        # Defensivo: una fila con CUENTA tipo GLOSARIO se descarta aunque el
        # NRO_FACTURA sea numérico
        csv_bytes = _gz(
            _fila(
                cuenta="GLOSARIO xx", nro="999999", descripcion="No deberia aparecer"
            ),
            _fila(),
        )

        resultado = parse_csv(csv_bytes)

        assert len(resultado.records) == 1
        assert resultado.records[0].nro_factura == "376246"

    def test_fila_con_linea_vacia_queda_sin_linea(self):
        resultado = parse_csv(_gz(_fila(linea="", plan="")))

        assert resultado.records[0].nro_linea is None
        assert resultado.records[0].id_plan is None

    def test_tipo_desconocido_levanta_fila_csv_invalida(self):
        with pytest.raises(FilaCsvInvalidaError) as exc:
            parse_csv(_gz(_fila(desc="Rara")))

        assert exc.value.fila == 2
        assert "Rara" in exc.value.razon

    def test_consumo_sin_id_plan_se_preserva_con_plan_none(self):
        # Prorrateos "Proporcional..." de líneas que cambiaron de plan a mitad
        # de ciclo viajan sin ID_PLAN: la fila se conserva con plan None
        resultado = parse_csv(_gz(_fila(linea="2634719032", plan="")))

        rec = resultado.records[0]
        assert rec.nro_linea == "2634719032"
        assert rec.id_plan is None

    def test_fila_inconsistente_levanta_error(self):
        with pytest.raises(FilaCsvInvalidaError, match="MONTO_NETO"):
            parse_csv(_gz(_fila(neto="100", imp="10", total="500")))

    def test_fila_solo_bruto_se_acepta(self):
        # Impuestos internos (IMINT/IINTP/00883) viajan con el monto solo en
        # MONTO_TOTAL: la consistencia interna los excluye
        resultado = parse_csv(
            _gz(
                _fila(
                    concepto="IMINT",
                    descripcion="Impuesto Interno 5.2632%",
                    neto="0",
                    imp="0",
                    total="33077,94",
                )
            )
        )

        assert resultado.records[0].monto_bruto == Decimal("33077.94")

    def test_conteo_de_filas_inconsistente_levanta_error(self):
        # Una fila con NRO_FACTURA no numérico es descartada por el parser pero
        # cuenta como fila de datos: el control de cantidad de filas falla
        with pytest.raises(FilaCsvInvalidaError, match="Cantidad de filas"):
            parse_csv(_gz(_fila(nro="ABC"), _fila()))

    def test_fechas_de_ciclo_mezcladas_levanta_error(self):
        with pytest.raises(FilaCsvInvalidaError, match="mismo ciclo"):
            parse_csv(_gz(_fila(), _fila(inicio="01/03/2024", fin="01/04/2024")))

    def test_gzip_invalido_levanta_fila_csv_invalida(self):
        with pytest.raises(FilaCsvInvalidaError):
            parse_csv(b"esto-no-es-un-gzip")

    def test_archivo_con_solo_encabezado_levanta_fila_csv_invalida(self):
        with pytest.raises(FilaCsvInvalidaError):
            parse_csv(gzip.compress(HEADER.encode("latin-1")))

    def test_archivo_descomprimido_supera_limite_levanta_error(self):
        oversized = gzip.compress(b"X" * (LIMITE_DESCOMPRESSED_BYTES + 1))
        with pytest.raises(FilaCsvInvalidaError, match="tamaño máximo"):
            parse_csv(oversized)

    def test_archivo_descomprimido_supera_limite_registra_warning(self):
        oversized = gzip.compress(b"X" * (LIMITE_DESCOMPRESSED_BYTES + 1))
        with patch(
            "fact_claro_api.application.importadores.importer_csv.logger"
        ) as mock_logger:
            with pytest.raises(FilaCsvInvalidaError):
                parse_csv(oversized)
            mock_logger.warning.assert_called_once()
            assert "excede" in mock_logger.warning.call_args[0][0]


class TestImportarCicloUseCase:
    def test_crea_o_actualiza_ciclo_de_las_fechas_del_csv(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2023, 12)
        uow.ciclos.seed(2024, 1)

        resultado = ImportarCicloUseCase(uow).execute(_gz(_fila()))

        actual = uow.ciclos.get_x_keys(2024, 1)
        assert actual is not None
        assert actual.fecha_inicio == date(2024, 1, 2)
        assert actual.fecha_fin == date(2024, 2, 1)
        assert resultado.ciclo_id == actual.id

    def test_crea_ciclo_si_no_existe_para_las_fechas_del_csv(self):
        uow = FakeUnitOfWork()

        resultado = ImportarCicloUseCase(uow).execute(_gz(_fila()))

        actual = uow.ciclos.get_x_keys(2024, 1)
        assert actual is not None
        assert actual.fecha_inicio == date(2024, 1, 2)
        assert actual.fecha_fin == date(2024, 2, 1)
        assert resultado.ciclo_id == actual.id
        assert actual.nombre_corto == "ene, 2024"
        assert actual.nombre_largo == "Enero de 2024"

    def test_linea_presente_es_consumo_y_ausente_cargo_mismo_tipo(self):
        # Ambas filas son "Factura"; la clasificacion depende solo de LINEA
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(),
            _fila(
                linea="", plan="", concepto="CADM", descripcion="Cargos Administrativos"
            ),
        )

        ImportarCicloUseCase(uow).execute(csv_bytes)

        ciclo = uow.ciclos.get_x_keys(2024, 1)
        factura = uow.facturas.get_x_keys("376246", ciclo.id)
        assert factura is not None
        assert len(uow.consumo_lineas.creados) == 1
        assert len(uow.cargo_ciclos.creados) == 1
        assert uow.consumo_lineas.creados[0].factura_id == factura.id
        assert uow.cargo_ciclos.creados[0].factura_id == factura.id

    def test_consumo_sin_plan_se_importa_con_plan_id_none(self):
        # Prorrateo "Proporcional..." sin ID_PLAN: se preserva la línea con
        # plan_id=None y no se cuenta un plan creado
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(),
            _fila(
                linea="2634719032",
                plan="",
                concepto="5GCDA",
                descripcion="Proporcional cambio de plan",
            ),
        )

        resultado = ImportarCicloUseCase(uow).execute(csv_bytes)

        assert resultado.consumos == 2
        assert resultado.planes == 1
        assert len(uow.consumo_lineas.creados) == 2
        assert uow.consumo_lineas.creados[0].plan_id is not None
        assert uow.consumo_lineas.creados[1].plan_id is None

    def test_dos_facturas_mismo_tipo_se_vinculan_por_fila(self):
        # 376246 y 5980 con el MISMO tipo: cada consumo apunta a su factura
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(nro="376246", linea="2634719032"),
            _fila(
                nro="5980",
                linea="3413423687",
                concepto="GPAC1",
                descripcion="Servicio básico GSM",
            ),
        )

        ImportarCicloUseCase(uow).execute(csv_bytes)

        ciclo = uow.ciclos.get_x_keys(2024, 1)
        f_376246 = uow.facturas.get_x_keys("376246", ciclo.id)
        f_5980 = uow.facturas.get_x_keys("5980", ciclo.id)
        assert f_376246 is not None and f_5980 is not None
        assert f_376246.tipo_factura == f_5980.tipo_factura == TipoFacturaEnum.CONSUMOS
        assert uow.consumo_lineas.creados[0].factura_id == f_376246.id
        assert uow.consumo_lineas.creados[1].factura_id == f_5980.id

    def test_reimporte_ciclo_con_datos_levanta_error(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(),
            _fila(
                nro="5980",
                linea="3413423687",
                concepto="GPAC1",
                descripcion="Servicio básico GSM",
            ),
        )

        primero = ImportarCicloUseCase(uow).execute(csv_bytes)
        assert primero.facturas == 2

        with pytest.raises(CicloTieneDatosError):
            ImportarCicloUseCase(uow).execute(csv_bytes)

        # el segundo import no commitea (solo el primero) y nada se duplica
        assert uow.commit_count == 1
        assert len(uow.consumo_lineas.creados) == 2

    def test_admin_puede_forzar_reemplazo_de_ciclo_con_datos(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(),
            _fila(
                nro="5980",
                linea="3413423687",
                concepto="GPAC1",
                descripcion="Servicio básico GSM",
            ),
        )

        primero = ImportarCicloUseCase(uow).execute(csv_bytes)
        assert primero.facturas == 2

        nuevo_csv = _gz(
            _fila(
                nro="376246",
                linea="2634719032",
                concepto="5GCDA",
                descripcion="5 GB Internet",
            ),
        )
        segundo = ImportarCicloUseCase(uow).execute(nuevo_csv, forzar_reemplazo=True)

        assert segundo.facturas == 1
        assert segundo.consumos == 1
        assert uow.commit_count == 2
        # el ciclo se conserva
        assert uow.ciclos.get_x_keys(2024, 1) is not None
        # quedan los nuevos consumos/cargos y no los viejos
        assert len(uow.consumo_lineas.creados) == 1
        assert uow.facturas.get_x_keys("5980", primero.ciclo_id) is None
        assert uow.facturas.get_x_keys("376246", primero.ciclo_id) is not None

    def test_fin_bonificacion_se_pasa_como_date(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(fin_bonif="01/06/2024"),
            _fila(
                linea="",
                plan="",
                concepto="CADM",
                descripcion="Cargos Administrativos",
                fin_bonif="01/06/2024",
            ),
        )

        ImportarCicloUseCase(uow).execute(csv_bytes)

        assert uow.consumo_lineas.creados[0].fin_bonificacion == date(2024, 6, 1)
        assert uow.cargo_ciclos.creados[0].fin_bonificacion == date(2024, 6, 1)

    def test_conteos_del_resultado(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        csv_bytes = _gz(
            _fila(),
            _fila(concepto="CUCPL", descripcion="Plan"),
            _fila(
                nro="5980",
                linea="3413423687",
                concepto="GPAC1",
                descripcion="Servicio básico GSM",
            ),
            _fila(
                linea="", plan="", concepto="CADM", descripcion="Cargos Administrativos"
            ),
        )

        resultado = ImportarCicloUseCase(uow).execute(csv_bytes)

        assert resultado.facturas == 2
        assert resultado.conceptos == 4
        assert resultado.planes == 1
        assert resultado.lineas == 2
        assert resultado.consumos == 3
        assert resultado.cargos == 1

    def test_commitea_una_sola_vez(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)

        ImportarCicloUseCase(uow).execute(_gz(_fila()))

        assert uow.committed is True
        assert uow.commit_count == 1

    def test_tipo_desconocido_levanta_error_y_no_commitea(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)

        with pytest.raises(FilaCsvInvalidaError):
            ImportarCicloUseCase(uow).execute(_gz(_fila(desc="Rara")))

        assert uow.committed is False
        assert uow.rolled_back is True

    def test_ciclo_del_csv_no_existe_se_crea(self):
        # el CSV dice 2024-01 y ese ciclo no está seedeado: se crea automáticamente
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 2)

        resultado = ImportarCicloUseCase(uow).execute(_gz(_fila()))

        assert resultado.ciclo_id is not None
        assert uow.ciclos.get_x_keys(2024, 1) is not None
        assert uow.committed is True
        assert uow.commit_count == 1

    def test_importa_ciclos_fuera_de_orden_por_fechas_del_csv(self):
        # el orden de importación no importa: cada archivo cae en el ciclo
        # que dicen sus fechas (INICIO_CICLO).
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)
        uow.ciclos.seed(2024, 2)
        uow.ciclos.seed(2024, 3)

        r1 = ImportarCicloUseCase(uow).execute(
            _gz(_fila(inicio="01/03/2024", fin="01/04/2024"))
        )
        r2 = ImportarCicloUseCase(uow).execute(_gz(_fila()))

        assert uow.ciclos.get_x_keys(2024, 3).id == r1.ciclo_id
        assert uow.ciclos.get_x_keys(2024, 1).id == r2.ciclo_id
        # cada import crea su propia factura en su ciclo
        assert r1.facturas == 1 and r2.facturas == 1

    def test_sin_fechas_de_ciclo_levanta_error_y_no_commitea(self):
        uow = FakeUnitOfWork()
        uow.ciclos.seed(2024, 1)

        with pytest.raises(FilaCsvInvalidaError, match="fechas de ciclo"):
            ImportarCicloUseCase(uow).execute(
                _gz(_fila(inicio="CANCELADA", fin="CANCELADA"))
            )

        assert uow.committed is False
        assert uow.rolled_back is True
