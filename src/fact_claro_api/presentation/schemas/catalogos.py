"""Schemas de request de la API para escribir catálogos.

Los `*UpdateRequest` replican los constraints de los `*Edit` del dominio
(`domain/dto/edit.py`) pero sin `id`: la ruta lo toma del path y arma el DTO
de edición. Así el 422 por datos inválidos lo produce la validación del
request y no una excepción dentro de la ruta. Los bodies de creación reusan
tal cual los DTO create del dominio.
"""

from pydantic import BaseModel, Field

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoPlanEnum,
)


class ConceptoUpdateRequest(BaseModel):
    descripcion: str | None = Field(None, min_length=3, max_length=120)
    tipo_concepto: TipoConceptoEnum | None = None
    extra_factura: bool | None = None


class PlanUpdateRequest(BaseModel):
    descripcion: str | None = Field(None, min_length=1, max_length=50)
    tipo_plan: TipoPlanEnum | None = None
    active: bool | None = True


class LineaUpdateRequest(BaseModel):
    cobranza_id: int | None = None
    condicion: CondicionEnum | None = None
    propietario: str | None = Field(None, max_length=120)
    usuario: str | None = Field(None, max_length=120)
    obs: str | None = Field(None, max_length=255)
    active: bool | None = Field(None)


class CobranzaUpdateRequest(BaseModel):
    descripcion: str | None = Field(None, min_length=3, max_length=120)
