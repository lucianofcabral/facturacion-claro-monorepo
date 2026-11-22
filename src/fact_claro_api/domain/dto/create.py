from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoFacturaEnum,
    TipoPlanEnum,
)


class CicloCreate(BaseModel):
    """DTO para crear un ciclo nuevo desde las fechas del CSV."""

    anio: int
    mes: int
    anio_mes: int
    nombre_corto: str = Field(max_length=10)
    nombre_largo: str = Field(max_length=50)
    fecha_inicio: date | None = None
    fecha_fin: date | None = None


class FacturaCreate(BaseModel):
    ciclo_id: int
    nro_factura: str = Field(min_length=3, max_length=20)
    fecha_emision: date | None
    fecha_vencimiento: date | None
    tipo_factura: TipoFacturaEnum

    @field_validator("nro_factura")
    @classmethod
    def validar_y_limpiar(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit():
            raise ValueError(f"nro_factura debe contener solo dígitos: '{v}'")
        return v


class ConceptoCreate(BaseModel):
    id_concepto: str = Field(min_length=3, max_length=10)
    descripcion: str | None = Field(None, min_length=3, max_length=120)
    tipo_concepto: TipoConceptoEnum | None = None
    extra_factura: bool | None = None

    @field_validator("id_concepto")
    @classmethod
    def validar_y_limpiar(cls, v: str) -> str:
        return v.strip()


class PlanCreate(BaseModel):
    id_plan: str = Field(min_length=3, max_length=10)
    descripcion: str | None = Field(None, min_length=1, max_length=50)
    tipo_plan: TipoPlanEnum | None = None

    @field_validator("id_plan")
    @classmethod
    def validar_y_limpiar(cls, v: str) -> str:
        v = v.strip()
        return v


class CobranzaCreate(BaseModel):
    cod_cobranza: str = Field(min_length=3, max_length=12)
    descripcion: str = Field(min_length=3, max_length=120)


class LineaCreate(BaseModel):
    nro_linea: str = Field(min_length=4, max_length=25)
    cobranza_id: int | None = None
    condicion: CondicionEnum | None = None
    propietario: str | None = Field(default=None, max_length=120)
    usuario: str | None = Field(default=None, max_length=120)
    obs: str | None = Field(default=None, max_length=255)
    suspendida: bool = Field(default=False)
    active: bool = Field(default=True)

    @field_validator("nro_linea")
    @classmethod
    def validar_y_limpiar(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit():
            raise ValueError(f"nro_linea debe contener solo dígitos: '{v}'")
        return v


class CuotaEquipoMontoCreate(BaseModel):
    """Montos de una cuota ya editada en la previsualización del alta (S6).

    No lleva `nro_cuota`: el orden de la lista fija el número de cuota.
    """

    monto_cuota_neto: Decimal
    monto_cuota_impuestos: Decimal
    monto_cuota_bruto: Decimal


class CuotaEquipoGuardarItemCreate(BaseModel):
    """Una cuota NO pagada tal como la manda el "Guardar" del formulario (S9).

    Los montos se persisten tal cual vienen (no se recalculan) y no llevan
    `nro_cuota`: el número se renumera 1..N por orden de periodo.
    """

    ciclo_id: int
    monto_cuota_neto: Decimal
    monto_cuota_impuestos: Decimal
    monto_cuota_bruto: Decimal


class EquipoCreate(BaseModel):
    linea_id: int
    descripcion: str = Field(max_length=120)
    nro_serie: str | None = Field(default="")
    cobranza_id: int | None = None
    condicion: CondicionEnum | None = None
    aniomes_primera_cuota: int
    valor_equipo_neto: float | None = 0.0
    valor_equipo_impuestos: float | None = 0.0
    valor_equipo_bruto: float | None = 0.0
    cant_cuotas: int | None = Field(default=None, ge=1)
    cuotas: list[CuotaEquipoMontoCreate] | None = None

    @field_validator("condicion")
    @classmethod
    def validar_condicion_no_ese(cls, v: CondicionEnum | None) -> CondicionEnum | None:
        if v == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
            raise ValueError(
                "la condición 'Empleados Solo Excedentes' no está permitida"
            )
        return v


class CuotaEquipoCreate(BaseModel):
    equipo_id: int
    ciclo_id: int
    cobranza_id: int
    condicion: CondicionEnum
    nro_cuota: int
    monto_cuota_neto: Decimal
    monto_cuota_impuestos: Decimal
    monto_cuota_bruto: Decimal

    @field_validator("condicion")
    @classmethod
    def validar_condicion_no_ese(cls, v: CondicionEnum) -> CondicionEnum:
        if v == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
            raise ValueError(
                "la condición 'Empleados Solo Excedentes' no está permitida"
            )
        return v


class ConsumoLineaCreate(BaseModel):
    factura_id: int
    linea_id: int
    plan_id: int | None
    concepto_id: int
    equipo_id: int | None = None
    fin_bonificacion: date | None = None
    cantidad: Decimal | None = Field(default=0.0)
    monto_neto: Decimal | None = Field(default=0.0, decimal_places=2)
    monto_impuestos: Decimal | None = Field(default=0.0, decimal_places=2)
    monto_bruto: Decimal | None = Field(default=0.0, decimal_places=2)


class CargoCicloCreate(BaseModel):
    factura_id: int
    concepto_id: int
    fin_bonificacion: date | None = None
    cantidad: Decimal | None = Field(default=0.0)
    monto_neto: Decimal | None = Field(default=0.0, decimal_places=2)
    monto_impuestos: Decimal | None = Field(default=0.0, decimal_places=2)
    monto_bruto: Decimal | None = Field(default=0.0, decimal_places=2)


class DocumentoCreate(BaseModel):
    document_hash: str = Field(min_length=64, max_length=64)
    ciclo_id: int
    cierre_id: int | None = None
    tipo: str = Field(min_length=1, max_length=100)
    nombre: str = Field(min_length=1, max_length=255)
    tamanio: int = Field(0, ge=0)
    contenido: bytes | None = None
    mime: str = Field("", max_length=100)
    descripcion: str = Field("", max_length=500)


class CierreCreate(BaseModel):
    ciclo_id: int
    fecha_cierre: date = Field(default_factory=date.today)
    vigente: bool = False


class PlanillaCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=255)
    descripcion: str | None = Field(default=None, max_length=255)


class DatasetCreate(BaseModel):
    cierre_id: int
    planilla_id: int
    datos: dict


class UsuarioCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password_hash: str = Field(min_length=20, max_length=100)
    role: str = Field(default="user", max_length=20)
