import logging

from sqlalchemy.orm import Session, sessionmaker

from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.infrastructure.adapters.repos import (
    SqlAlchemyCargoCicloRepository,
    SqlAlchemyCicloRepository,
    SqlAlchemyCierreRepository,
    SqlAlchemyCobranzaRepository,
    SqlAlchemyConceptoRepository,
    SqlAlchemyConsumoLineaRepository,
    SqlAlchemyCuotaEquipoRepository,
    SqlAlchemyDatasetRepository,
    SqlAlchemyDocumentoRepository,
    SqlAlchemyEquipoRepository,
    SqlAlchemyFacturaRepository,
    SqlAlchemyLineaRepository,
    SqlAlchemyPlanillaRepository,
    SqlAlchemyPlanRepository,
    SqlAlchemyUsuarioRepository,
)

logger = logging.getLogger(__name__)


class SqlAlchemyUnitOfWork(UnitOfWorkPort):
    def __init__(self, session_factory: sessionmaker[Session]):
        self.session_factory = session_factory
        self.session: Session | None = None

    def __enter__(self) -> SqlAlchemyUnitOfWork:
        self.session = self.session_factory()

        # todos los repos comparten la misma sesión -> misma transacción
        self.cargo_ciclos: SqlAlchemyCargoCicloRepository = (
            SqlAlchemyCargoCicloRepository(self.session)
        )
        self.ciclos: SqlAlchemyCicloRepository = SqlAlchemyCicloRepository(self.session)
        self.cierres: SqlAlchemyCierreRepository = SqlAlchemyCierreRepository(
            self.session
        )
        self.cobranzas: SqlAlchemyCobranzaRepository = SqlAlchemyCobranzaRepository(
            self.session
        )
        self.conceptos: SqlAlchemyConceptoRepository = SqlAlchemyConceptoRepository(
            self.session
        )
        self.consumo_lineas: SqlAlchemyConsumoLineaRepository = (
            SqlAlchemyConsumoLineaRepository(self.session)
        )
        self.cuota_equipos: SqlAlchemyCuotaEquipoRepository = (
            SqlAlchemyCuotaEquipoRepository(self.session)
        )
        self.datasets: SqlAlchemyDatasetRepository = SqlAlchemyDatasetRepository(
            self.session
        )
        self.documentos: SqlAlchemyDocumentoRepository = SqlAlchemyDocumentoRepository(
            self.session
        )
        self.equipos: SqlAlchemyEquipoRepository = SqlAlchemyEquipoRepository(
            self.session
        )
        self.facturas: SqlAlchemyFacturaRepository = SqlAlchemyFacturaRepository(
            self.session
        )
        self.lineas: SqlAlchemyLineaRepository = SqlAlchemyLineaRepository(self.session)
        self.planes: SqlAlchemyPlanRepository = SqlAlchemyPlanRepository(self.session)
        self.planillas: SqlAlchemyPlanillaRepository = SqlAlchemyPlanillaRepository(
            self.session
        )
        self.usuarios: SqlAlchemyUsuarioRepository = SqlAlchemyUsuarioRepository(
            self.session
        )

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # El commit siempre es explícito en el use case; aquí solo limpiamos.
        # Si hay una excepción activa, queda el rastro antes del rollback.
        if exc_type is not None:
            logger.error(
                "Rollback por excepción en UoW",
                exc_info=(exc_type, exc_val, exc_tb),
            )
        self.rollback()
        self.session.close()

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()
