from enum import Enum

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from fact_claro_api.domain.dto.create import PlanCreate
from fact_claro_api.domain.dto.edit import PlanEdit
from fact_claro_api.domain.entities import PlanEntity
from fact_claro_api.infrastructure.adapters.modelos_orm import PlanOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import to_plan_entity


class SqlAlchemyPlanRepository:
    """Adapter: implementa PlanRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> PlanEntity | None:
        plan = self.session.get(PlanOrm, id)
        return to_plan_entity(plan) if plan else None

    def get_x_keys(self, id_plan: str) -> PlanEntity | None:
        plan = self.session.execute(
            select(PlanOrm).where(PlanOrm.id_plan == id_plan)
        ).scalar_one_or_none()
        return to_plan_entity(plan) if plan else None

    def get_all(self) -> list[PlanEntity]:
        plans = self.session.execute(select(PlanOrm)).scalars().all()
        return [to_plan_entity(plan) for plan in plans]

    def _sin_descripcion(self):
        """Filtro de descripción ausente: NULL o vacío (solo espacios)."""
        return or_(
            PlanOrm.descripcion.is_(None),
            func.trim(PlanOrm.descripcion) == "",
        )

    def contar_sin_descripcion(self) -> int:
        stmt = select(func.count()).where(self._sin_descripcion())
        return self.session.execute(stmt).scalar_one()

    def listar_sin_descripcion(self) -> list[str]:
        stmt = (
            select(PlanOrm.id_plan)
            .where(self._sin_descripcion())
            .order_by(PlanOrm.id_plan)
        )
        return list(self.session.execute(stmt).scalars().all())

    def exists(self, id_plan: str) -> bool:
        return self.session.execute(
            select(exists().where(PlanOrm.id_plan == id_plan))
        ).scalar()

    # setters
    def add(self, model: PlanCreate) -> PlanEntity:
        plan = PlanOrm(
            id_plan=model.id_plan,
            descripcion=model.descripcion,
            tipo_plan=model.tipo_plan,
            active=True,
        )
        self.session.add(plan)
        self.session.flush()
        return to_plan_entity(plan)

    def delete_x_id(self, id: int) -> None:
        plan = self.session.get(PlanOrm, id)
        if plan:
            self.session.delete(plan)

    def delete_x_keys(self, id_plan: str) -> None:
        plan = self.session.execute(
            select(PlanOrm).where(PlanOrm.id_plan == id_plan)
        ).scalar_one_or_none()
        if plan:
            self.session.delete(plan)

    def update(self, model: PlanEdit) -> PlanEntity | None:
        plan = self.session.execute(
            select(PlanOrm).where(PlanOrm.id == model.id)
        ).scalar_one_or_none()
        if plan is None:
            return None

        for campo in model.model_fields_set:
            if campo in ("id",):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(plan, campo, valor)

        self.session.flush()
        return to_plan_entity(plan)
