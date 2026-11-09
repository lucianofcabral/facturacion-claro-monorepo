from sqlalchemy import select
from sqlalchemy.orm import Session

from fact_claro_api.domain.dto.create import UsuarioCreate
from fact_claro_api.domain.entities import UsuarioEntity
from fact_claro_api.infrastructure.adapters.modelos_orm import UsuarioOrm


def to_usuario_entity(orm: UsuarioOrm) -> UsuarioEntity:
    return UsuarioEntity(
        id=orm.id,
        username=orm.username,
        password_hash=orm.password_hash,
        role=orm.role,
        active=orm.active,
        creado=orm.creado,
    )


class SqlAlchemyUsuarioRepository:
    """Adapter: implementa UsuarioRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    def get_x_username(self, username: str) -> UsuarioEntity | None:
        stmt = select(UsuarioOrm).where(UsuarioOrm.username == username)
        orm = self.session.execute(stmt).scalar_one_or_none()
        return to_usuario_entity(orm) if orm else None

    def list_all(self) -> list[UsuarioEntity]:
        stmt = select(UsuarioOrm)
        orms = self.session.execute(stmt).scalars().all()
        return [to_usuario_entity(orm) for orm in orms]

    def add(self, model: UsuarioCreate) -> UsuarioEntity:
        orm = UsuarioOrm(
            username=model.username, password_hash=model.password_hash, role=model.role
        )
        self.session.add(orm)
        self.session.flush()
        self.session.refresh(orm)
        return to_usuario_entity(orm)

    def get_x_id(self, id: int) -> UsuarioEntity | None:
        stmt = select(UsuarioOrm).where(UsuarioOrm.id == id)
        orm = self.session.execute(stmt).scalar_one_or_none()
        return to_usuario_entity(orm) if orm else None

    def update_password(self, id: int, password_hash: str) -> UsuarioEntity | None:
        stmt = select(UsuarioOrm).where(UsuarioOrm.id == id)
        orm = self.session.execute(stmt).scalar_one_or_none()
        if orm is None:
            return None
        orm.password_hash = password_hash
        self.session.flush()
        self.session.refresh(orm)
        return to_usuario_entity(orm)
