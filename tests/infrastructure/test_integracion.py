"""Tests de integración quirúrgicos contra Postgres real y descartable
(testcontainers). No se cubre cada repo: se eligen 2 riesgos concretos
que solo se pueden validar con una base real, no con fakes.
"""

from sqlalchemy import event

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.create import LineaCreate, PlanCreate
from fact_claro_api.infrastructure.adapters.modelos_orm import CobranzaOrm
from fact_claro_api.infrastructure.adapters.repos.sql_linea_repo import (
    SqlAlchemyLineaRepository,
)
from fact_claro_api.infrastructure.adapters.uow import SqlAlchemyUnitOfWork


class ContadorDeQueries:
    """Cuenta cuántas sentencias SQL ejecuta SQLAlchemy en un bloque,
    para probar que selectinload evita N+1 (no cuenta la cantidad de
    filas, cuenta la cantidad de queries)."""

    def __init__(self, session):
        self.session = session
        self.total = 0

    def __enter__(self):
        event.listen(self.session.bind, "before_cursor_execute", self._contar)
        return self

    def __exit__(self, *args):
        event.remove(self.session.bind, "before_cursor_execute", self._contar)

    def _contar(self, *args, **kwargs):
        self.total += 1


class TestSelectinloadEvitaNMasUno:
    def test_get_lineas_no_hace_una_query_por_cobranza(self, db_session):
        # Arrange: 5 líneas, cada una con su propia cobranza.
        for i in range(5):
            cobranza = CobranzaOrm(
                cod_cobranza=f"COB{i:03d}", descripcion=f"Cobranza {i}"
            )
            db_session.add(cobranza)
            db_session.flush()

        repo = SqlAlchemyLineaRepository(db_session)
        for i in range(5):
            cobranza_id = (
                db_session.query(CobranzaOrm)
                .filter_by(cod_cobranza=f"COB{i:03d}")
                .one()
                .id
            )
            repo.add(
                LineaCreate(
                    nro_linea=f"112233445{i}",
                    cobranza_id=cobranza_id,
                    condicion=CondicionEnum.SM,
                )
            )
        db_session.commit()

        # Act: contar queries al traer las 5 líneas CON su cobranza.
        with ContadorDeQueries(db_session) as contador:
            lineas = repo.get_lineas()
            for linea in lineas:
                _ = linea.cobranza.cod_cobranza  # fuerza el acceso a la relación

        # Assert: 1 query por lineas + 1 query batch por selectinload = 2.
        # Si hiciera N+1, serían 1 + 5 = 6.
        assert len(lineas) == 5
        assert contador.total == 2


class TestTransaccionDeUnitOfWork:
    def test_commit_persiste_los_cambios(self, postgres_engine):
        from sqlalchemy.orm import sessionmaker

        session_factory = sessionmaker(bind=postgres_engine)
        uow = SqlAlchemyUnitOfWork(session_factory)

        with uow as u:
            u.planes.add(PlanCreate(id_plan="PLAN0001", descripcion="Plan de prueba"))
            u.commit()

        with uow as u:
            plan = u.planes.get_x_keys(id_plan="PLAN0001")

        assert plan is not None
        assert plan.id_plan == "PLAN0001"

    def test_sin_commit_los_cambios_se_descartan(self, postgres_engine):
        from sqlalchemy.orm import sessionmaker

        session_factory = sessionmaker(bind=postgres_engine)
        uow = SqlAlchemyUnitOfWork(session_factory)

        with uow as u:
            u.planes.add(PlanCreate(id_plan="PLAN0002", descripcion="Plan de prueba"))
            # Sin u.commit(): __exit__ hace rollback.

        with uow as u:
            plan = u.planes.get_x_keys(id_plan="PLAN0002")

        assert plan is None
