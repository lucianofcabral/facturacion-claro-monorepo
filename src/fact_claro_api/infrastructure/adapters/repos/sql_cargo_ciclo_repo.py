from enum import Enum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fact_claro_api.domain.dto.consultas import ConsumoPorTipo
from fact_claro_api.domain.dto.create import CargoCicloCreate
from fact_claro_api.domain.dto.edit import CargoCicloEdit
from fact_claro_api.domain.entities import CargoCicloEntity
from fact_claro_api.domain.exceptions import CargoCicloNoEncontradoError
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CargoCicloOrm,
    CicloOrm,
    ConceptoOrm,
    FacturaOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import to_cargo_ciclo_entity


class SqlAlchemyCargoCicloRepository:
    """Adapter: implementa CargoCicloRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------
    def get_x_id(self, id: int) -> CargoCicloEntity | None:
        stmt = select(CargoCicloOrm).where(CargoCicloOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_cargo_ciclo_entity(result)

    def get_cargo_facturas(
        self,
        id_concepto: int | None = None,
        factura_id: int | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[CargoCicloEntity]:
        stmt = select(CargoCicloOrm).join(CicloOrm)
        if id_concepto is not None:
            stmt = stmt.where(CargoCicloOrm.id_concepto == id_concepto)
        if factura_id is not None:
            stmt = stmt.where(CargoCicloOrm.factura_id == factura_id)
        if anio is not None:
            stmt = stmt.where(CicloOrm.anio == anio)
        if mes is not None:
            stmt = stmt.where(CicloOrm.mes == mes)
        result = self.session.execute(stmt).scalars().all()
        return [to_cargo_ciclo_entity(cargo_ciclo) for cargo_ciclo in result]

    def get_cargos(self, id_concepto: str) -> list[CargoCicloEntity]:
        """Cargos de ciclo cuyo concepto se identifica por id_concepto."""
        stmt = (
            select(CargoCicloOrm)
            .join(ConceptoOrm)
            .where(ConceptoOrm.id_concepto == id_concepto)
        )
        result = self.session.execute(stmt).scalars().all()
        return [to_cargo_ciclo_entity(cargo_ciclo) for cargo_ciclo in result]

    def get_resumen_tipo_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]:
        """Suma neto/impuestos/bruto de los cargos de ciclo de un ciclo
        agrupados por tipo de concepto (todos los cargos, sin excepciones)."""
        stmt = (
            select(
                ConceptoOrm.tipo_concepto,
                func.coalesce(func.sum(CargoCicloOrm.monto_neto), 0),
                func.coalesce(func.sum(CargoCicloOrm.monto_impuestos), 0),
                func.coalesce(func.sum(CargoCicloOrm.monto_bruto), 0),
            )
            .join(FacturaOrm, FacturaOrm.id == CargoCicloOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(ConceptoOrm, ConceptoOrm.id == CargoCicloOrm.concepto_id)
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

    def get_resumen_por_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]:
        """Suma neto/impuestos/bruto de los cargos de ciclo de un ciclo
        agrupados por concepto (id_concepto)."""
        stmt = (
            select(
                ConceptoOrm.id_concepto,
                func.coalesce(func.sum(CargoCicloOrm.monto_neto), 0),
                func.coalesce(func.sum(CargoCicloOrm.monto_impuestos), 0),
                func.coalesce(func.sum(CargoCicloOrm.monto_bruto), 0),
            )
            .join(FacturaOrm, FacturaOrm.id == CargoCicloOrm.factura_id)
            .join(CicloOrm, CicloOrm.id == FacturaOrm.ciclo_id)
            .join(ConceptoOrm, ConceptoOrm.id == CargoCicloOrm.concepto_id)
            .where(CicloOrm.anio_mes == anio_mes)
            .group_by(ConceptoOrm.id_concepto)
        )
        result = self.session.execute(stmt).all()
        return [
            ConsumoPorTipo(
                tipo=row[0] if row[0] is not None else "Sin concepto",
                neto=row[1],
                impuestos=row[2],
                bruto=row[3],
            )
            for row in result
        ]

    # setters

    def add(self, model: CargoCicloCreate) -> CargoCicloEntity:
        cargo_ciclo = CargoCicloOrm(
            concepto_id=model.concepto_id,
            factura_id=model.factura_id,
            cantidad=model.cantidad,
            monto_neto=model.monto_neto,
            monto_impuestos=model.monto_impuestos,
            monto_bruto=model.monto_bruto,
        )
        self.session.add(cargo_ciclo)
        self.session.flush()
        self.session.refresh(cargo_ciclo)
        return to_cargo_ciclo_entity(cargo_ciclo)

    def delete_x_id(self, id: int) -> None:
        stmt = select(CargoCicloOrm).where(CargoCicloOrm.id == id)
        cargo_ciclo = self.session.execute(stmt).scalar_one_or_none()
        if cargo_ciclo is None:
            raise CargoCicloNoEncontradoError(id)
        self.session.delete(cargo_ciclo)
        self.session.flush()

    def delete_many(self, ciclo_id: int) -> None:
        stmt = (
            select(CargoCicloOrm.id)
            .join(FacturaOrm)
            .where(FacturaOrm.ciclo_id == ciclo_id)
        )
        ids = [row[0] for row in self.session.execute(stmt).all()]
        if ids:
            self.session.execute(
                CargoCicloOrm.__table__.delete().where(CargoCicloOrm.id.in_(ids))
            )
            self.session.flush()

    def update(self, model: CargoCicloEdit) -> CargoCicloEdit:
        stmt = select(CargoCicloEdit).where(CargoCicloEdit.id == model.id)
        cargo = self.session.execute(stmt).scalar_one_or_none()
        if cargo is None:
            raise CargoCicloNoEncontradoError(model.id)

        for campo in model.model_fields_set:
            if campo in ("id", "cocepto_id", "factura_id"):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(cargo, campo, valor)

        self.session.flush()
        self.session.refresh(cargo)
        return to_cargo_ciclo_entity(cargo)
