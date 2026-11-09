"""Parser del CSV de ciclo de Claro (archivo .gz, encoding fijo latin-1).

Reemplaza al antiguo ImportarCsv (stdlib csv + chardet + iso-8859-10), que
rompía con el footer GLOSARIO fusionado con '\\r' y detectaba mal la
codificación. El parser usa el módulo `csv` de la stdlib con latin-1 fijo y
tolera filas con distinta cantidad de columnas (ragged), manteniendo el
mismo comportamiento que la versión con Polars.
"""

import csv
import gzip
import io
import logging
import re
import zlib
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.exceptions import FilaCsvInvalidaError

logger = logging.getLogger(__name__)

LIMITE_DESCOMPRESSED_BYTES = 10 * 1024 * 1024  # 10 MB

COLUMNAS = [
    "CUENTA",
    "NRO_FACTURA",
    "DESC_FACTURA",
    "INICIO_CICLO",
    "FIN_CICLO",
    "LINEA",
    "ID_PLAN",
    "ID_CONCEPTO",
    "DESCRIPCION_CONCEPTO",
    "FIN_BONIFICACION",
    "CANTIDAD",
    "MONTO_NETO",
    "MONTO_IMPUESTOS",
    "MONTO_TOTAL",
]

_TIPOS_POR_DESCRIPCION: dict[str, TipoFacturaEnum] = {
    tipo.value.upper(): tipo for tipo in TipoFacturaEnum
}


class CsvRecord(BaseModel):
    """Una fila de datos del CSV ya tipada (fechas, decimales, enum)."""

    model_config = ConfigDict(frozen=True)

    cuenta: str
    nro_factura: str
    tipo_factura: TipoFacturaEnum
    inicio_ciclo: date | None
    fin_ciclo: date | None
    nro_linea: str | None
    id_plan: str | None
    id_concepto: str
    concepto: str
    fin_bonif: date | None
    cantidad: Decimal = Decimal("0")
    monto_neto: Decimal = Decimal("0")
    monto_impuestos: Decimal = Decimal("0")
    monto_bruto: Decimal = Decimal("0")


@dataclass(frozen=True)
class CsvParseResult:
    """Filas de datos + fechas de ciclo tomadas del primer registro."""

    records: list[CsvRecord]
    inicio_ciclo: date | None
    fin_ciclo: date | None


def _parse_date(value: str | None) -> date | None:
    """Parseo permisivo: formatos dd/mm/yyyy o yyyy-mm-dd; 'CANCELADA' o
    cualquier valor no parseable -> None (se conserva el comportamiento
    histórico del CsvRecord)."""
    if isinstance(value, date):
        return value
    if not value or "CANCELADA" in value.upper():
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError, TypeError:
            continue
    return None


def _parse_decimal(value: str | None) -> Decimal:
    """Decimal con coma: '934,5' -> Decimal('934.5'). Vacío -> 0."""
    if value is None or value == "":
        return Decimal("0")
    return Decimal(value.replace(".", "").replace(",", "."))


def _mapear_tipo(descripcion: str | None, fila: int) -> TipoFacturaEnum:
    tipo = _TIPOS_POR_DESCRIPCION.get((descripcion or "").strip().upper())
    if tipo is None:
        raise FilaCsvInvalidaError(
            fila, f"Tipo de factura desconocido: {descripcion!r}"
        )
    return tipo


_TOLERANCIA_MONTO = Decimal("0.01")


def _contar_lineas_datos(csv_bytes: bytes) -> int:
    """Filas de datos: líneas entre el header y el marcador GLOSARIO (o hasta
    el final si no hay marcador), no vacías y cuyo primer campo no sea GLOSARIO."""
    lineas = csv_bytes.decode("latin-1").split("\n")
    idx = next(
        (i for i, linea in enumerate(lineas) if linea.lstrip().startswith("GLOSARIO")),
        None,
    )
    cuerpo = lineas[1:idx] if idx is not None else lineas[1:]

    def es_dato(linea: str) -> bool:
        if not linea.strip():
            return False
        return not linea.split(";")[0].strip('"\r ').startswith("GLOSARIO")

    return sum(1 for linea in cuerpo if es_dato(linea))


