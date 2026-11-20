"""Schemas de la API para el hub de un ciclo.

Solo se define el resumen de documentos (sin el contenido binario); el resto
de las respuestas reutiliza entidades/DTOs de dominio ya existentes.
"""

from datetime import datetime

from pydantic import BaseModel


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
