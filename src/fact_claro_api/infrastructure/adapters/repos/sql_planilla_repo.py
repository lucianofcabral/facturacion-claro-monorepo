from sqlalchemy import select
from sqlalchemy.orm import Session

from fact_claro_api.domain.dto.create import PlanillaCreate
from fact_claro_api.domain.dto.edit import PlanillaEdit
from fact_claro_api.domain.entities import PlanillaEntity
from fact_claro_api.domain.exceptions import PlanillaNoEncontradaError
from fact_claro_api.infrastructure.adapters.modelos_orm import PlanillaOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import to_planilla_entity


class SqlAlchemyPlanillaRepository:
    """Adapter: implementa PlanillaRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    def get_plantilla_x_id(self, plantilla_id: int) -> PlanillaEntity | None:
        stmt = select(PlanillaOrm).where(PlanillaOrm.id == plantilla_id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_planilla_entity(result)

    def get_plantillas(
        self, nombre_like: str = "", descripcion_like: str = ""
    ) -> list[PlanillaEntity]:
        stmt = select(PlanillaOrm)
        if nombre_like:
            stmt = stmt.where(PlanillaOrm.nombre.ilike(f"%{nombre_like}%"))
        if descripcion_like:
            stmt = stmt.where(PlanillaOrm.descripcion.ilike(f"%{descripcion_like}%"))
        results = self.session.execute(stmt).scalars().all()
        return [to_planilla_entity(planilla) for planilla in results]

    # setters

    def add(self, model: PlanillaCreate) -> PlanillaEntity:
        new_planilla = PlanillaOrm(nombre=model.nombre, descripcion=model.descripcion)
        self.session.add(new_planilla)
        self.session.flush()
        self.session.refresh(new_planilla)
        return to_planilla_entity(new_planilla)

    def update(self, model: PlanillaEdit) -> PlanillaEntity:
        stmt = select(PlanillaOrm).where(PlanillaOrm.id == model.id)
        planilla = self.session.execute(stmt).scalar_one_or_none()
        if planilla is None:
            raise PlanillaNoEncontradaError(model.id)

        for campo in model.model_fields_set:
            if campo in ("id",):
                continue
            valor = getattr(model, campo)
            setattr(planilla, campo, valor)

        self.session.add(planilla)
        self.session.flush()
        self.session.refresh(planilla)
        return to_planilla_entity(planilla)
