"""Schemas de request de la API para equipos.

``EquipoUpdateRequest`` replica los constraints de ``EquipoEdit`` del dominio
pero sin ``id`` (la ruta lo toma del path). La ``descripcion`` es obligatoria
porque ``EquipoEdit`` la exige. Los campos derivados de las cuotas
(``aniomes_ultima_cuota``, ``cant_cuotas``) no se editan desde acá: los maneja
la gestión de cuotas.
"""

from pydantic import BaseModel, Field

from fact_claro_api.domain.domain_enums import CondicionEnum


class EquipoUpdateRequest(BaseModel):
    descripcion: str = Field(max_length=120)
    nro_serie: str | None = Field(default=None)
    cobranza_id: int | None = None
    condicion: CondicionEnum | None = None
    aniomes_primera_cuota: int | None = None
    valor_equipo_neto: float | None = None
    valor_equipo_impuestos: float | None = None
    valor_equipo_bruto: float | None = None


class CuotaEquipoUpdateRequest(BaseModel):
    """Montos editables de una cuota (PUT /equipos/{id}/cuotas/{ciclo_id}).

    Parcial: solo se actualizan los campos enviados. El ``nro_cuota`` lo pinea
    del persistido el use case.
    """

    monto_cuota_neto: float | None = None
    monto_cuota_impuestos: float | None = None
    monto_cuota_bruto: float | None = None


class CuotaEquipoCreateRequest(BaseModel):
    """Alta de cuota (POST /equipos/{id}/cuotas).

    La cobranza y la condición se derivan del equipo en el use case.
    """

    ciclo_id: int
    monto_cuota_neto: float
    monto_cuota_impuestos: float
    monto_cuota_bruto: float


class CuotaEquipoGuardarItem(BaseModel):
    """Una cuota NO pagada del "Guardar" del formulario (S9).

    ``PUT /equipos/{id}/cuotas`` reemplaza TODAS las cuotas no pagadas del
    equipo por la lista de estos items; las pagadas quedan intactas. Los
    montos se persisten tal cual vienen (no se recalculan) y el ``nro_cuota``
    no viaja: lo renumera el use case por orden de periodo.
    """

    ciclo_id: int
    monto_cuota_neto: float
    monto_cuota_impuestos: float
    monto_cuota_bruto: float
