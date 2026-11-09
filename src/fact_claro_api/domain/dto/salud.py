"""DTOs de consultas de salud de datos."""

from typing import Literal

from pydantic import BaseModel


class ChequeoSalud(BaseModel):
    """Resultado de un chequeo puntual sobre la calidad de los datos."""

    nombre: str
    count: int
    estado: Literal["ok", "alerta"]
    items: list[str] = []
