from enum import Enum

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import LineaCreate
from fact_claro_api.domain.dto.edit import LineaEdit
from fact_claro_api.domain.entities import LineaEntity
from fact_claro_api.infrastructure.adapters.modelos_orm import CobranzaOrm, LineaOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import to_linea_entity


class SqlAlchemyLineaRepository:
    """Adapter: implementa LineaRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> LineaEntity | None:
        stmt = (
            select(LineaOrm)
            .options(selectinload(LineaOrm.cobranza))
            .where(LineaOrm.id == id)
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        return to_linea_entity(result) if result else None

    def get_x_keys(self, nro_linea: str) -> LineaEntity | None:
        stmt = (
            select(LineaOrm)
            .options(selectinload(LineaOrm.cobranza))
            .where(LineaOrm.nro_linea == nro_linea)
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        return to_linea_entity(result) if result else None

    def get_all(self) -> list[LineaEntity]:
        stmt = (
            select(LineaOrm)
            .options(selectinload(LineaOrm.cobranza))
            .order_by(LineaOrm.id)
        )
        result = self.session.execute(stmt).scalars().all()
        return [to_linea_entity(linea) for linea in result]

    def get_lineas(
        self,
        cod_cobranza: str | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[LineaEntity]:
        stmt = select(LineaOrm).options(selectinload(LineaOrm.cobranza))
        if cod_cobranza:
            stmt = stmt.join(CobranzaOrm).where(
                CobranzaOrm.cod_cobranza == cod_cobranza
            )
        if condicion:
            stmt = stmt.where(LineaOrm.condicion == condicion.value)
        result = self.session.execute(stmt).scalars().all()
        return [to_linea_entity(linea) for linea in result]

    def exists(self, nro_linea: str) -> bool:
        stmt = select(exists().where(LineaOrm.nro_linea == nro_linea))
        result = self.session.execute(stmt).scalar()
        return bool(result)

    def contar_sin_cobranza(self) -> int:
        stmt = select(func.count()).where(LineaOrm.cobranza_id.is_(None))
        return self.session.execute(stmt).scalar_one()

    def contar_sin_condicion(self) -> int:
        stmt = select(func.count()).where(LineaOrm.condicion.is_(None))
        return self.session.execute(stmt).scalar_one()

    def listar_sin_cobranza(self) -> list[str]:
        stmt = (
            select(LineaOrm.nro_linea)
            .where(LineaOrm.cobranza_id.is_(None))
            .order_by(LineaOrm.nro_linea)
        )
        return list(self.session.execute(stmt).scalars().all())

    def listar_sin_condicion(self) -> list[str]:
        stmt = (
            select(LineaOrm.nro_linea)
            .where(LineaOrm.condicion.is_(None))
            .order_by(LineaOrm.nro_linea)
        )
        return list(self.session.execute(stmt).scalars().all())

    def is_active(self, nro_linea: str) -> bool:
        stmt = select(exists()).where(LineaOrm.nro_linea == nro_linea, LineaOrm.active)
        result = self.session.execute(stmt).scalar_one_or_none()
        return bool(result)

    # setters

    def add(self, model: LineaCreate) -> LineaEntity:
        new_linea = LineaOrm(
            nro_linea=model.nro_linea,
            cobranza_id=model.cobranza_id,
            condicion=model.condicion,
            propietario=model.propietario,
            usuario=model.usuario,
            obs=model.obs,
            suspendida=model.suspendida,
            active=model.active,
        )
        self.session.add(new_linea)
        self.session.flush()
        return to_linea_entity(new_linea)

    def delete_x_id(self, id: int) -> None:
        stmt = select(LineaOrm).where(LineaOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result:
            self.session.delete(result)
            self.session.flush()

    def delete_x_keys(self, nro_linea: str) -> None:
        stmt = select(LineaOrm).where(LineaOrm.nro_linea == nro_linea)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result:
            self.session.delete(result)
            self.session.flush()

    def update(self, model: LineaEdit) -> LineaEntity | None:
        stmt = select(LineaOrm).where(LineaOrm.id == model.id)
        linea = self.session.execute(stmt).scalar_one_or_none()
        if linea is None:
            return None

        for campo in model.model_fields_set:
            if campo == "id":
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(linea, campo, valor)

        self.session.flush()
        self.session.refresh(linea)
        return to_linea_entity(linea)

    def suspencion(self, nro_linea: str, suspendida: bool) -> LineaEntity | None:
        stmt = select(LineaOrm).where(LineaOrm.nro_linea == nro_linea)
        linea = self.session.execute(stmt).scalar_one_or_none()
        if linea is None:
            return None

        linea.suspendida = suspendida
        self.session.flush()
        self.session.refresh(linea)
        return to_linea_entity(linea)

    def deactivate(self, nro_linea: str) -> None:
        stmt = select(LineaOrm).where(LineaOrm.nro_linea == nro_linea)
        linea = self.session.execute(stmt).scalar_one_or_none()
        if linea is not None:
            linea.active = False
            self.session.flush()

    def activate(self, nro_linea: str) -> None:
        stmt = select(LineaOrm).where(LineaOrm.nro_linea == nro_linea)
        linea = self.session.execute(stmt).scalar_one_or_none()
        if linea is not None:
            linea.active = True
            self.session.flush()
