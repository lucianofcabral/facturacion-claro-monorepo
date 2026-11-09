from enum import Enum

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from fact_claro_api.domain.dto.create import ConceptoCreate
from fact_claro_api.domain.dto.edit import ConceptoEdit
from fact_claro_api.domain.entities import ConceptoEntity
from fact_claro_api.infrastructure.adapters.modelos_orm import ConceptoOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import to_concepto_entity


class SqlAlchemyConceptoRepository:
    """Adapter: implementa ConceptoRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> ConceptoEntity | None:
        stmt = select(ConceptoOrm).where(ConceptoOrm.id == id)
        concepto = self.session.execute(stmt).scalar_one_or_none()
        return to_concepto_entity(concepto) if concepto else None

    def get_x_keys(self, id_concepto: str) -> ConceptoEntity | None:
        stmt = select(ConceptoOrm).where(ConceptoOrm.id_concepto == id_concepto)
        concepto = self.session.execute(stmt).scalar_one_or_none()
        return to_concepto_entity(concepto) if concepto else None

    def get_all(self) -> list[ConceptoEntity]:
        stmt = select(ConceptoOrm).order_by(ConceptoOrm.id)
        conceptos = self.session.execute(stmt).scalars().all()
        return [to_concepto_entity(concepto) for concepto in conceptos]

    def _sin_descripcion(self):
        """Filtro de descripción ausente: NULL o vacío (solo espacios)."""
        return or_(
            ConceptoOrm.descripcion.is_(None),
            func.trim(ConceptoOrm.descripcion) == "",
        )

    def contar_sin_descripcion(self) -> int:
        stmt = select(func.count()).where(self._sin_descripcion())
        return self.session.execute(stmt).scalar_one()

    def listar_sin_descripcion(self) -> list[str]:
        stmt = (
            select(ConceptoOrm.id_concepto)
            .where(self._sin_descripcion())
            .order_by(ConceptoOrm.id_concepto)
        )
        return list(self.session.execute(stmt).scalars().all())

    def contar_sin_tipo(self) -> int:
        stmt = select(func.count()).where(ConceptoOrm.tipo_concepto.is_(None))
        return self.session.execute(stmt).scalar_one()

    def listar_sin_tipo(self) -> list[str]:
        stmt = (
            select(ConceptoOrm.id_concepto)
            .where(ConceptoOrm.tipo_concepto.is_(None))
            .order_by(ConceptoOrm.id_concepto)
        )
        return list(self.session.execute(stmt).scalars().all())

    def exists(self, id_concepto: str) -> bool:
        stmt = select(exists().where(ConceptoOrm.id_concepto == id_concepto))
        return self.session.execute(stmt).scalar()

    def delete_x_id(self, id: int) -> None:
        stmt = select(ConceptoOrm).where(ConceptoOrm.id == id)
        concepto = self.session.execute(stmt).scalar_one_or_none()
        if concepto:
            self.session.delete(concepto)

    def delete_x_keys(self, id_concepto: str) -> None:
        stmt = select(ConceptoOrm).where(ConceptoOrm.id_concepto == id_concepto)
        concepto = self.session.execute(stmt).scalar_one_or_none()
        if concepto:
            self.session.delete(concepto)

    def add(self, model: ConceptoCreate) -> ConceptoEntity | None:
        if self.exists(model.id_concepto):
            return None
        concepto = ConceptoOrm(
            id_concepto=model.id_concepto,
            descripcion=model.descripcion,
            tipo_concepto=model.tipo_concepto,
            extra_factura=model.extra_factura,
        )
        self.session.add(concepto)
        self.session.flush()
        return to_concepto_entity(concepto)

    def update(self, model: ConceptoEdit) -> ConceptoEntity | None:
        stmt = select(ConceptoOrm).where(ConceptoOrm.id == model.id)
        concepto = self.session.execute(stmt).scalar_one_or_none()
        if concepto is None:
            return None
        for campo in model.model_fields_set:
            if campo in ("id",):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(concepto, campo, valor)
        self.session.flush()
        return to_concepto_entity(concepto)
