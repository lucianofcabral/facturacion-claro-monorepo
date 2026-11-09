from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoPlanEnum,
)


class FacturaEdit(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    fecha_emision: date | None
    fecha_vencimiento: date | None

    def __str__(self) -> str:
        return f"FacturaEdit(id={self.id}, fecha_emision={self.fecha_emision}, fecha_vencimiento={self.fecha_vencimiento}, tipo={self.tipo_factura})"


class CicloEdit(BaseModel):
    """Edición de fechas de un ciclo de facturación (id + campos a cambiar)."""

    model_config = ConfigDict(frozen=True)

    id: int
    fecha_inicio: date | None
    fecha_fin: date | None

    def __str__(self) -> str:
        return (
            f"CicloEdit(id={self.id}, fecha_inicio={self.fecha_inicio}, "
            f"fecha_fin={self.fecha_fin})"
        )


class ConceptoEdit(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    descripcion: str | None = Field(None, min_length=3, max_length=120)
    tipo_concepto: TipoConceptoEnum | None = None
    extra_factura: bool | None = None

    def __eq__(self, other: ConceptoEdit) -> bool:
        return self.id == other.id

    def __str__(self) -> str:
        return f"ConceptoEdit(id='{self.id}', descripcion='{self.descripcion}', tipo_concepto={self.tipo_concepto})"


class PlanEdit(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    descripcion: str | None = Field(None, min_length=1, max_length=50)
    tipo_plan: TipoPlanEnum | None = None
    active: bool | None = True

    def __eq__(self, other: PlanEdit) -> bool:
        return self.id == other.id

    def __str__(self) -> str:
        return f"PlanEdit(id='{self.id}', descripcion='{self.descripcion}', tipo_plan='{self.tipo_plan}')"


class CobranzaEdit(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    descripcion: str | None = Field(None, min_length=3, max_length=120)

    def __eq__(self, other: CobranzaEdit) -> bool:
        return self.id == other.id

    def __str__(self) -> str:
        return f"CobranzaEdit(id='{self.id}', descripcion='{self.descripcion}')"


class LineaEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    id: int
    cobranza_id: int | None = None
    condicion: CondicionEnum | None = None
    propietario: str | None = Field(None, max_length=120)
    usuario: str | None = Field(None, max_length=120)
    obs: str | None = Field(None, max_length=255)
    active: bool | None = Field(None)

    def __eq__(self, other: LineaEdit) -> bool:
        return self.id == other.id

    def __str__(self) -> str:
        return f"LineaEdit(id='{self.id}', cobranza_id='{self.cobranza_id}', condicion='{self.condicion}', propietario='{self.propietario}', usuario='{self.usuario}', obs='{self.obs}')"


class EquipoEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    id: int
    linea_id: int | None = None
    descripcion: str = Field(max_length=120)
    nro_serie: str | None = Field(default=None)
    cobranza_id: int | None = None
    condicion: CondicionEnum | None = None
    aniomes_primera_cuota: int | None = None
    aniomes_ultima_cuota: int | None = None
    cant_cuotas: int | None = Field(default=None, ge=0)
    valor_equipo_neto: float | None = None
    valor_equipo_impuestos: float | None = None
    valor_equipo_bruto: float | None = None

    def __eq__(self, other: EquipoEdit) -> bool:
        return self.id == other.id

    def __str__(self) -> str:
        return (
            f"EquipoEdit(id={self.id}, linea_id={self.linea_id}, descripcion={self.descripcion}, cobranza_id={self.cobranza_id}, "
            f"condicion={self.condicion}, aniomes_primera_cuota={self.aniomes_primera_cuota}, "
            f"aniomes_ultima_cuota={self.aniomes_ultima_cuota}, cant_cuotas={self.cant_cuotas}, "
            f"monto_cuota_neto={self.valor_equipo_neto}, monto_cuota_impuestos={self.valor_equipo_impuestos}, "
            f"monto_cuota_bruto={self.valor_equipo_bruto}, valor_equipo_neto={self.valor_equipo_neto}, "
            f"valor_equipo_impuestos={self.valor_equipo_impuestos}, valor_equipo_bruto={self.valor_equipo_bruto}, "
            f"descripcion='{self.descripcion}', nro_serie='{self.nro_serie}')"
        )


class CuotaEquipoEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    equipo_id: int
    ciclo_id: int
    nro_cuota: int
    monto_cuota_neto: float | None = None
    monto_cuota_impuestos: float | None = None
    monto_cuota_bruto: float | None = None

    def __eq__(self, other: CuotaEquipoEdit) -> bool:
        return (
            self.equipo_id == other.equipo_id
            and self.ciclo_id == other.ciclo_id
            and self.nro_cuota == other.nro_cuota
        )

    def __str__(self) -> str:
        return f"CuotaEquipoEdit(equipo_id={self.equipo_id}, ciclo_id={self.ciclo_id}, nro_cuota={self.nro_cuota}, monto_cuota_neto={self.monto_cuota_neto}, monto_cuota_impuestos={self.monto_cuota_impuestos}, monto_cuota_bruto={self.monto_cuota_bruto})"


class ConsumoLineaEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    id: int
    fin_bonificacion: str | None = Field(default="")
    cantidad: Decimal | None = None
    monto_neto: Decimal | None = Field(None, decimal_places=2)
    monto_impuestos: Decimal | None = Field(None, decimal_places=2)
    monto_bruto: Decimal | None = Field(None, decimal_places=2)
    equipo_id: int | None = None

    def __str__(self) -> str:
        return (
            f"ConsumoLineaEdit(id={self.id}, "
            f"fin_bonificacion='{self.fin_bonificacion}', "
            f"cantidad={self.cantidad}, monto_neto={self.monto_neto}, "
            f"monto_impuestos={self.monto_impuestos}, monto_bruto={self.monto_bruto}, "
            f"equipo_id={self.equipo_id})"
        )


class CargoCicloEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    id: int
    fin_bonificacion: str | None = None
    cantidad: float | None = None
    monto_neto: float | None = Field(None, decimal_places=2)
    monto_impuestos: float | None = Field(None, decimal_places=2)
    monto_bruto: float | None = Field(None, decimal_places=2)

    def __str__(self) -> str:
        return (
            f"CargoCicloEdit(id={self.id}, fin_bonificacion='{self.fin_bonificacion}', cantidad={self.cantidad}, "
            f"monto_neto={self.monto_neto}, monto_impuestos={self.monto_impuestos}, "
            f"monto_bruto={self.monto_bruto})"
        )


class DocumentoEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    document_hash: str = Field(min_length=64, max_length=64)
    cierre_id: int | None = None
    tipo: str | None = None
    nombre: str | None = None
    contenido: bytes | None = None
    tamanio: int | None = Field(None, ge=0)
    mime: str | None = Field(None, max_length=100)
    descripcion: str | None = Field(None, max_length=500)


class CierreEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    id: int
    fecha_cierre: date | None = None
    vigente: bool | None = None


class PlanillaEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    id: int
    descripcion: str = Field(max_length=255)


class DatasetEdit(BaseModel):
    model_config = ConfigDict(frozen=True, order=True)

    cierre_id: int
    planilla_id: int
    datos: dict | None = Field(default_factory=dict)


class UsuarioPasswordEdit(BaseModel):
    """Cambio de contraseña de un usuario (id + nueva contraseña en claro)."""

    model_config = ConfigDict(frozen=True)

    id: int
    password: str = Field(min_length=8, max_length=128)
