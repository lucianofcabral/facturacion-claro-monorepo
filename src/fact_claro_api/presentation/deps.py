"""Dependencias de inyección para FastAPI.

`get_uow` entrega un `UnitOfWorkPort` sin abrir: cada caso de uso lo abre con
`with self.uow as uow` y hace commit explícito (el patrón del dominio). FastAPI
lo resuelve por request, así cada petición trabaja con su propia sesión.
"""

from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.infrastructure.adapters.uow import SqlAlchemyUnitOfWork
from fact_claro_api.infrastructure.config import Settings


def get_uow() -> UnitOfWorkPort:
    return SqlAlchemyUnitOfWork(Settings.session_factory)
