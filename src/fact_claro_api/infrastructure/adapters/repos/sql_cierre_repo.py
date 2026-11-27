from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.dto.create import CierreCreate
from fact_claro_api.domain.dto.edit import CierreEdit
from fact_claro_api.domain.entities import CierreEntity
from fact_claro_api.domain.exceptions import CierreNoEncontradoError
from fact_claro_api.infrastructure.adapters.modelos_orm import CicloOrm, CierreOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import to_cierre_entity


class SqlAlchemyCierreRepository:
    """Adapter: implementa ConsumoRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    def get_cierre_x_id(self, id: int) -> CierreEntity | None:
        stmt = (
            select(CierreOrm)
            .options(selectinload(CierreOrm.ciclo))
            .where(CierreOrm.id == id)
        )
        cierre = self.session.execute(stmt).scalar_one_or_none()
        if cierre is None:
            return None
        return to_cierre_entity(cierre)

    def get_cierre_vigente(self, ciclo_id: int) -> CierreEntity | None:
        stmt = (
            select(CierreOrm)
            .options(selectinload(CierreOrm.ciclo))
            .where(CierreOrm.ciclo_id == ciclo_id, CierreOrm.vigente)
        )
        cierre = self.session.execute(stmt).scalar_one_or_none()
        if cierre is None:
            return None
        return to_cierre_entity(cierre)

    def get_cierres(
        self,
        anio: int | None = None,
        mes: int | None = None,
        vigente: bool | None = None,
    ) -> list[CierreEntity]:
        stmt = select(CierreOrm).options(selectinload(CierreOrm.ciclo))
        if (anio is not None) or (mes is not None):
            stmt = stmt.join(CicloOrm)
            if anio is not None:
                stmt = stmt.where(CicloOrm.anio == anio)
            if mes is not None:
                stmt = stmt.where(CicloOrm.mes == mes)
        if vigente is not None:
            stmt = stmt.where(CierreOrm.vigente == vigente)
        cierres = self.session.execute(stmt).scalars().all()
        return [to_cierre_entity(cierre) for cierre in cierres]

    def get_cierres_vigentes(
        self,
        ciclo_ids: list[int],
    ) -> dict[int, CierreEntity]:
        """Cierre vigente de cada ciclo de `ciclo_ids`, en una sola consulta.

        Los ciclos sin cierre vigente se omiten (no levantan): el use case
        resuelve el caso con `.get(ciclo_id)`.
        """
        if not ciclo_ids:
            return {}
        stmt = (
            select(CierreOrm)
            .options(selectinload(CierreOrm.ciclo))
            .where(
                CierreOrm.ciclo_id.in_(sorted(set(ciclo_ids))),
                CierreOrm.vigente,
            )
        )
        cierres = self.session.execute(stmt).scalars().all()
        return {cierre.ciclo_id: to_cierre_entity(cierre) for cierre in cierres}

    def get_cierres_x_ciclo(self, ciclo_id: int) -> list[CierreEntity]:
        """Historial de cierres de un ciclo (del más reciente al más viejo)."""
        stmt = (
            select(CierreOrm)
            .options(selectinload(CierreOrm.ciclo))
            .where(CierreOrm.ciclo_id == ciclo_id)
            .order_by(CierreOrm.id.desc())
        )
        cierres = self.session.execute(stmt).scalars().all()
        return [to_cierre_entity(cierre) for cierre in cierres]

    # setters
    def delete_x_id(self, id: int) -> None:
        cierre = self.get_cierre_x_id(id)
        if cierre is None:
            raise CierreNoEncontradoError(id)
        self.session.delete(self.session.get(CierreOrm, id))
        self.session.flush()

    def add(self, model: CierreCreate) -> CierreEntity:
        cierre = CierreOrm(
            ciclo_id=model.ciclo_id,
            fecha_cierre=model.fecha_cierre,
            vigente=model.vigente,
        )
        self.session.add(cierre)
        self.session.flush()
        return to_cierre_entity(cierre)

    def update(self, model: CierreEdit) -> CierreEntity | None:
        stmt = (
            select(CierreOrm)
            .options(selectinload(CierreOrm.ciclo))
            .where(CierreOrm.id == model.id)
        )
        cierre = self.session.execute(stmt).scalar_one_or_none()
        if cierre is None:
            return None

        for campo in model.model_fields_set:
            if campo == "id":
                continue
            setattr(cierre, campo, getattr(model, campo))

        self.session.add(cierre)
        self.session.flush()
        self.session.refresh(cierre)
        return to_cierre_entity(cierre)
