from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoFacturaEnum,
    TipoPlanEnum,
)


class CicloEntity(BaseModel):
    """Representa un ciclo de facturación con año y mes."""

    model_config = ConfigDict(frozen=True)

    id: int
    anio: int
    mes: int
    anio_mes: int | None = None
    nombre_corto: str | None = None
    nombre_largo: str | None = None
    fecha_inicio: date | None = None
    fecha_fin: date | None = None

    def __str__(self) -> str:
        return f"CicloEntity(anio={self.anio}, mes={self.mes}, anio_mes={self.anio_mes}, nombre_corto='{self.nombre_corto}', nombre_largo='{self.nombre_largo}', fecha_inicio={self.fecha_inicio}, fecha_fin={self.fecha_fin})"

    def __hash__(self) -> int:
        return hash((self.anio, self.mes))


class FacturaEntity(BaseModel):
    """
    Representa una factura con sus atributos principales.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    ciclo: CicloEntity
    nro_factura: str = Field(min_length=3, max_length=35)
    tipo_factura: TipoFacturaEnum
    fecha_emision: date | None = None
    fecha_vencimiento: date | None = None

    def __str__(self) -> str:
        return (
            f"FacturaEntity(nro_factura='{self.nro_factura}', "
            f"fecha_emision={self.fecha_emision}, fecha_vencimiento={self.fecha_vencimiento}, "
            f"tipo='{self.tipo_factura}')"
        )


class ConceptoEntity(BaseModel):
    """
    Representa un concepto con su identificador, descripción y tipo de servicio.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    id_concepto: str = Field(..., min_length=3, max_length=10)
    concepto: str | None = Field(None, min_length=3)
    tipo_concepto: TipoConceptoEnum | None = None
    extra_factura: bool | None = None

    def __eq__(self, other: ConceptoEntity) -> bool:
        return self.id_concepto == other.id_concepto

    def __str__(self) -> str:
        return f"ConceptoEntity(id_concepto='{self.id_concepto}', concepto='{self.concepto}', tipo_concepto='{self.tipo_concepto}', extra_factura={self.extra_factura})"


class PlanEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    id_plan: str = Field(min_length=3, max_length=10)
    descripcion: str | None = Field(None, min_length=1, max_length=64)
    tipo_plan: TipoPlanEnum | None = None
    active: bool | None = True

    def __eq__(self, other: PlanEntity) -> bool:
        return self.id_plan == other.id_plan

    def __str__(self) -> str:
        return f"PlanEntity(id_plan='{self.id_plan}', descripcion='{self.descripcion}', tipo_plan='{self.tipo_plan}')"


class CobranzaEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    cod_cobranza: str = Field(min_length=3, max_length=12)
    cobranza: str | None = Field(None, min_length=3, max_length=120)

    def __str__(self) -> str:
        return f"CobranzaEntity(cod_cobranza='{self.cod_cobranza}', cobranza='{self.cobranza}')"


class LineaEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    nro_linea: str = Field(min_length=4, max_length=25)
    cobranza: CobranzaEntity | None = None
    condicion: CondicionEnum | None = None
    propietario: str | None = Field(None, min_length=3, max_length=120)
    usuario: str | None = Field(None, min_length=3, max_length=120)
    obs: str | None = Field(None, max_length=255)
    suspendida: bool | None = False
    active: bool | None = True

    def __str__(self) -> str:
        return (
            f"LineaEntity(nro_linea='{self.nro_linea}', cobranza={self.cobranza}, "
            f"condicion={self.condicion}, propietario='{self.propietario}', "
            f"usuario='{self.usuario}', obs='{self.obs}', suspendida={self.suspendida}, active={self.active})"
        )


class EquipoEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    linea: LineaEntity
    descripcion: str = Field(max_length=120)
    nro_serie: str | None = None
    cobranza: CobranzaEntity | None = None
    condicion: CondicionEnum | None = None
    aniomes_primera_cuota: int
    aniomes_ultima_cuota: int | None = None
    cant_cuotas: int | None = Field(None, ge=0)
    valor_equipo_neto: float | None = None
    valor_equipo_impuestos: float | None = None
    valor_equipo_bruto: float | None = None

    def __str__(self) -> str:
        return (
            f"EquipoEntity(id={self.id}, linea={self.linea}, cobranza={self.cobranza}, "
            f"condicion={self.condicion}, aniomes_primera_cuota={self.aniomes_primera_cuota}, "
            f"aniomes_ultima_cuota={self.aniomes_ultima_cuota}, cant_cuotas={self.cant_cuotas}, "
            f"valor_equipo_neto={self.valor_equipo_neto}, "
            f"valor_equipo_impuestos={self.valor_equipo_impuestos}, valor_equipo_bruto={self.valor_equipo_bruto}, "
            f"descripcion='{self.descripcion}', nro_serie='{self.nro_serie}')"
        )


class CuotaEquipoEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    equipo: EquipoEntity
    ciclo: CicloEntity
    nro_cuota: int
    condicion: CondicionEnum | None = None
    monto_cuota_neto: float
    monto_cuota_impuestos: float
    monto_cuota_bruto: float

    def __str__(self) -> str:
        return (
            f"CuotaEquipoEntity(equipo={self.equipo}, ciclo={self.ciclo}, nro_cuota={self.nro_cuota}, "
            f"monto_cuota_neto={self.monto_cuota_neto}, "
            f"monto_cuota_impuestos={self.monto_cuota_impuestos}, monto_cuota_bruto={self.monto_cuota_bruto})"
        )


class ConsumoLineaEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    factura: FacturaEntity
    linea: LineaEntity
    concepto: ConceptoEntity
    plan: PlanEntity | None
    equipo_id: int | None = None
    equipo_descripcion: str | None = None
    cantidad: float | None = 0.0
    monto_neto: float | None = 0
    monto_impuestos: float | None = 0
    monto_bruto: float | None = 0

    def __str__(self) -> str:
        return (
            f"ConsumoLineaEntity(factura={self.factura}, linea={self.linea}, "
            f"concepto={self.concepto}, plan={self.plan}, equipo_id={self.equipo_id}, "
            f"cantidad={self.cantidad}, monto_neto={self.monto_neto}, "
            f"monto_impuestos={self.monto_impuestos}, monto_bruto={self.monto_bruto})"
        )


class CargoCicloEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    concepto: ConceptoEntity
    factura: FacturaEntity
    cantidad: float = 0
    monto_neto: float = 0
    monto_impuestos: float = 0
    monto_bruto: float = 0
    extra_factura: bool | None = None

    def __str__(self) -> str:
        return (
            f"CargoCicloEntity(concepto={self.concepto}, factura={self.factura}, "
            f"extra_factura={self.extra_factura}, cantidad={self.cantidad}, "
            f"monto_neto={self.monto_neto}, monto_impuestos={self.monto_impuestos}, "
            f"monto_bruto={self.monto_bruto})"
        )


class DocumentoEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    document_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    ciclo_id: int
    cierre_id: int | None = None
    tipo: str = Field(min_length=1, max_length=100)
    nombre: str = Field(min_length=1, max_length=255)
    contenido: bytes | None = None
    tamanio: int = Field(0, ge=0)
    mime: str = Field("", max_length=100)
    descripcion: str = Field("", max_length=255)
    creado: datetime = Field(default_factory=datetime.now)

    def __str__(self) -> str:
        return (
            f"DocumentoEntity(document_hash='{self.document_hash}', "
            f"tipo='{self.tipo}', nombre='{self.nombre}', tamanio={self.tamanio}, mime='{self.mime}', "
            f"descripcion='{self.descripcion}', creado={self.creado})"
        )

    def __eq__(self, other: DocumentoEntity) -> bool:
        return (
            self.document_hash == other.document_hash
            and self.tipo == other.tipo
            and self.nombre == other.nombre
            and self.tamanio == other.tamanio
            and self.mime == other.mime
            and self.descripcion == other.descripcion
            and self.creado == other.creado
        )


class CierreEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    ciclo: CicloEntity
    fecha_cierre: date = Field(default_factory=date.today)
    vigente: bool

    def __str__(self) -> str:
        return f"CierreEntity(ciclo={self.ciclo}, fecha_cierre={self.fecha_cierre}, vigente={self.vigente})"


class PlanillaEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    nombre: str = Field(min_length=1, max_length=255)
    descripcion: str | None = Field(default=None, max_length=255)

    def __str__(self) -> str:
        return (
            f"PlanillaEntity(nombre='{self.nombre}', descripcion='{self.descripcion}')"
        )


class DatasetEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    cierre: CierreEntity
    planilla: PlanillaEntity
    datos: dict | None = Field(default_factory=dict)

    def __str__(self) -> str:
        return f"DatasetEntity(cierre={self.cierre}, planilla={self.planilla}, datos={self.datos})"


class UsuarioEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    username: str
    password_hash: str
    role: str = "user"
    active: bool = True
    creado: datetime | None = None
