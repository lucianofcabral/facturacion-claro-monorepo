from enum import Enum

from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import CuotaEquipoCreate
from fact_claro_api.domain.dto.edit import CuotaEquipoEdit
from fact_claro_api.domain.entities import CuotaEquipoEntity
from fact_claro_api.domain.exceptions import CuotaEquipoNoEncontradaError
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CicloOrm,
    CobranzaOrm,
    CuotaEquipoOrm,
    EquipoOrm,
    LineaOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import to_cuota_equipo_entity


class SqlAlchemyCuotaEquipoRepository:
    """Adapter: implementa CuotaEquipoRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------
    def get_x_id(self, equipo_id: int, ciclo_id: int) -> CuotaEquipoEntity | None:
        stmt = (
            select(CuotaEquipoOrm)
            .options(
                selectinload(CuotaEquipoOrm.ciclo),
                selectinload(CuotaEquipoOrm.equipo).options(
                    selectinload(EquipoOrm.linea).selectinload(LineaOrm.cobranza),
                    selectinload(EquipoOrm.cobranza),
                ),
            )
            .where(
                CuotaEquipoOrm.equipo_id == equipo_id,
                CuotaEquipoOrm.ciclo_id == ciclo_id,
            )
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_cuota_equipo_entity(result)

    def get_x_keys(
        self,
        anio: int,
        mes: int,
        equipo_id: int,
    ) -> CuotaEquipoEntity | None:
        stmt = (
            select(CuotaEquipoOrm)
            .options(
                selectinload(CuotaEquipoOrm.ciclo),
                selectinload(CuotaEquipoOrm.equipo).options(
                    selectinload(EquipoOrm.linea).selectinload(LineaOrm.cobranza),
                    selectinload(EquipoOrm.cobranza),
                ),
            )
            .join(CicloOrm)
            .where(
                CuotaEquipoOrm.equipo_id == equipo_id,
                CicloOrm.anio == anio,
                CicloOrm.mes == mes,
            )
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_cuota_equipo_entity(result)

    def get_cuotas(
        self,
        equipo_id: int | None = None,
        nro_linea: str | None = None,
        condicion: CondicionEnum | None = None,
        cod_cobranza: str | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[CuotaEquipoEntity]:
        stmt = (
            select(CuotaEquipoOrm)
            .options(
                selectinload(CuotaEquipoOrm.ciclo),
                selectinload(CuotaEquipoOrm.equipo).options(
                    selectinload(EquipoOrm.linea).selectinload(LineaOrm.cobranza),
                    selectinload(EquipoOrm.cobranza),
                ),
            )
            .join(CicloOrm)
        )
        if equipo_id is not None:
            stmt = stmt.where(CuotaEquipoOrm.equipo_id == equipo_id)
        if nro_linea is not None:
            stmt = stmt.join(EquipoOrm).where(
                EquipoOrm.linea.has(LineaOrm.nro_linea == nro_linea)
            )
        if condicion is not None:
            stmt = stmt.where(CuotaEquipoOrm.condicion == condicion.value)
        if cod_cobranza is not None:
            stmt = stmt.join(CobranzaOrm).where(
                CobranzaOrm.cod_cobranza == cod_cobranza
            )
        if anio is not None:
            stmt = stmt.where(CicloOrm.anio == anio)
        if mes is not None:
            stmt = stmt.where(CicloOrm.mes == mes)

        result = self.session.execute(stmt).scalars().all()
        return [to_cuota_equipo_entity(cuota) for cuota in result]

    def exists(self, equipo_id: int, ciclo_id: int) -> bool:
        stmt = select(
            exists().where(
                CuotaEquipoOrm.equipo_id == equipo_id,
                CuotaEquipoOrm.ciclo_id == ciclo_id,
            )
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        return result is not None

    # setters
    def add(self, model: CuotaEquipoCreate) -> CuotaEquipoEntity:
        cuota_equipo = CuotaEquipoOrm(
            ciclo_id=model.ciclo_id,
            equipo_id=model.equipo_id,
            cobranza_id=model.cobranza_id,
            condicion=model.condicion,
            nro_cuota=model.nro_cuota,
            monto_cuota_neto=model.monto_cuota_neto,
            monto_cuota_impuestos=model.monto_cuota_impuestos,
            monto_cuota_bruto=model.monto_cuota_bruto,
        )
        self.session.add(cuota_equipo)
        self.session.flush()
        self.session.refresh(cuota_equipo)
        return to_cuota_equipo_entity(cuota_equipo)

    def delete_x_id(self, equipo_id: int, ciclo_id: int) -> None:
        stmt = select(CuotaEquipoOrm).where(
            CuotaEquipoOrm.equipo_id == equipo_id,
            CuotaEquipoOrm.ciclo_id == ciclo_id,
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is not None:
            self.session.delete(result)
            self.session.flush()

    def update(self, model: CuotaEquipoEdit) -> CuotaEquipoEntity:
        stmt = select(CuotaEquipoOrm).where(
            CuotaEquipoOrm.equipo_id == model.equipo_id,
            CuotaEquipoOrm.ciclo_id == model.ciclo_id,
        )
        cuota_equipo = self.session.execute(stmt).scalar_one_or_none()
        if cuota_equipo is None:
            raise CuotaEquipoNoEncontradaError(model.equipo_id, model.ciclo_id)

        for campo in model.model_fields_set:
            if campo in ("equipo_id", "ciclo_id"):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(cuota_equipo, campo, valor)

        self.session.flush()
        self.session.refresh(cuota_equipo)
        return to_cuota_equipo_entity(cuota_equipo)
