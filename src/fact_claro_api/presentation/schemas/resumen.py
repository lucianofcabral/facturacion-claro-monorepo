"""Schemas de la API para el resumen por línea.

Para la respuesta del resumen se reutiliza el DTO de dominio
(`ResumenLineaPreview`), que ya es Pydantic y no expone datos sensibles. Solo
se define el schema del selector de cobranzas, que el caso de uso entrega como
pares `(cod_cobranza, descripcion)`.
"""

from pydantic import BaseModel


class CobranzaSnapshot(BaseModel):
    """Cobranza presente en el snapshot "general" del cierre vigente.

    Alimenta el selector de la UI sin consultar el maestro de cobranzas.
    """

    cod_cobranza: str
    cobranza: str | None
