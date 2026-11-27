from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoFacturaEnum,
)
from fact_claro_api.domain.dto.create import CicloCreate
from fact_claro_api.domain.dto.edit import CicloEdit
from fact_claro_api.domain.entities import (
    CargoCicloEntity,
    CicloEntity,
    ConsumoLineaEntity,
    CuotaEquipoEntity,
    DocumentoEntity,
    FacturaEntity,
)
from fact_claro_api.domain.exceptions import CicloNoEncontradoError
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CargoCicloOrm,
    CicloOrm,
    CobranzaOrm,
    ConceptoOrm,
    ConsumoLineaOrm,
    CuotaEquipoOrm,
    DocumentoOrm,
    EquipoOrm,
    FacturaOrm,
    LineaOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import (
    to_cargo_ciclo_entity,
    to_ciclo_entity,
    to_consumo_linea_entity,
    to_cuota_equipo_entity,
    to_documento_entity,
    to_factura_entity,
)


class SqlAlchemyCicloRepository:
    """Adapter: implementa CicloRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- getters ----------

    def get_x_id(self, id: int) -> CicloEntity | None:
        stmt = select(CicloOrm).where(CicloOrm.id == id)
        ciclo = self.session.scalars(stmt).one_or_none()
        if ciclo is None:
            return None
        return to_ciclo_entity(ciclo)

    def get_x_keys(self, anio: int, mes: int) -> CicloEntity | None:
        stmt = select(CicloOrm).where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        ciclo = self.session.scalars(stmt).one_or_none()
        if ciclo is None:
            return None
        return to_ciclo_entity(ciclo)

    def get_x_ids(self, ids: list[int]) -> list[CicloEntity]:
        """Ciclos cuyo id está en `ids`, en una sola consulta.

        Los ids inexistentes se omiten (no levanta): quien resuelve el error
        es el use case, revisando cuáles ids volvieron.
        """
        if not ids:
            return []
        stmt = select(CicloOrm).where(CicloOrm.id.in_(sorted(set(ids))))
        return [to_ciclo_entity(ciclo) for ciclo in self.session.scalars(stmt).all()]

    def get_x_keys_batch(
        self,
        keys: list[tuple[int, int]],
    ) -> list[CicloEntity]:
        """Ciclos para los pares `(anio, mes)` de `keys`, en una sola consulta.

        Los pares sin ciclo se omiten (no levanta).
        """
        if not keys:
            return []
        stmt = select(CicloOrm).where(
            tuple_(CicloOrm.anio, CicloOrm.mes).in_(sorted(set(keys)))
        )
        return [to_ciclo_entity(ciclo) for ciclo in self.session.scalars(stmt).all()]

    def get_last_n(
        self,
        anio: int,
        mes: int,
        n: int = 12,
    ) -> list[CicloEntity]:
        stmt = (
            select(CicloOrm)
            .where(
                CicloOrm.anio == anio,
                CicloOrm.mes == mes,
            )
            .order_by(CicloOrm.anio_mes.desc())
            .limit(n)
        )
        return [to_ciclo_entity(ciclo) for ciclo in self.session.scalars(stmt).all()]

    def listar_todos(
        self,
        offset: int,
        limit: int,
        solo_con_facturas: bool = True,
    ) -> tuple[int, list[CicloEntity]]:
        """Devuelve (total, página) de los ciclos ordenados por anio_mes
        descendente, con paginación por offset/limit. Con
        `solo_con_facturas` (default True) solo cuentan los ciclos que
        tienen al menos una factura, tanto en el total como en la página.
        """
        stmt = select(CicloOrm)
        if solo_con_facturas:
            stmt = stmt.where(CicloOrm.id.in_(select(FacturaOrm.ciclo_id).distinct()))
        total = self.session.scalar(select(func.count()).select_from(stmt.subquery()))
        pagina = stmt.order_by(CicloOrm.anio_mes.desc()).offset(offset).limit(limit)
        return (
            int(total or 0),
            [to_ciclo_entity(ciclo) for ciclo in self.session.scalars(pagina).all()],
        )

    def contar_lineas(self, ciclo_ids: list[int]) -> dict[int, int]:
        """Cuenta líneas distintas por ciclo a partir de los consumos.

        Una línea cuenta una sola vez por ciclo aunque tenga varios
        conceptos, porque el join es consumo_linea -> factura -> ciclo y
        se agrupa con COUNT(DISTINCT linea_id).
        """
        if not ciclo_ids:
            return {}
        stmt = (
            select(
                FacturaOrm.ciclo_id, func.count(func.distinct(ConsumoLineaOrm.linea_id))
            )
            .join(ConsumoLineaOrm, ConsumoLineaOrm.factura_id == FacturaOrm.id)
            .where(FacturaOrm.ciclo_id.in_(ciclo_ids))
            .group_by(FacturaOrm.ciclo_id)
        )
        return {ciclo_id: int(n) for ciclo_id, n in self.session.execute(stmt).all()}

    def contar_documentos(self, ciclo_ids: list[int]) -> dict[int, int]:
        """Cuenta los documentos subidos por ciclo (una fila por archivo)."""
        if not ciclo_ids:
            return {}
        stmt = (
            select(DocumentoOrm.ciclo_id, func.count())
            .where(DocumentoOrm.ciclo_id.in_(ciclo_ids))
            .group_by(DocumentoOrm.ciclo_id)
        )
        return {ciclo_id: int(n) for ciclo_id, n in self.session.execute(stmt).all()}

    def contar_cuotas(self, ciclo_ids: list[int]) -> dict[int, int]:
        """Cuenta las filas de cuotas de equipos por ciclo (cada cuota
        individual, no el equipo)."""
        if not ciclo_ids:
            return {}
        stmt = (
            select(CuotaEquipoOrm.ciclo_id, func.count())
            .where(CuotaEquipoOrm.ciclo_id.in_(ciclo_ids))
            .group_by(CuotaEquipoOrm.ciclo_id)
        )
        return {ciclo_id: int(n) for ciclo_id, n in self.session.execute(stmt).all()}

    def get_facturas(
        self,
        anio: int,
        mes: int,
        tipo_factura: TipoFacturaEnum | None = None,
    ) -> list[FacturaEntity]:
        stmt = (
            select(FacturaOrm)
            .options(selectinload(FacturaOrm.ciclo))
            .join(CicloOrm, FacturaOrm.ciclo_id == CicloOrm.id)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        )
        if tipo_factura is not None:
            stmt = stmt.where(FacturaOrm.tipo_factura == tipo_factura.value)

        return [
            to_factura_entity(factura) for factura in self.session.scalars(stmt).all()
        ]

    def get_consumos(
        self,
        anio: int,
        mes: int,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        tipo_concepto: TipoConceptoEnum | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[ConsumoLineaEntity]:
        stmt = (
            select(ConsumoLineaOrm)
            .options(
                selectinload(ConsumoLineaOrm.factura).selectinload(FacturaOrm.ciclo),
                selectinload(ConsumoLineaOrm.linea).selectinload(LineaOrm.cobranza),
                selectinload(ConsumoLineaOrm.concepto),
                selectinload(ConsumoLineaOrm.plan),
                selectinload(ConsumoLineaOrm.equipo),
            )
            .join(FacturaOrm, ConsumoLineaOrm.factura_id == FacturaOrm.id)
            .join(CicloOrm, FacturaOrm.ciclo_id == CicloOrm.id)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        )

        needs_linea_join = (
            nro_linea is not None or cod_cobranza is not None or condicion is not None
        )
        if needs_linea_join:
            stmt = stmt.join(LineaOrm, ConsumoLineaOrm.linea_id == LineaOrm.id)
        if nro_linea is not None:
            stmt = stmt.where(LineaOrm.nro_linea == nro_linea)
        if cod_cobranza is not None:
            stmt = stmt.join(CobranzaOrm, LineaOrm.cobranza_id == CobranzaOrm.id).where(
                CobranzaOrm.cod_cobranza == cod_cobranza
            )
        if tipo_concepto is not None:
            stmt = stmt.join(
                ConceptoOrm, ConsumoLineaOrm.concepto_id == ConceptoOrm.id
            ).where(ConceptoOrm.tipo_concepto == tipo_concepto.value)
        if condicion is not None:
            stmt = stmt.where(LineaOrm.condicion == condicion.value)

        consumos = self.session.scalars(stmt).all()
        return [to_consumo_linea_entity(consumo=consumo) for consumo in consumos]

    def get_cargos_x_keys(self, anio: int, mes: int) -> list[CargoCicloEntity]:
        stmt = (
            select(CargoCicloOrm)
            .options(
                selectinload(CargoCicloOrm.concepto),
                selectinload(CargoCicloOrm.factura).selectinload(FacturaOrm.ciclo),
            )
            .join(FacturaOrm)
            .join(CicloOrm)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        )
        cargos = self.session.scalars(stmt).all()
        return [to_cargo_ciclo_entity(cargo=cargo) for cargo in cargos]

    def get_documentos(self, anio: int, mes: int) -> list[DocumentoEntity]:
        stmt = (
            select(DocumentoOrm)
            .join(CicloOrm)
            .where(CicloOrm.anio == anio, CicloOrm.mes == mes)
        )
        docs = list(self.session.scalars(stmt).all())
        return [to_documento_entity(doc) for doc in docs]

    def get_cuotas_equipos(
        self,
        anio: int,
        mes: int,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        tipo_concepto: TipoConceptoEnum | None = None,
        condicion: CondicionEnum | None = None,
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
            .join(CicloOrm, CuotaEquipoOrm.ciclo_id == CicloOrm.id)
            .where(
                CicloOrm.anio == anio,
                CicloOrm.mes == mes,
            )
        )

        if nro_linea is not None:
            stmt = (
                stmt.join(EquipoOrm, CuotaEquipoOrm.equipo_id == EquipoOrm.id)
                .join(LineaOrm, EquipoOrm.linea_id == LineaOrm.id)
                .where(LineaOrm.nro_linea == nro_linea)
            )

        if cod_cobranza is not None:
            stmt = stmt.join(
                CobranzaOrm, CuotaEquipoOrm.cobranza_id == CobranzaOrm.id
            ).where(CobranzaOrm.cod_cobranza == cod_cobranza)
        if condicion is not None:
            stmt = stmt.where(CuotaEquipoOrm.condicion == condicion.value)

        cuotas = self.session.scalars(stmt).all()
        return [to_cuota_equipo_entity(cuota) for cuota in cuotas]

    # ---------- setters ----------

    def add(self, model: CicloCreate) -> CicloEntity:
        ciclo = CicloOrm(
            anio=model.anio,
            mes=model.mes,
            anio_mes=model.anio_mes,
            nombre_corto=model.nombre_corto,
            nombre_largo=model.nombre_largo,
            fecha_inicio=model.fecha_inicio,
            fecha_fin=model.fecha_fin,
        )
        self.session.add(ciclo)
        self.session.flush()
        self.session.refresh(ciclo)
        return to_ciclo_entity(ciclo)

    def update(self, model: CicloEdit) -> CicloEntity:
        stmt = select(CicloOrm).where(CicloOrm.id == model.id)
        ciclo = self.session.scalars(stmt).one_or_none()
        if ciclo is None:
            # el id no alcanza para conocer anio/mes: sentinela 0,0
            raise CicloNoEncontradoError(0, 0)

        for campo in model.model_fields_set:
            if campo == "id":
                continue
            setattr(ciclo, campo, getattr(model, campo))

        self.session.flush()
        self.session.refresh(ciclo)
        return to_ciclo_entity(ciclo)

    def get_amhasta(
        self,
        anio: int,
        mes: int,
        n: int,
    ) -> int:
        """Devuelve el anio_mes (formato AAAAMM) que resulta de avanzar
        `n` meses calendario desde `anio`/`mes` (n=0 devuelve el mismo mes).
        Cálculo puramente aritmético: los ciclos de facturación son
        mensuales y secuenciales, no requiere consultar la base.
        """
        total_meses = anio * 12 + (mes - 1) + n
        anio_final, mes_final = divmod(total_meses, 12)
        return anio_final * 100 + (mes_final + 1)
