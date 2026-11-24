"""Schemas de la asociación manual de consumos con equipos."""

from pydantic import BaseModel


class AsociarConsumosRequest(BaseModel):
    """Consumos a asociar a un único equipo."""

    consumo_ids: list[int]
    equipo_id: int


class DesasociarConsumosRequest(BaseModel):
    """Consumos a desasociar (equipo_id pasa a NULL)."""

    consumo_ids: list[int]
