"""Schemas de la API para ciclos.

Para las respuestas de lectura se reutilizan los DTOs de dominio
(`CicloCard`, `CicloConCierre`), que ya son Pydantic y no exponen datos
sensibles. Solo se define el envoltorio de paginación.
"""

from pydantic import BaseModel

from fact_claro_api.domain.dto.consultas import CicloCard


class PaginaCiclos(BaseModel):
    total: int
    items: list[CicloCard]


class ImportarCicloResponse(BaseModel):
    """Resultado del import de un ciclo: conteos creados e importados.

    Mismo shape que `ImportCicloResult` (use case), que no es un modelo
    Pydantic: el router lo serializa con `dataclasses.asdict`.
    """

    ciclo_id: int
    facturas: int
    conceptos: int
    planes: int
    lineas: int
    consumos: int
    cargos: int
    reemplazado: bool
