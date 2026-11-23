import datetime
import decimal

from sqlalchemy import (
    CHAR,
    REAL,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoFacturaEnum,
    TipoPlanEnum,
)


class Base(DeclarativeBase):
    pass


class CicloOrm(Base):
    __tablename__ = "ciclo"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="ciclo_pkey"),
        UniqueConstraint("anio", "mes", name="uq_anop_mes"),
        Index("idx_ciclo_anio", "anio"),
        Index("idx_ciclo_fecha_fin", "fecha_fin"),
        Index("idx_ciclo_fecha_inicio", "fecha_inicio"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    anio: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    anio_mes: Mapped[int] = mapped_column(Integer, nullable=False)
    nombre_corto: Mapped[str] = mapped_column(String(10), nullable=False)
    nombre_largo: Mapped[str] = mapped_column(String(50), nullable=False)
    fecha_inicio: Mapped[datetime.date | None] = mapped_column(Date)
    fecha_fin: Mapped[datetime.date | None] = mapped_column(Date)

    documentos: Mapped[list[DocumentoOrm]] = relationship(
        "DocumentoOrm", back_populates="ciclo"
    )
    cierres: Mapped[list[CierreOrm]] = relationship("CierreOrm", back_populates="ciclo")
    facturas: Mapped[list[FacturaOrm]] = relationship(
        "FacturaOrm", back_populates="ciclo"
    )
    cuotas_equipo: Mapped[list[CuotaEquipoOrm]] = relationship(
        "CuotaEquipoOrm", back_populates="ciclo"
    )


class CobranzaOrm(Base):
    __tablename__ = "cobranza"
    __table_args__ = (
        CheckConstraint(
            "length(cobranza::text) >= 3 AND length(cobranza::text) <= 120",
            name="chk_cobranza_longitud",
        ),
        CheckConstraint(
            "length(cod_cobranza::text) >= 3 AND length(cod_cobranza::text) <= 12",
            name="chk_cod_cobranza_longitud",
        ),
        PrimaryKeyConstraint("id", name="cobranza_pkey"),
        UniqueConstraint("cod_cobranza", name="uq_cod_cobranza"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cod_cobranza: Mapped[str] = mapped_column(CITEXT, nullable=False)
    descripcion: Mapped[str] = mapped_column(CITEXT, nullable=False)

    lineas: Mapped[list[LineaOrm]] = relationship("LineaOrm", back_populates="cobranza")
    equipos: Mapped[list[EquipoOrm]] = relationship(
        "EquipoOrm", back_populates="cobranza"
    )
    cuotas_equipo: Mapped[list[CuotaEquipoOrm]] = relationship(
        "CuotaEquipoOrm", back_populates="cobranza"
    )


class ConceptoOrm(Base):
    __tablename__ = "concepto"
    __table_args__ = (
        CheckConstraint(
            "length(id_concepto::text) >= 3 AND length(id_concepto::text) <= 12",
            name="chk_id_concepto_longitud",
        ),
        PrimaryKeyConstraint("id", name="concepto_pkey"),
        UniqueConstraint("id_concepto", name="uq_id_concepto"),
        Index("idx_tipo_concepto", "tipo_concepto"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_concepto: Mapped[str] = mapped_column(CITEXT, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(CITEXT)
    tipo_concepto: Mapped[TipoConceptoEnum | None] = mapped_column(
        Enum(
            TipoConceptoEnum,
            values_callable=lambda cls: [member.value for member in cls],
            name="enum_tipo_concepto",
        )
    )
    extra_factura: Mapped[bool | None] = mapped_column(Boolean)

    cargos_ciclo: Mapped[list[CargoCicloOrm]] = relationship(
        "CargoCicloOrm", back_populates="concepto"
    )
    consumos_linea: Mapped[list[ConsumoLineaOrm]] = relationship(
        "ConsumoLineaOrm", back_populates="concepto"
    )


class DocumentoOrm(Base):
    __tablename__ = "documento"
    __table_args__ = (
        ForeignKeyConstraint(
            ["ciclo_id"],
            ["ciclo.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_ciclo",
        ),
        ForeignKeyConstraint(
            ["cierre_id"],
            ["cierre.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_documento_cierre",
        ),
        CheckConstraint(
            "char_length(document_hash) = 64", name="documento_document_hash_len"
        ),
        CheckConstraint("char_length(nombre::text) >= 1", name="documento_name_len"),
        CheckConstraint("char_length(tipo::text) >= 1", name="documento_type_len"),
        CheckConstraint("tamanio >= 0", name="documento_size_nonneg"),
        PrimaryKeyConstraint("document_hash", name="documento_pkey"),
        Index("idx_documento_cierre", "cierre_id"),
        Index("idx_documento_ciclo", "ciclo_id"),
    )

    document_hash: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    ciclo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cierre_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tipo: Mapped[str] = mapped_column(String(100), nullable=False)
    nombre: Mapped[str] = mapped_column(String(255), nullable=False)
    contenido: Mapped[bytes] = mapped_column(LargeBinary)
    tamanio: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    mime: Mapped[str] = mapped_column(
        String(100), nullable=False, server_default=text("''::character varying")
    )
    descripcion: Mapped[str] = mapped_column(
        String(500), nullable=False, server_default=text("''::character varying")
    )
    creado: Mapped[datetime.datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    ciclo: Mapped[CicloOrm] = relationship("CicloOrm", back_populates="documentos")
    cierre: Mapped[CierreOrm | None] = relationship(
        "CierreOrm", back_populates="documentos"
    )


class PlanOrm(Base):
    __tablename__ = "plan"
    __table_args__ = (
        CheckConstraint(
            "length(id_plan::text) >= 3 AND length(id_plan::text) <= 12",
            name="chk_id_plan_longitud",
        ),
        PrimaryKeyConstraint("id", name="plan_pkey"),
        UniqueConstraint("id_plan", name="uq_id_plan"),
        Index("idx_tipo_plan", "tipo_plan"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_plan: Mapped[str] = mapped_column(CITEXT, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(CITEXT)
    tipo_plan: Mapped[TipoPlanEnum | None] = mapped_column(
        Enum(
            TipoPlanEnum,
            values_callable=lambda cls: [member.value for member in cls],
            name="enum_tipo_plan",
        )
    )
    active: Mapped[bool | None] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )

    consumos_linea: Mapped[list[ConsumoLineaOrm]] = relationship(
        "ConsumoLineaOrm", back_populates="plan"
    )


class FacturaOrm(Base):
    __tablename__ = "factura"
    __table_args__ = (
        CheckConstraint(
            "length(nro_factura::text) >= 3 AND length(nro_factura::text) <= 35",
            name="chk_nro_factura_longitud",
        ),
        ForeignKeyConstraint(
            ["ciclo_id"],
            ["ciclo.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_ciclo",
        ),
        PrimaryKeyConstraint("id", name="factura_pkey"),
        UniqueConstraint("nro_factura", "ciclo_id", name="uq_nro_factura_ciclo"),
        Index("idx_factura_ciclo", "ciclo_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ciclo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    nro_factura: Mapped[str] = mapped_column(String(35), nullable=False)
    tipo_factura: Mapped[TipoFacturaEnum] = mapped_column(
        Enum(
            TipoFacturaEnum,
            values_callable=lambda cls: [member.value for member in cls],
            name="enum_tipo_factura",
        ),
        nullable=False,
    )
    fecha_emision: Mapped[datetime.date | None] = mapped_column(Date)
    fecha_vencimiento: Mapped[datetime.date | None] = mapped_column(Date)

    ciclo: Mapped[CicloOrm] = relationship("CicloOrm", back_populates="facturas")
    cargos_ciclo: Mapped[list[CargoCicloOrm]] = relationship(
        "CargoCicloOrm", back_populates="factura"
    )
    consumos_linea: Mapped[list[ConsumoLineaOrm]] = relationship(
        "ConsumoLineaOrm", back_populates="factura"
    )


class LineaOrm(Base):
    __tablename__ = "linea"
    __table_args__ = (
        ForeignKeyConstraint(
            ["cobranza_id"],
            ["cobranza.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_cobranza",
        ),
        PrimaryKeyConstraint("id", name="linea_pkey"),
        UniqueConstraint("nro_linea", name="uq_nro_linea"),
        Index("idx_condicion", "condicion"),
        Index("idx_condicion_cobranza", "condicion", "cobranza_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nro_linea: Mapped[str] = mapped_column(CITEXT, nullable=False)
    cobranza_id: Mapped[int | None] = mapped_column(Integer)
    condicion: Mapped[CondicionEnum | None] = mapped_column(
        Enum(
            CondicionEnum,
            values_callable=lambda cls: [member.value for member in cls],
            name="enum_condiciones",
        )
    )
    propietario: Mapped[str | None] = mapped_column(CITEXT)
    usuario: Mapped[str | None] = mapped_column(CITEXT)
    obs: Mapped[str | None] = mapped_column(CITEXT)
    suspendida: Mapped[bool | None] = mapped_column(
        Boolean, server_default=text("false")
    )
    active: Mapped[bool | None] = mapped_column(Boolean, server_default=text("true"))

    cobranza: Mapped[CobranzaOrm | None] = relationship(
        "CobranzaOrm", back_populates="lineas"
    )
    consumos_linea: Mapped[list[ConsumoLineaOrm]] = relationship(
        "ConsumoLineaOrm", back_populates="linea"
    )
    equipos: Mapped[list[EquipoOrm]] = relationship("EquipoOrm", back_populates="linea")


class CargoCicloOrm(Base):
    __tablename__ = "cargo_ciclo"
    __table_args__ = (
        ForeignKeyConstraint(
            ["concepto_id"],
            ["concepto.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_concepto",
        ),
        ForeignKeyConstraint(
            ["factura_id"],
            ["factura.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_factura",
        ),
        PrimaryKeyConstraint("id", name="cargo_ciclo_pkey"),
        Index("idx_cargo_ciclo_factura", "factura_id"),
        Index("idx_cargo_ciclo_concepto", "concepto_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    concepto_id: Mapped[int] = mapped_column(Integer, nullable=False)
    factura_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cantidad: Mapped[float | None] = mapped_column(REAL, server_default=text("0"))
    monto_neto: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2), server_default=text("0")
    )
    monto_impuestos: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2), server_default=text("0")
    )
    monto_bruto: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2), server_default=text("0")
    )

    concepto: Mapped[ConceptoOrm] = relationship(
        "ConceptoOrm", back_populates="cargos_ciclo"
    )
    factura: Mapped[FacturaOrm] = relationship(
        "FacturaOrm", back_populates="cargos_ciclo"
    )


class ConsumoLineaOrm(Base):
    __tablename__ = "consumo_linea"
    __table_args__ = (
        ForeignKeyConstraint(
            ["concepto_id"],
            ["concepto.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_concepto",
        ),
        ForeignKeyConstraint(
            ["factura_id"],
            ["factura.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_factura",
        ),
        ForeignKeyConstraint(
            ["linea_id"],
            ["linea.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_linea",
        ),
        ForeignKeyConstraint(
            ["plan_id"],
            ["plan.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_plan",
        ),
        ForeignKeyConstraint(
            ["equipo_id"],
            ["equipo.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_equipo",
        ),
        PrimaryKeyConstraint("id", name="consumo_linea_pkey"),
        Index("idx_consumo_linea_equipo", "equipo_id"),
        Index("idx_consumo_linea_factura", "factura_id"),
        Index("idx_consumo_linea_concepto", "concepto_id"),
        Index("idx_consumo_linea_plan", "plan_id"),
        Index("idx_consumo_linea_linea", "linea_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    factura_id: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_id: Mapped[int | None] = mapped_column(Integer)
    linea_id: Mapped[int] = mapped_column(Integer, nullable=False)
    concepto_id: Mapped[int] = mapped_column(Integer, nullable=False)
    equipo_id: Mapped[int | None] = mapped_column(Integer)
    cantidad: Mapped[float | None] = mapped_column(REAL, server_default=text("0"))
    monto_neto: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2), server_default=text("0")
    )
    monto_impuestos: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2), server_default=text("0")
    )
    monto_bruto: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2), server_default=text("0")
    )

    concepto: Mapped[ConceptoOrm] = relationship(
        "ConceptoOrm", back_populates="consumos_linea"
    )
    factura: Mapped[FacturaOrm] = relationship(
        "FacturaOrm", back_populates="consumos_linea"
    )
    linea: Mapped[LineaOrm] = relationship("LineaOrm", back_populates="consumos_linea")
    plan: Mapped[PlanOrm] = relationship("PlanOrm", back_populates="consumos_linea")
    equipo: Mapped[EquipoOrm | None] = relationship(
        "EquipoOrm", back_populates="consumos_linea"
    )


class EquipoOrm(Base):
    __tablename__ = "equipo"
    __table_args__ = (
        ForeignKeyConstraint(
            ["cobranza_id"],
            ["cobranza.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_cobranza",
        ),
        ForeignKeyConstraint(
            ["linea_id"],
            ["linea.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_linea",
        ),
        PrimaryKeyConstraint("id", name="equipo_pkey"),
        Index("idx_am_pri_cuota", "aniomes_primera_cuota"),
        Index("idx_am_ult_cuo", "aniomes_ultima_cuota"),
        Index("idx_ams", "aniomes_primera_cuota", "aniomes_ultima_cuota"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    linea_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cobranza_id: Mapped[int | None] = mapped_column(Integer)
    condicion: Mapped[CondicionEnum | None] = mapped_column(
        Enum(
            CondicionEnum,
            values_callable=lambda cls: [member.value for member in cls],
            name="enum_condiciones",
        )
    )
    aniomes_primera_cuota: Mapped[int] = mapped_column(Integer, nullable=False)
    aniomes_ultima_cuota: Mapped[int | None] = mapped_column(Integer)
    cant_cuotas: Mapped[int | None] = mapped_column(Integer)
    descripcion: Mapped[str | None] = mapped_column(CITEXT)
    nro_serie: Mapped[str | None] = mapped_column(CITEXT)
    valor_equipo_neto: Mapped[decimal.Decimal | None] = mapped_column(Numeric(18, 2))
    valor_equipo_impuestos: Mapped[decimal.Decimal | None] = mapped_column(
        Numeric(18, 2)
    )
    valor_equipo_bruto: Mapped[decimal.Decimal | None] = mapped_column(Numeric(18, 2))

    cobranza: Mapped[CobranzaOrm | None] = relationship(
        "CobranzaOrm", back_populates="equipos"
    )
    linea: Mapped[LineaOrm] = relationship("LineaOrm", back_populates="equipos")
    cuotas_equipo: Mapped[list[CuotaEquipoOrm]] = relationship(
        "CuotaEquipoOrm", back_populates="equipo"
    )
    consumos_linea: Mapped[list[ConsumoLineaOrm]] = relationship(
        "ConsumoLineaOrm", back_populates="equipo"
    )


class CuotaEquipoOrm(Base):
    __tablename__ = "cuota_equipo"
    __table_args__ = (
        ForeignKeyConstraint(
            ["ciclo_id"],
            ["ciclo.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_ciclo",
        ),
        ForeignKeyConstraint(
            ["cobranza_id"],
            ["cobranza.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_cobranza",
        ),
        ForeignKeyConstraint(
            ["equipo_id"],
            ["equipo.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_equipo",
        ),
        PrimaryKeyConstraint(
            "equipo_id", "ciclo_id", "nro_cuota", name="uq_cuota_equipo"
        ),
        Index("idx_cuota_equipo_ciclo", "ciclo_id"),
    )

    ciclo_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    equipo_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cobranza_id: Mapped[int] = mapped_column(Integer, nullable=False)
    condicion: Mapped[CondicionEnum] = mapped_column(
        Enum(
            CondicionEnum,
            values_callable=lambda cls: [member.value for member in cls],
            name="enum_condiciones",
        ),
        nullable=False,
    )
    nro_cuota: Mapped[int] = mapped_column(Integer, primary_key=True)
    monto_cuota_neto: Mapped[decimal.Decimal] = mapped_column(
        Numeric(18, 2), nullable=False
    )
    monto_cuota_impuestos: Mapped[decimal.Decimal] = mapped_column(
        Numeric(18, 2), nullable=False
    )
    monto_cuota_bruto: Mapped[decimal.Decimal] = mapped_column(
        Numeric(18, 2), nullable=False
    )

    ciclo: Mapped[CicloOrm] = relationship("CicloOrm", back_populates="cuotas_equipo")
    cobranza: Mapped[CobranzaOrm] = relationship(
        "CobranzaOrm", back_populates="cuotas_equipo"
    )
    equipo: Mapped[EquipoOrm] = relationship(
        "EquipoOrm", back_populates="cuotas_equipo"
    )


class PlanillaOrm(Base):
    __tablename__ = "planilla"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="planilla_pkey"),
        UniqueConstraint("nombre", name="uq_nombre_planilla"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(25), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String)

    cierre_datasets: Mapped[list[DatasetOrm]] = relationship(
        "DatasetOrm", back_populates="planilla"
    )


class CierreOrm(Base):
    __tablename__ = "cierre"
    __table_args__ = (
        ForeignKeyConstraint(
            ["ciclo_id"],
            ["ciclo.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_ciclo",
        ),
        PrimaryKeyConstraint("id", name="cierre_pkey"),
        Index(
            "idx_un_solo_cierre_vigente",
            "ciclo_id",
            postgresql_where="(vigente = true)",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ciclo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    vigente: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    fecha_cierre: Mapped[datetime.datetime | None] = mapped_column(
        DateTime, server_default=text("now()")
    )

    ciclo: Mapped[CicloOrm] = relationship("CicloOrm", back_populates="cierres")
    cierre_datasets: Mapped[list[DatasetOrm]] = relationship(
        "DatasetOrm", back_populates="cierre"
    )
    documentos: Mapped[list[DocumentoOrm]] = relationship(
        "DocumentoOrm", back_populates="cierre"
    )


class DatasetOrm(Base):
    __tablename__ = "dataset"
    __table_args__ = (
        ForeignKeyConstraint(
            ["cierre_id"],
            ["cierre.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_cierre",
        ),
        ForeignKeyConstraint(
            ["planilla_id"],
            ["planilla.id"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_planilla",
        ),
        PrimaryKeyConstraint("cierre_id", "planilla_id", name="pk_cierre_dataset"),
    )

    cierre_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    planilla_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datos: Mapped[dict] = mapped_column(JSONB, nullable=False)

    cierre: Mapped[CierreOrm] = relationship(
        "CierreOrm", back_populates="cierre_datasets"
    )
    planilla: Mapped[PlanillaOrm] = relationship(
        "PlanillaOrm", back_populates="cierre_datasets"
    )


class UsuarioOrm(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, server_default="user")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    creado: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=text("now()"), nullable=False
    )
