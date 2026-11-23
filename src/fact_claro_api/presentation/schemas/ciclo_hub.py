"""Schemas de la API para el hub de un ciclo.

Solo se define el resumen de documentos (sin el contenido binario) y el
envoltorio de los importes del ciclo; el resto de las respuestas reutiliza
entidades/DTOs de dominio ya existentes.
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from fact_claro_api.domain.dto.consultas import AsientoValores, FacturaValores


class DocumentoResumen(BaseModel):
    """Metadatos de un documento del ciclo, sin el contenido binario.

    `document_hash` es el identificador del documento (PK lógico); se usa
    para descargarlo en `GET /ciclos/{ciclo_id}/documentos/{document_hash}`.
    """

    document_hash: str
    ciclo_id: int
    cierre_id: int | None
    tipo: str
    nombre: str
    tamanio: int
    mime: str
    descripcion: str
    creado: datetime


class ImportesCicloResponse(BaseModel):
    """Importes de un ciclo: los desgloses de la factura y del asiento.

    Reutiliza los DTOs de dominio (`FacturaValores` y `AsientoValores`), así
    que los `Decimal` se serializan como string, igual que en `CicloCard`.
    """

    factura: FacturaValores
    asiento: AsientoValores


class CierreResumen(BaseModel):
    """Un cierre del historial del ciclo (tarjeta de la pestaña "Cierres").

    `cant_planillas` es la cantidad de planillas del snapshot guardado al
    cerrar y `cant_documentos` la de documentos atados a ese cierre (factura
    y asiento PDF).
    """

    id: int
    fecha_cierre: date
    vigente: bool
    cant_planillas: int
    cant_documentos: int


class PlanillaCierreResumen(BaseModel):
    """Una planilla del snapshot del cierre, con sus totales por columna.

    `planilla_id` es la clave estable de la planilla (el nombre es
    descriptivo: "Planilla General - Linea", ...) y es lo que se usa para
    pedir el Excel de esa planilla del cierre. `totales` solo trae las
    columnas numéricas del snapshot (etiqueta = nombre de la columna) y los
    `Decimal` se serializan como string.
    """

    planilla_id: int
    nombre: str
    descripcion: str
    totales: dict[str, Decimal]


class CierreDetalle(BaseModel):
    """Vista de datos de un cierre: metadata, planillas y documentos."""

    id: int
    fecha_cierre: date
    vigente: bool
    planillas: list[PlanillaCierreResumen]
    documentos: list[DocumentoResumen]
