"""Use cases de la pestaña "Cierres" del hub de un ciclo.

La pestaña muestra el historial de cierres del ciclo como tarjetas (el
vigente destacado como "Oficial") y, al abrir una tarjeta, la vista de datos
del cierre: planillas del snapshot con sus totales por columna numérica y los
documentos (factura y asiento PDF) atados a ese cierre.

Los datos salen del snapshot persistido al cerrar (`dataset.datos` =
`{"columnas": [...], "filas": [...]}`), nunca de la consulta viva: el Excel de
una planilla del cierre se arma genéricamente desde ese snapshot (columnas y
filas, sin builders por tipo), así el archivo refleja la data congelada al
cerrar. La planilla se identifica por su `id`: los nombres de planilla son
descriptivos y varían entre instalaciones ("Planilla General - Linea", ...),
así que no sirven como clave estable.

Son lecturas puras: no escriben y no commitean.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font

from fact_claro_api.domain.entities import CierreEntity, DocumentoEntity
from fact_claro_api.domain.exceptions import (
    CierreNoEncontradoError,
    EntidadNoEncontradaError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

# Caracteres que Excel no admite en el título de una hoja ni en el nombre de
# un archivo: se reemplazan por "_".
_CARACTERES_INVALIDOS_EXCEL = ("\\", "/", "*", "?", ":", "[", "]")

# Límite de Excel para el título de una hoja.
_LARGO_MAXIMO_HOJA = 31


@dataclass(frozen=True)
class CierreResumenCiclo:
    """Un cierre del historial, con la cantidad de planillas y documentos."""

    id: int
    fecha_cierre: date
    vigente: bool
    cant_planillas: int
    cant_documentos: int


@dataclass(frozen=True)
class PlanillaCierre:
    """Una planilla del snapshot del cierre, con sus totales por columna.

    ``planilla_id`` es la clave estable de la planilla (el nombre es
    descriptivo y cambia entre instalaciones). ``totales`` solo incluye las
    columnas numéricas del snapshot (las de texto, como la línea o la
    cobranza, no se suman).
    """

    planilla_id: int
    nombre: str
    descripcion: str
    totales: dict[str, Decimal] = field(default_factory=dict)


@dataclass(frozen=True)
class CierreDetalleCiclo:
    """Vista de datos de un cierre: metadata, planillas y documentos."""

    id: int
    fecha_cierre: date
    vigente: bool
    planillas: list[PlanillaCierre]
    documentos: list[DocumentoEntity]


def _es_numero(valor: Any) -> bool:
    """True si ``valor`` es un número del snapshot (los ``bool`` no cuentan)."""
    return isinstance(valor, int | float | Decimal) and not isinstance(valor, bool)


def _totales_snapshot(datos: dict) -> dict[str, Decimal]:
    """Total por columna numérica del snapshot.

    Una columna entra solo si todos sus valores no nulos son números: las
    columnas de texto (línea, cobranza, propietario, ...) quedan afuera.
    """
    columnas = datos.get("columnas") or []
    filas = datos.get("filas") or []
    totales: dict[str, Decimal] = {}
    for columna in columnas:
        valores = [
            fila.get(columna) for fila in filas if fila.get(columna) is not None
        ]
        if not valores or not all(_es_numero(valor) for valor in valores):
            continue
        total = sum((Decimal(str(valor)) for valor in valores), Decimal("0"))
        totales[str(columna)] = total.quantize(Decimal("0.01"))
    return totales


def _anio_mes(cierre: CierreEntity) -> int:
    """Período ``anio*100+mes`` del ciclo del cierre (para el nombre del Excel)."""
    ciclo = cierre.ciclo
    return ciclo.anio_mes or (ciclo.anio * 100 + ciclo.mes)


def _validar_ciclo(uow: UnitOfWorkPort, ciclo_id: int) -> None:
    if uow.ciclos.get_x_id(ciclo_id) is None:
        raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")


def _cierre_del_ciclo(
    uow: UnitOfWorkPort, ciclo_id: int, cierre_id: int
) -> CierreEntity:
    """Cierre ``cierre_id`` validando que pertenezca a ``ciclo_id``."""
    cierre = uow.cierres.get_cierre_x_id(cierre_id)
    if cierre is None or cierre.ciclo.id != ciclo_id:
        raise CierreNoEncontradoError(cierre_id)
    return cierre


class ListarCierresCicloUseCase:
    """Historial de cierres del ciclo, del más reciente al más viejo."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, ciclo_id: int) -> list[CierreResumenCiclo]:
        with self.uow as uow:
            _validar_ciclo(uow, ciclo_id)
            cierres = uow.cierres.get_cierres_x_ciclo(ciclo_id)
            ids = [cierre.id for cierre in cierres]
            # Conteos de toda la lista en una sola consulta por repo (antes
            # eran dos consultas por cierre).
            planillas = uow.datasets.contar_datasets_por_cierre(ids)
            documentos = uow.documentos.contar_documentos_por_cierre(ids)
            resumenes = [
                CierreResumenCiclo(
                    id=cierre.id,
                    fecha_cierre=cierre.fecha_cierre,
                    vigente=cierre.vigente,
                    cant_planillas=planillas.get(cierre.id, 0),
                    cant_documentos=documentos.get(cierre.id, 0),
                )
                for cierre in cierres
            ]
        # El "más reciente" es el de fecha de cierre mayor; a igual fecha, el
        # último creado (id mayor).
        return sorted(
            resumenes,
            key=lambda resumen: (resumen.fecha_cierre, resumen.id),
            reverse=True,
        )