def _validar_consistencia(records: list[CsvRecord], csv_bytes: bytes) -> None:
    """Control de integridad por consistencia interna: cantidad de filas,
    neto+impuestos==total por fila, sumas agregadas y subtotales por factura,
    y que todas las filas pertenezcan al mismo ciclo. Levanta
    FilaCsvInvalidaError(0, ...) si algo no cierra."""
    esperadas = _contar_lineas_datos(csv_bytes)
    if len(records) != esperadas:
        raise FilaCsvInvalidaError(
            0,
            f"Cantidad de filas inconsistente: el archivo tiene {esperadas} filas "
            f"de datos y se parsearon {len(records)}",
        )

    fechas = {
        (r.inicio_ciclo, r.fin_ciclo)
        for r in records
        if r.inicio_ciclo is not None and r.fin_ciclo is not None
    }
    if len(fechas) > 1:
        raise FilaCsvInvalidaError(
            0, "Las filas no pertenecen al mismo ciclo de facturación"
        )

    def es_solo_bruto(r: CsvRecord) -> bool:
        return r.monto_neto == 0 and r.monto_impuestos == 0

    por_factura: dict[str, list[Decimal]] = {}
    suma_neto = suma_imp = suma_bruto = Decimal("0")
    for indice, rec in enumerate(records, start=2):
        if es_solo_bruto(rec):
            continue
        suma_neto += rec.monto_neto
        suma_imp += rec.monto_impuestos
        suma_bruto += rec.monto_bruto
        if (
            abs(rec.monto_neto + rec.monto_impuestos - rec.monto_bruto)
            > _TOLERANCIA_MONTO
        ):
            raise FilaCsvInvalidaError(
                indice,
                f"MONTO_NETO + MONTO_IMPUESTOS ({rec.monto_neto} + {rec.monto_impuestos}) "
                f"!= MONTO_TOTAL ({rec.monto_bruto})",
            )
        acc = por_factura.setdefault(
            rec.nro_factura, [Decimal("0"), Decimal("0"), Decimal("0")]
        )
        acc[0] += rec.monto_neto
        acc[1] += rec.monto_impuestos
        acc[2] += rec.monto_bruto

    if abs(suma_neto + suma_imp - suma_bruto) > _TOLERANCIA_MONTO:
        raise FilaCsvInvalidaError(
            0,
            f"La suma de montos no cierra: neto+impuestos ({suma_neto} + {suma_imp}) "
            f"!= total ({suma_bruto})",
        )
    for nro_factura, (n, i, b) in por_factura.items():
        if abs(n + i - b) > _TOLERANCIA_MONTO:
            raise FilaCsvInvalidaError(
                0,
                f"Subtotal de la factura {nro_factura} no cierra: "
                f"neto+impuestos ({n} + {i}) != total ({b})",
            )


def parse_csv(zip_bytes: bytes) -> CsvParseResult:
    """Descomprime y parsea el CSV de ciclo. Devuelve registros tipados.

    Levanta FilaCsvInvalidaError si el gzip está corrupto, el archivo no
    tiene filas de datos o una fila tiene DESC_FACTURA desconocido.
    """
    try:
        csv_bytes = gzip.decompress(zip_bytes)
    except (OSError, EOFError, zlib.error) as e:
        raise FilaCsvInvalidaError(0, f"Error al descomprimir el archivo: {e}") from e

    if len(csv_bytes) > LIMITE_DESCOMPRESSED_BYTES:
        logger.warning(
            "Archivo CSV descomprimido excede el límite de %d bytes (%d bytes recibidos)",
            LIMITE_DESCOMPRESSED_BYTES,
            len(csv_bytes),
        )
        raise FilaCsvInvalidaError(
            0,
            f"El archivo descomprimido excede el tamaño máximo permitido "
            f"({LIMITE_DESCOMPRESSED_BYTES} bytes)",
        )

    # Header de 14 columnas; las filas de datos pueden traer un ';' final
    # (campo vacío) que se descarta, por eso se lee con la cantidad de campos
    # que venga y se accede por posición.
    texto = csv_bytes.decode("latin-1")
    # El footer GLOSARIO puede viajar fusionado con '\r' dentro de un campo
    # sin comillas, que csv.reader rechaza. Se normalizan los fines de línea
    # ('\r\n' -> '\n', y los '\r' sueltos -> '\n'); el conteo de filas de
    # _validar_consistencia sigue usando el archivo original y no se altera.
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    lector = csv.reader(io.StringIO(texto), delimiter=";")
    try:
        next(lector)  # header
    except StopIteration:
        raise FilaCsvInvalidaError(0, "El archivo CSV no contiene filas de datos")

    # Las filas de datos tienen NRO_FACTURA numérico; el footer GLOSARIO (que
    # puede viajar fusionado con '\r') se descarta. La condición sobre CUENTA
    # es defensiva para filas tipo "GLOSARIO ..." que igual tengan número.
    filas_datos: list[list[str]] = []
    for fila in lector:
        if not fila:
            continue
        nro_factura = fila[1] if len(fila) > 1 else ""
        cuenta = fila[0] if fila else ""
        if not re.fullmatch(r"\d+", nro_factura):
            continue
        if cuenta.startswith("GLOSARIO"):
            continue
        filas_datos.append(fila)

    if not filas_datos:
        raise FilaCsvInvalidaError(0, "El archivo CSV no contiene filas de datos")

    def _celda(indice: int) -> str:
        """Celda por posición; las filas con menos columnas devuelven ''."""
        fila = filas_datos[fila_actual]
        return fila[indice] if indice < len(fila) else ""

    records: list[CsvRecord] = []
    for fila_actual in range(len(filas_datos)):
        fila = fila_actual + 2  # 1 = header, los datos arrancan en la fila 2
        nro_linea = _celda(5)
        id_plan = _celda(6)
        records.append(
            CsvRecord(
                cuenta=_celda(0),
                nro_factura=_celda(1),
                tipo_factura=_mapear_tipo(_celda(2), fila),
                inicio_ciclo=_parse_date(_celda(3)),
                fin_ciclo=_parse_date(_celda(4)),
                nro_linea=nro_linea or None,
                id_plan=id_plan or None,
                id_concepto=_celda(7),
                concepto=_celda(8),
                fin_bonif=_parse_date(_celda(9)),
                cantidad=_parse_decimal(_celda(10)),
                monto_neto=_parse_decimal(_celda(11)),
                monto_impuestos=_parse_decimal(_celda(12)),
                monto_bruto=_parse_decimal(_celda(13)),
            )
        )

    if not records:
        raise FilaCsvInvalidaError(0, "El archivo CSV no contiene filas de datos")

    _validar_consistencia(records, csv_bytes)

    primero = records[0]
    return CsvParseResult(
        records=records,
        inicio_ciclo=primero.inicio_ciclo,
        fin_ciclo=primero.fin_ciclo,
    )
