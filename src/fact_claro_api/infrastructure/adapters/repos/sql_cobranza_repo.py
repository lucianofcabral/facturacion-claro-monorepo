from enum import Enum

from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.dto.create import CobranzaCreate
from fact_claro_api.domain.dto.edit import CobranzaEdit
from fact_claro_api.domain.entities import (
    CobranzaEntity,
    CuotaEquipoEntity,
    EquipoEntity,
    LineaEntity,
)
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CobranzaOrm,
    CuotaEquipoOrm,
    EquipoOrm,
    LineaOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import (
    to_cobranza_entity,
    to_cuota_equipo_entity,
    to_equipo_entity,
    to_linea_entity,
)


class SqlAlchemyCobranzaRepository:
    """Adapter: implementa CobranzaRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> CobranzaEntity | None:
        stmt = select(CobranzaOrm).where(CobranzaOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        return to_cobranza_entity(result) if result else None

    def get_x_keys(self, cod_cobranza: str) -> CobranzaEntity | None:
        stmt = select(CobranzaOrm).where(CobranzaOrm.cod_cobranza == cod_cobranza)
        result = self.session.execute(stmt).scalar_one_or_none()
        return to_cobranza_entity(result) if result else None

    def get_all(self) -> list[CobranzaEntity]:
        stmt = select(CobranzaOrm)
        results = self.session.execute(stmt).scalars().all()
        return [to_cobranza_entity(cobranza) for cobranza in results]

    def exists(self, cod_cobranza: str) -> bool:
        stmt = select(exists().where(CobranzaOrm.cod_cobranza == cod_cobranza))
        result = self.session.execute(stmt).scalar()
        return result

    def get_lineas(self, cod_cobranza: str) -> list[LineaEntity]:
        stmt = (
            select(LineaOrm)
            .options(selectinload(LineaOrm.cobranza))
            .join(CobranzaOrm)
            .where(CobranzaOrm.cod_cobranza == cod_cobranza)
        )
        result = self.session.execute(stmt).scalars().all()
        if result:
            return [to_linea_entity(linea) for linea in result]
        return []

    def get_equipos(self, cod_cobranza: str) -> list[EquipoEntity]:
        stmt = (
            select(EquipoOrm)
            .options(
                selectinload(EquipoOrm.linea).selectinload(LineaOrm.cobranza),
                selectinload(EquipoOrm.cobranza),
            )
            .join(CobranzaOrm)
            .where(CobranzaOrm.cod_cobranza == cod_cobranza)
        )
        result = self.session.execute(stmt).scalars().all()
        if result:
            return [to_equipo_entity(equipo) for equipo in result]
        return []

    def get_cuotas_equipos(self, cod_cobranza: str) -> list[CuotaEquipoEntity]:
        stmt = (
            select(CuotaEquipoOrm)
            .options(
                selectinload(CuotaEquipoOrm.ciclo),
                selectinload(CuotaEquipoOrm.equipo).options(
                    selectinload(EquipoOrm.linea).selectinload(LineaOrm.cobranza),
                    selectinload(EquipoOrm.cobranza),
                ),
            )
            .join(CobranzaOrm)
            .where(CobranzaOrm.cod_cobranza == cod_cobranza)
        )
        result = self.session.execute(stmt).scalars().all()
        if result:
            return [to_cuota_equipo_entity(cuota_equipo) for cuota_equipo in result]
        return []

    # setters

    def add(self, model: CobranzaCreate) -> CobranzaEntity:
        new_cobranza = CobranzaOrm(
            cod_cobranza=model.cod_cobranza,
            descripcion=model.descripcion,
        )
        self.session.add(new_cobranza)
        self.session.flush()
        self.session.refresh(new_cobranza)
        return to_cobranza_entity(new_cobranza)

    def delete_x_id(self, id: int) -> None:
        stmt = select(CobranzaOrm).where(CobranzaOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result:
            self.session.delete(result)
            self.session.flush()

    def delete_x_keys(self, cod_cobranza: str) -> None:
        stmt = select(CobranzaOrm).where(CobranzaOrm.cod_cobranza == cod_cobranza)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result:
            self.session.delete(result)
            self.session.flush()

    def update(self, model: CobranzaEdit) -> CobranzaEntity | None:
        stmt = select(CobranzaOrm).where(CobranzaOrm.id == model.id)
        cobranza = self.session.execute(stmt).scalar_one_or_none()
        if cobranza is None:
            return None

        for campo in model.model_fields_set:
            if campo == "id":
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(cobranza, campo, valor)

        self.session.flush()
        self.session.refresh(cobranza)
        return to_cobranza_entity(cobranza)
