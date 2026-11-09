from enum import Enum

from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.dto.create import FacturaCreate
from fact_claro_api.domain.dto.edit import FacturaEdit
from fact_claro_api.domain.entities import FacturaEntity
from fact_claro_api.domain.exceptions import FacturaNoEncontradaError
from fact_claro_api.infrastructure.adapters.modelos_orm import CicloOrm, FacturaOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import (
    to_factura_entity,
)


class SqlAlchemyFacturaRepository:
    """Adapter: implementa FacturaRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> FacturaEntity | None:
        stmt = select(FacturaOrm).where(FacturaOrm.id == id)
        factura = self.session.scalars(stmt).one_or_none()
        if factura is None:
            return None
        return to_factura_entity(factura)

    def get_x_ciclo(self, anio: int, mes: int) -> list[FacturaEntity]:
        stmt = (
            select(FacturaOrm)
            .options(selectinload(FacturaOrm.ciclo))
            .join(CicloOrm)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        )
        facturas = self.session.scalars(stmt).all()
        return [to_factura_entity(f) for f in facturas]

    def get_x_keys(self, nro_factura: str, ciclo_id: int) -> FacturaEntity | None:
        stmt = (
            select(FacturaOrm)
            .options(selectinload(FacturaOrm.ciclo))
            .where(
                FacturaOrm.nro_factura == nro_factura, FacturaOrm.ciclo_id == ciclo_id
            )
        )
        factura = self.session.scalars(stmt).one_or_none()
        if factura is None:
            return None
        return to_factura_entity(factura)

    def get_facturas(
        self,
        anio: int,
        mes: int,
        tipo_factura: list[TipoFacturaEnum] | None = None,
    ) -> list[FacturaEntity]:
        stmt = (
            select(FacturaOrm)
            .options(selectinload(FacturaOrm.ciclo))
            .join(CicloOrm)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        )
        if tipo_factura is not None:
            stmt = stmt.where(FacturaOrm.tipo_factura.in_(tipo_factura))
        facturas = self.session.scalars(stmt).all()
        return [to_factura_entity(f) for f in facturas]

    def exists(self, nro_factura: str) -> bool:
        stmt = select(exists().where(FacturaOrm.nro_factura == nro_factura))
        return self.session.scalar(stmt)

    def exists_x_ciclo(self, ciclo_id: int) -> bool:
        stmt = select(exists().where(FacturaOrm.ciclo_id == ciclo_id))
        return bool(self.session.scalar(stmt))

    # setters

    def add(self, model: FacturaCreate) -> FacturaEntity:

        factura = FacturaOrm(
            ciclo_id=model.ciclo_id,
            nro_factura=model.nro_factura,
            fecha_emision=model.fecha_emision,
            fecha_vencimiento=model.fecha_vencimiento,
            tipo_factura=model.tipo_factura,
        )
        self.session.add(factura)
        self.session.flush()
        self.session.refresh(factura)
        return to_factura_entity(factura)

    def delete_x_id(self, id: int) -> None:
        stmt = select(FacturaOrm).where(FacturaOrm.id == id)
        factura = self.session.scalars(stmt).one_or_none()
        if factura is not None:
            self.session.delete(factura)
            self.session.flush()

    def delete_many(
        self,
        anio: int,
        mes: int,
        nro_factura: str | None = None,
        tipo_factura: TipoFacturaEnum | None = None,
    ) -> None:
        stmt = (
            select(FacturaOrm)
            .join(CicloOrm)
            .where(
                CicloOrm.anio == anio,
                CicloOrm.mes == mes,
            )
        )
        if nro_factura is not None:
            stmt = stmt.where(FacturaOrm.nro_factura == nro_factura)
        if tipo_factura is not None:
            stmt = stmt.where(FacturaOrm.tipo_factura == tipo_factura)
        factura = self.session.scalars(stmt).one_or_none()
        if factura is not None:
            self.session.delete(factura)
            self.session.flush()

    def delete_many_by_ciclo(self, ciclo_id: int) -> None:
        stmt = select(FacturaOrm.id).where(FacturaOrm.ciclo_id == ciclo_id)
        ids = [row[0] for row in self.session.execute(stmt).all()]
        if ids:
            self.session.execute(
                FacturaOrm.__table__.delete().where(FacturaOrm.id.in_(ids))
            )
            self.session.flush()

    def update(self, model: FacturaEdit) -> FacturaEntity:
        stmt = select(FacturaOrm).where(FacturaOrm.id == model.id)
        factura = self.session.scalars(stmt).one_or_none()
        if factura is None:
            raise FacturaNoEncontradaError(str(model.id))

        for campo in model.model_fields_set:
            if campo == "id":
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(factura, campo, valor)

        self.session.flush()
        self.session.refresh(factura)
        return to_factura_entity(factura)