class DetalleCierreCicloUseCase:
    """Vista de datos de un cierre del ciclo (snapshot congelado al cerrar)."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, ciclo_id: int, cierre_id: int) -> CierreDetalleCiclo:
        with self.uow as uow:
            _validar_ciclo(uow, ciclo_id)
            cierre = _cierre_del_ciclo(uow, ciclo_id, cierre_id)
            planillas = [
                PlanillaCierre(
                    planilla_id=dataset.planilla.id,
                    nombre=dataset.planilla.nombre,
                    descripcion=dataset.planilla.descripcion or "",
                    totales=_totales_snapshot(dataset.datos or {}),
                )
                for dataset in uow.datasets.get_datasets(cierre_id=cierre_id)
            ]
            documentos = uow.documentos.get_x_cierre(cierre_id)
            return CierreDetalleCiclo(
                id=cierre.id,
                fecha_cierre=cierre.fecha_cierre,
                vigente=cierre.vigente,
                planillas=planillas,
                documentos=documentos,
            )


def _sanitizar(texto: str) -> str:
    """Reemplaza los caracteres inválidos de Excel (``\\ / * ? : [ ]``) por ``_``."""
    return "".join(
        "_" if caracter in _CARACTERES_INVALIDOS_EXCEL else caracter
        for caracter in texto
    )


def _titulo_hoja(nombre_planilla: str, anio_mes: int) -> str:
    """Título de la hoja: nombre de la planilla + período, tope 31 caracteres."""
    return _sanitizar(f"{nombre_planilla}_{anio_mes}")[:_LARGO_MAXIMO_HOJA]


def _nombre_archivo(nombre_planilla: str, anio_mes: int) -> str:
    """Nombre del adjunto: nombre de la planilla sin espacios + período."""
    return f"{_sanitizar(nombre_planilla.replace(' ', '_'))}_{anio_mes}.xlsx"


def _excel_del_snapshot(datos: dict, titulo: str) -> bytes:
    """Arma el `.xlsx` de un snapshot: fila 1 = columnas en negrita, luego filas.

    Es genérico a propósito: no depende de las columnas de cada planilla, solo
    del orden de ``datos["columnas"]`` y de las ``datos["filas"]`` guardadas al
    cerrar el ciclo.
    """
    columnas = datos.get("columnas") or []
    filas = datos.get("filas") or []
    wb = Workbook()
    ws = wb.active
    ws.title = titulo
    ws.append(columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for fila in filas:
        ws.append([fila.get(columna, "") for columna in columnas])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


class ExportarCierreExcelUseCase:
    """Excel de una planilla del snapshot de un cierre.

    Devuelve `(contenido, nombre_archivo)`: los bytes del `.xlsx` armado desde
    `dataset.datos` (no desde la query viva) y el nombre del adjunto derivado
    del nombre de la planilla (por ejemplo `Planilla_General_-_Linea_202610.xlsx`).
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self, ciclo_id: int, cierre_id: int, planilla_id: int
    ) -> tuple[bytes, str]:
        with self.uow as uow:
            _validar_ciclo(uow, ciclo_id)
            cierre = _cierre_del_ciclo(uow, ciclo_id, cierre_id)
            anio_mes = _anio_mes(cierre)
            datasets = uow.datasets.get_datasets(
                cierre_id=cierre_id, planilla_id=planilla_id
            )
        if not datasets:
            raise ValueError(
                f"El cierre id={cierre_id} no tiene la planilla id={planilla_id}"
            )
        dataset = datasets[0]
        nombre_planilla = dataset.planilla.nombre if dataset.planilla else ""
        contenido = _excel_del_snapshot(
            dataset.datos or {}, _titulo_hoja(nombre_planilla, anio_mes)
        )
        return contenido, _nombre_archivo(nombre_planilla, anio_mes)
