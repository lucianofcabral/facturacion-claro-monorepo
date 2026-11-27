from enum import Enum

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.consultas import ConsumoPorTipo
from fact_claro_api.domain.dto.create import ConsumoLineaCreate
from fact_claro_api.domain.dto.edit import ConsumoLineaEdit
from fact_claro_api.domain.entities import ConsumoLineaEntity
from fact_claro_api.domain.exceptions import ConsumoLineaNoEncontradoError
from fact_claro_api.domain.ports.repositories import (
    ConsumoAgrupadoPorCicloPlan,
    ConsumoAgrupadoPorCicloPlanConcepto,
    ConsumoAgrupadoPorLinea,
    ConsumoAgrupadoPorLineaPlanConcepto,
)
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CicloOrm,
    CobranzaOrm,
    ConceptoOrm,
    ConsumoLineaOrm,
    FacturaOrm,
    LineaOrm,
    PlanOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import to_consumo_linea_entity


class SqlAlchemyConsumoLineaRepository:
    """Adapter: implementa ConsumoRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------
    def get_x_id(self, id: int) -> ConsumoLineaEntity | None:
        stmt = (
            select(ConsumoLineaOrm)
            .options(
                selectinload(ConsumoLineaOrm.factura).selectinload(FacturaOrm.ciclo),
                selectinload(ConsumoLineaOrm.linea).selectinload(LineaOrm.cobranza),
                selectinload(ConsumoLineaOrm.concepto),
                selectinload(ConsumoLineaOrm.plan),
            )
            .where(ConsumoLineaOrm.id == id)
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_consumo_linea_entity(result)

    def _base_consumos_stmt(
        self,
        anio: int | None = None,
        mes: int | None = None,
        id_concepto: str | None = None,
        id_plan: str | None = None,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        condicion: CondicionEnum | None = None,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        sin_equipo: bool = False,
        solo_equipo: bool = False,
    ):
        """SELECT base de consumos con joins y filtros (sin options/order/limit)."""
        stmt = select(ConsumoLineaOrm).join(FacturaOrm).join(CicloOrm)
        if anio is not None:
            stmt = stmt.where(CicloOrm.anio == anio)
        if mes is not None:
            stmt = stmt.where(CicloOrm.mes == mes)
        if id_concepto is not None or concepto_like is not None:
            stmt = stmt.join(ConceptoOrm)
        if id_concepto is not None:
            stmt = stmt.where(ConceptoOrm.id_concepto == id_concepto)
        if concepto_like is not None:
            patron = f"%{concepto_like}%"
            stmt = stmt.where(
                or_(
                    ConceptoOrm.descripcion.ilike(patron),
                    ConceptoOrm.id_concepto.ilike(patron),
                )
            )
        if id_plan is not None:
            stmt = stmt.join(PlanOrm).where(PlanOrm.id_plan == id_plan)

        needs_linea_join = (
            nro_linea is not None
            or nro_linea_like is not None
            or cod_cobranza is not None
            or condicion is not None
        )
        if needs_linea_join:
            stmt = stmt.join(LineaOrm)
        if nro_linea is not None:
            stmt = stmt.where(LineaOrm.nro_linea == nro_linea)
        if nro_linea_like is not None:
            stmt = stmt.where(LineaOrm.nro_linea.ilike(f"%{nro_linea_like}%"))
        if cod_cobranza is not None:
            stmt = stmt.join(CobranzaOrm).where(
                CobranzaOrm.cod_cobranza == cod_cobranza
            )
        if condicion is not None:
            stmt = stmt.where(LineaOrm.condicion == condicion.value)
        if sin_equipo:
            stmt = stmt.where(ConsumoLineaOrm.equipo_id.is_(None))
        elif solo_equipo:
            stmt = stmt.where(ConsumoLineaOrm.equipo_id.is_not(None))
        return stmt

    def get_consumos(
        self,
        anio: int | None = None,
        mes: int | None = None,
        id_concepto: str | None = None,
        id_plan: str | None = None,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        condicion: CondicionEnum | None = None,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        sin_equipo: bool = False,
        solo_equipo: bool = False,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[ConsumoLineaEntity]:
        stmt = (
            self._base_consumos_stmt(
                anio=anio,
                mes=mes,
                id_concepto=id_concepto,
                id_plan=id_plan,
                nro_linea=nro_linea,
                cod_cobranza=cod_cobranza,
                condicion=condicion,
                nro_linea_like=nro_linea_like,
                concepto_like=concepto_like,
                sin_equipo=sin_equipo,
                solo_equipo=solo_equipo,
            )
            .options(
                selectinload(ConsumoLineaOrm.factura).selectinload(FacturaOrm.ciclo),
                selectinload(ConsumoLineaOrm.linea).selectinload(LineaOrm.cobranza),
                selectinload(ConsumoLineaOrm.concepto),
                selectinload(ConsumoLineaOrm.plan),
                selectinload(ConsumoLineaOrm.equipo),
            )
            .order_by(ConsumoLineaOrm.id)
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        if offset is not None:
            stmt = stmt.offset(offset)
        result = self.session.execute(stmt).scalars().all()
        return [to_consumo_linea_entity(consumo) for consumo in result]

    def contar_consumos(
        self,
        anio: int | None = None,
        mes: int | None = None,
        id_concepto: str | None = None,
        id_plan: str | None = None,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        condicion: CondicionEnum | None = None,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        sin_equipo: bool = False,
        solo_equipo: bool = False,
    ) -> int:
        """Cantidad de consumos que matchean los filtros (sin limit/offset)."""
        stmt = self._base_consumos_stmt(
            anio=anio,
            mes=mes,
            id_concepto=id_concepto,
            id_plan=id_plan,
            nro_linea=nro_linea,
            cod_cobranza=cod_cobranza,
            condicion=condicion,
            nro_linea_like=nro_linea_like,
            concepto_like=concepto_like,
            sin_equipo=sin_equipo,
            solo_equipo=solo_equipo,
        )
        stmt = stmt.with_only_columns(func.count()).order_by(None)
        return self.session.execute(stmt).scalar_one()

    def get_resumen_tipo_plan(self, anio_mes: int) -> list[ConsumoPorTipo]:
        """Suma neto/impuestos/bruto de los consumos de un ciclo agrupadxs por
        tipo de plan (Solo los consumos directos: sin equipo asociado y sin
        concepto `extra_factura`)."""
        stmt = (
            select(
                PlanOrm.tipo_plan,
                func.coalesce(func.sum(ConsumoLineaOrm.monto_neto), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_impuestos), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_bruto), 0),
            )
            .join(FacturaOrm, FacturaOrm.id == ConsumoLineaOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(PlanOrm, PlanOrm.id == ConsumoLineaOrm.plan_id)
            .join(ConceptoOrm, ConceptoOrm.id == ConsumoLineaOrm.concepto_id)
            .join(LineaOrm, LineaOrm.id == ConsumoLineaOrm.linea_id)
            .where(ConsumoLineaOrm.equipo_id.is_(None))
            .where(ConceptoOrm.extra_factura.is_(None))
            .where(CicloOrm.anio_mes == anio_mes)
            .group_by(PlanOrm.tipo_plan)
        )
        result = self.session.execute(stmt).all()
        return [
            ConsumoPorTipo(
                tipo=tipo.value if (tipo := row[0]) is not None else "Sin tipo",
                neto=row[1],
                impuestos=row[2],
                bruto=row[3],
            )
            for row in result
        ]

    def get_resumen_tipo_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]:
        """Suma neto/impuestos/bruto de los consumos de un ciclo agrupados por
        tipo de concepto (mismo filtro que get_resumen_tipo_plan)."""
        stmt = (
            select(
                ConceptoOrm.tipo_concepto,
                func.coalesce(func.sum(ConsumoLineaOrm.monto_neto), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_impuestos), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_bruto), 0),
            )
            .join(FacturaOrm, FacturaOrm.id == ConsumoLineaOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(PlanOrm, PlanOrm.id == ConsumoLineaOrm.plan_id)
            .join(ConceptoOrm, ConceptoOrm.id == ConsumoLineaOrm.concepto_id)
            .join(LineaOrm, LineaOrm.id == ConsumoLineaOrm.linea_id)
            .where(ConsumoLineaOrm.equipo_id.is_(None))
            .where(ConceptoOrm.extra_factura.is_(None))
            .where(CicloOrm.anio_mes == anio_mes)
            .group_by(ConceptoOrm.tipo_concepto)
        )
        result = self.session.execute(stmt).all()
        return [
            ConsumoPorTipo(
                tipo=tipo.value if (tipo := row[0]) is not None else "Sin tipo",
                neto=row[1],
                impuestos=row[2],
                bruto=row[3],
            )
            for row in result
        ]

    def get_consumos_agrupados_por_ciclo_plan(
        self, nro_linea: str
    ) -> list[ConsumoAgrupadoPorCicloPlan]:
        """Consumos de una línea agrupados por (ciclo, plan) con sumas en SQL."""
        stmt = (
            select(
                CicloOrm.anio_mes,
                PlanOrm.id_plan,
                PlanOrm.descripcion,
                func.coalesce(func.sum(ConsumoLineaOrm.monto_neto), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_impuestos), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_bruto), 0),
            )
            .select_from(ConsumoLineaOrm)
            .join(FacturaOrm, FacturaOrm.id == ConsumoLineaOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(LineaOrm, LineaOrm.id == ConsumoLineaOrm.linea_id)
            .outerjoin(PlanOrm, PlanOrm.id == ConsumoLineaOrm.plan_id)
            .where(LineaOrm.nro_linea == nro_linea)
            .group_by(CicloOrm.anio_mes, PlanOrm.id_plan, PlanOrm.descripcion)
        )
        return [
            ConsumoAgrupadoPorCicloPlan(
                ciclo=ciclo,
                id_plan=id_plan,
                plan=plan,
                neto=float(neto),
                impuestos=float(impuestos),
                bruto=float(bruto),
            )
            for ciclo, id_plan, plan, neto, impuestos, bruto in self.session.execute(
                stmt
            ).all()
        ]

    def get_consumos_agrupados_por_ciclo_plan_concepto(
        self, nro_linea: str, ciclo_id: int | None = None
    ) -> list[ConsumoAgrupadoPorCicloPlanConcepto]:
        """Consumos de una línea agrupados por (ciclo, plan, concepto)."""
        stmt = (
            select(
                CicloOrm.anio_mes,
                PlanOrm.id_plan,
                PlanOrm.descripcion,
                ConceptoOrm.id_concepto,
                ConceptoOrm.descripcion,
                func.coalesce(func.sum(ConsumoLineaOrm.monto_neto), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_impuestos), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_bruto), 0),
            )
            .select_from(ConsumoLineaOrm)
            .join(FacturaOrm, FacturaOrm.id == ConsumoLineaOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(LineaOrm, LineaOrm.id == ConsumoLineaOrm.linea_id)
            .outerjoin(PlanOrm, PlanOrm.id == ConsumoLineaOrm.plan_id)
            .join(ConceptoOrm, ConceptoOrm.id == ConsumoLineaOrm.concepto_id)
            .where(LineaOrm.nro_linea == nro_linea)
        )
        if ciclo_id is not None:
            stmt = stmt.where(CicloOrm.id == ciclo_id)
        stmt = stmt.group_by(
            CicloOrm.anio_mes,
            PlanOrm.id_plan,
            PlanOrm.descripcion,
            ConceptoOrm.id_concepto,
            ConceptoOrm.descripcion,
        )
        return [
            ConsumoAgrupadoPorCicloPlanConcepto(
                ciclo=ciclo,
                id_plan=id_plan,
                plan=plan,
                id_concepto=id_concepto,
                concepto=concepto,
                neto=float(neto),
                impuestos=float(impuestos),
                bruto=float(bruto),
            )
            for ciclo, id_plan, plan, id_concepto, concepto, neto, impuestos, bruto in (
                self.session.execute(stmt).all()
            )
        ]

    def get_consumos_agrupados_por_linea(
        self, anio: int, mes: int
    ) -> list[ConsumoAgrupadoPorLinea]:
        """Consumos de un ciclo agrupados por línea, con sumas en SQL."""
        stmt = (
            select(
                LineaOrm.nro_linea,
                CobranzaOrm.cod_cobranza,
                CobranzaOrm.descripcion,
                LineaOrm.condicion,
                LineaOrm.propietario,
                LineaOrm.usuario,
                func.coalesce(func.sum(ConsumoLineaOrm.monto_neto), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_impuestos), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_bruto), 0),
            )
            .select_from(ConsumoLineaOrm)
            .join(FacturaOrm, FacturaOrm.id == ConsumoLineaOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(LineaOrm, LineaOrm.id == ConsumoLineaOrm.linea_id)
            .outerjoin(CobranzaOrm, CobranzaOrm.id == LineaOrm.cobranza_id)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
            .group_by(
                LineaOrm.nro_linea,
                CobranzaOrm.cod_cobranza,
                CobranzaOrm.descripcion,
                LineaOrm.condicion,
                LineaOrm.propietario,
                LineaOrm.usuario,
            )
        )
        return [
            ConsumoAgrupadoPorLinea(
                nro_linea=nro_linea,
                cod_cobranza=cod_cobranza,
                cobranza=cobranza,
                condicion=(
                    condicion.value if isinstance(condicion, Enum) else condicion
                ),
                propietario=propietario,
                usuario=usuario,
                neto=float(neto),
                impuestos=float(impuestos),
                bruto=float(bruto),
            )
            for (
                nro_linea,
                cod_cobranza,
                cobranza,
                condicion,
                propietario,
                usuario,
                neto,
                impuestos,
                bruto,
            ) in self.session.execute(stmt).all()
        ]

    def get_consumos_agrupados_por_linea_plan_concepto(
        self, anio: int, mes: int
    ) -> list[ConsumoAgrupadoPorLineaPlanConcepto]:
        """Consumos de un ciclo agrupados por (línea, plan, concepto)."""
        stmt = (
            select(
                LineaOrm.nro_linea,
                PlanOrm.id_plan,
                PlanOrm.descripcion,
                ConceptoOrm.id_concepto,
                ConceptoOrm.descripcion,
                func.coalesce(func.sum(ConsumoLineaOrm.monto_neto), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_impuestos), 0),
                func.coalesce(func.sum(ConsumoLineaOrm.monto_bruto), 0),
            )
            .select_from(ConsumoLineaOrm)
            .join(FacturaOrm, FacturaOrm.id == ConsumoLineaOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(LineaOrm, LineaOrm.id == ConsumoLineaOrm.linea_id)
            .outerjoin(PlanOrm, PlanOrm.id == ConsumoLineaOrm.plan_id)
            .join(ConceptoOrm, ConceptoOrm.id == ConsumoLineaOrm.concepto_id)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
            .group_by(
                LineaOrm.nro_linea,
                PlanOrm.id_plan,
                PlanOrm.descripcion,
                ConceptoOrm.id_concepto,
                ConceptoOrm.descripcion,
            )
        )
        return [
            ConsumoAgrupadoPorLineaPlanConcepto(
                nro_linea=nro_linea,
                id_plan=id_plan,
                plan=plan,
                id_concepto=id_concepto,
                concepto=concepto,
                neto=float(neto),
                impuestos=float(impuestos),
                bruto=float(bruto),
            )
            for (
                nro_linea,
                id_plan,
                plan,
                id_concepto,
                concepto,
                neto,
                impuestos,
                bruto,
            ) in self.session.execute(stmt).all()
        ]

    # setters

    def add(self, model: ConsumoLineaCreate) -> ConsumoLineaEntity:
        consumo = ConsumoLineaOrm(
            factura_id=model.factura_id,
            linea_id=model.linea_id,
            plan_id=model.plan_id,
            concepto_id=model.concepto_id,
            equipo_id=model.equipo_id,
            cantidad=model.cantidad,
            monto_neto=model.monto_neto,
            monto_impuestos=model.monto_impuestos,
            monto_bruto=model.monto_bruto,
        )
        self.session.add(consumo)
        self.session.flush()
        return to_consumo_linea_entity(consumo)

    def delete_x_id(self, id: int) -> None:
        stmt = select(ConsumoLineaOrm).where(ConsumoLineaOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is not None:
            self.session.delete(result)
            self.session.flush()

    def delete_many(self, ciclo_id: int) -> None:
        stmt = (
            select(ConsumoLineaOrm.id)
            .join(FacturaOrm)
            .where(FacturaOrm.ciclo_id == ciclo_id)
        )
        ids = [row[0] for row in self.session.execute(stmt).all()]
        if ids:
            self.session.execute(
                ConsumoLineaOrm.__table__.delete().where(ConsumoLineaOrm.id.in_(ids))
            )
            self.session.flush()

    def update(self, model: ConsumoLineaEdit) -> ConsumoLineaEntity:

        stmt = select(ConsumoLineaOrm).where(ConsumoLineaOrm.id == model.id)
        consumo = self.session.execute(stmt).scalar_one_or_none()
        if consumo is None:
            raise ConsumoLineaNoEncontradoError(model.id)

        for campo in model.model_fields_set:
            if campo in ("id", "concepto_id", "factura_id", "linea_id", "plan_id"):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(consumo, campo, valor)

        self.session.flush()
        self.session.refresh(consumo)
        return to_consumo_linea_entity(consumo)
