from enum import Enum

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.consultas import EquipoResumen
from fact_claro_api.domain.dto.create import EquipoCreate
from fact_claro_api.domain.dto.edit import EquipoEdit
from fact_claro_api.domain.entities import EquipoEntity
from fact_claro_api.domain.exceptions import EquipoNoEncontradoError
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CobranzaOrm,
    CuotaEquipoOrm,
    EquipoOrm,
    LineaOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import to_equipo_entity


class SqlAlchemyEquipoRepository:
    """Adapter: implementa CobranzaRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> EquipoEntity | None:
        stmt = select(EquipoOrm).where(EquipoOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_equipo_entity(result)

    def get_equipos(
        self,
        cod_cobranza: str | None = None,
        nro_linea: str | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[EquipoEntity]:
        stmt = select(EquipoOrm).options(
            selectinload(EquipoOrm.linea).selectinload(LineaOrm.cobranza),
            selectinload(EquipoOrm.cobranza),
        )
        if cod_cobranza is not None:
            stmt = stmt.join(CobranzaOrm).where(
                CobranzaOrm.cod_cobranza == cod_cobranza
            )
        if nro_linea is not None:
            stmt = stmt.join(LineaOrm).where(LineaOrm.nro_linea == nro_linea)
        if condicion is not None:
            stmt = stmt.where(EquipoOrm.condicion == condicion.value)
        result = self.session.execute(stmt).scalars().all()
        return [to_equipo_entity(equipo) for equipo in result]

    def get_equipos_resumen(
        self,
        nro_linea_like: str | None = None,
        descripcion_like: str | None = None,
        aniomes_primera_cuota: int | None = None,
    ) -> list[EquipoResumen]:
        """Equipos con el monto bruto de su cuota del primer ciclo (nro_cuota=1).

        Un left join con la subconsulta de cuotas nro_cuota=1 evita N+1: por
        cada equipo hay a lo sumo una cuota con nro_cuota=1. Los filtros LIKE
        (case-insensitive) acotan por línea y descripción del equipo; el
        filtro `aniomes_primera_cuota` (formato AAAAMM) acota por el ciclo de
        la primera cuota del equipo.
        """
        cuota_uno = (
            select(CuotaEquipoOrm.equipo_id, CuotaEquipoOrm.monto_cuota_bruto)
            .where(CuotaEquipoOrm.nro_cuota == 1)
            .subquery()
        )
        stmt = (
            select(EquipoOrm, cuota_uno.c.monto_cuota_bruto)
            .options(selectinload(EquipoOrm.linea))
            .outerjoin(cuota_uno, cuota_uno.c.equipo_id == EquipoOrm.id)
            .order_by(EquipoOrm.id)
        )
        if nro_linea_like is not None:
            stmt = stmt.join(LineaOrm).where(
                LineaOrm.nro_linea.ilike(f"%{nro_linea_like}%")
            )
        if descripcion_like is not None:
            stmt = stmt.where(EquipoOrm.descripcion.ilike(f"%{descripcion_like}%"))
        if aniomes_primera_cuota is not None:
            stmt = stmt.where(EquipoOrm.aniomes_primera_cuota == aniomes_primera_cuota)
        result = self.session.execute(stmt).all()
        return [
            EquipoResumen(
                id=equipo.id,
                nro_linea=equipo.linea.nro_linea,
                descripcion=equipo.descripcion or "",
                valor_bruto=(
                    float(equipo.valor_equipo_bruto)
                    if equipo.valor_equipo_bruto is not None
                    else None
                ),
                valor_cuota_bruto=(float(monto) if monto is not None else None),
                aniomes_primera_cuota=equipo.aniomes_primera_cuota,
            )
            for equipo, monto in result
        ]

    def contar_sin_cobranza(self) -> int:
        stmt = select(func.count()).where(EquipoOrm.cobranza_id.is_(None))
        return self.session.execute(stmt).scalar_one()

    def contar_sin_condicion(self) -> int:
        stmt = select(func.count()).where(EquipoOrm.condicion.is_(None))
        return self.session.execute(stmt).scalar_one()

    def listar_sin_cobranza(self) -> list[str]:
        stmt = (
            select(EquipoOrm.nro_serie, EquipoOrm.id)
            .where(EquipoOrm.cobranza_id.is_(None))
            .order_by(EquipoOrm.id)
        )
        return [
            nro_serie or str(equipo_id)
            for nro_serie, equipo_id in self.session.execute(stmt).all()
        ]

    def listar_sin_condicion(self) -> list[str]:
        stmt = (
            select(EquipoOrm.nro_serie, EquipoOrm.id)
            .where(EquipoOrm.condicion.is_(None))
            .order_by(EquipoOrm.id)
        )
        return [
            nro_serie or str(equipo_id)
            for nro_serie, equipo_id in self.session.execute(stmt).all()
        ]

    def add(self, model: EquipoCreate) -> EquipoEntity:
        equipo = EquipoOrm(
            linea_id=model.linea_id,
            descripcion=model.descripcion,
            nro_serie=model.nro_serie,
            cobranza_id=model.cobranza_id,
            condicion=model.condicion,
            aniomes_primera_cuota=model.aniomes_primera_cuota,
            valor_equipo_neto=model.valor_equipo_neto,
            valor_equipo_impuestos=model.valor_equipo_impuestos,
            valor_equipo_bruto=model.valor_equipo_bruto,
        )
        self.session.add(equipo)
        self.session.flush()
        self.session.refresh(equipo)
        return to_equipo_entity(equipo)

    def delete_x_id(self, id: int) -> None:
        stmt = select(EquipoOrm).where(EquipoOrm.id == id)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is not None:
            self.session.delete(result)
            self.session.flush()

    def update(self, model: EquipoEdit) -> EquipoEntity:
        stmt = select(EquipoOrm).where(EquipoOrm.id == model.id)
        equipo = self.session.execute(stmt).scalar_one_or_none()
        if equipo is None:
            raise EquipoNoEncontradoError(model.id)
        for campo in model.model_fields_set:
            if campo in ("id",):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(equipo, campo, valor)

        self.session.flush()
        self.session.refresh(equipo)
        return to_equipo_entity(equipo)
