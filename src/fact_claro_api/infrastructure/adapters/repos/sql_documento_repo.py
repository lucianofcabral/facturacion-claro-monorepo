from enum import Enum

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, defer

from fact_claro_api.domain.dto.create import DocumentoCreate
from fact_claro_api.domain.dto.edit import DocumentoEdit
from fact_claro_api.domain.entities import DocumentoEntity
from fact_claro_api.domain.exceptions import DocumentoNoEncontradoError
from fact_claro_api.infrastructure.adapters.modelos_orm import CicloOrm, DocumentoOrm
from fact_claro_api.infrastructure.adapters.repos.helpers import to_documento_entity


class SqlAlchemyDocumentoRepository:
    """Adapter: implementa DocumentoRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    def get_x_hash(self, document_hash: str) -> DocumentoEntity | None:
        stmt = select(DocumentoOrm).where(DocumentoOrm.document_hash == document_hash)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_documento_entity(result)

    def get_x_ciclo(self, ciclo_id: int) -> list[DocumentoEntity]:
        stmt = (
            select(DocumentoOrm)
            .where(DocumentoOrm.ciclo_id == ciclo_id)
            .options(defer(DocumentoOrm.contenido))
        )
        results = self.session.execute(stmt).scalars().all()
        return [to_documento_entity(result) for result in results]

    def get_x_cierre(self, cierre_id: int) -> list[DocumentoEntity]:
        stmt = (
            select(DocumentoOrm)
            .where(DocumentoOrm.cierre_id == cierre_id)
            .options(defer(DocumentoOrm.contenido))
        )
        results = self.session.execute(stmt).scalars().all()
        return [to_documento_entity(result) for result in results]

    def contar_documentos_por_cierre(self, cierre_ids: list[int]) -> dict[int, int]:
        """Cantidad de documentos por cierre, en una sola consulta agregada.

        Los cierres sin documentos se omiten (el use case los cuenta como 0).
        """
        if not cierre_ids:
            return {}
        stmt = (
            select(DocumentoOrm.cierre_id, func.count())
            .where(DocumentoOrm.cierre_id.in_(sorted(set(cierre_ids))))
            .group_by(DocumentoOrm.cierre_id)
        )
        return {cierre_id: int(n) for cierre_id, n in self.session.execute(stmt).all()}

    def get_documents(
        self,
        anio: int | None = None,
        mes: int | None = None,
        nombre_like: str = "",
        tipo_like="",
    ) -> list[DocumentoEntity]:
        stmt = select(DocumentoOrm)
        if (anio is not None) and (mes is not None):
            stmt = stmt.join(CicloOrm, DocumentoOrm.ciclo_id == CicloOrm.id)
            if anio is not None:
                stmt = stmt.where(CicloOrm.anio == anio)
            if mes is not None:
                stmt = stmt.where(CicloOrm.mes == mes)
        if nombre_like:
            stmt = stmt.where(DocumentoOrm.nombre.ilike(f"%{nombre_like}%"))
        if tipo_like:
            stmt = stmt.where(DocumentoOrm.tipo.ilike(f"%{tipo_like}%"))
        stmt = stmt.options(defer(DocumentoOrm.contenido))
        results = self.session.execute(stmt).scalars().all()
        return [to_documento_entity(result) for result in results]

    # setters

    def delete_x_hash(self, document_hash: str) -> None:
        stmt = select(DocumentoOrm).where(DocumentoOrm.document_hash == document_hash)
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is not None:
            self.session.delete(result)
            self.session.flush()

    def update(self, model: DocumentoEdit) -> DocumentoEntity:
        stmt = select(DocumentoOrm).where(
            DocumentoOrm.document_hash == model.document_hash
        )
        docu = self.session.execute(stmt).scalar_one_or_none()
        if docu is None:
            raise DocumentoNoEncontradoError(model.document_hash)

        for campo in model.model_fields_set:
            if campo in ("id", "document_hash", "ciclo_id"):
                continue
            valor = getattr(model, campo)
            if isinstance(valor, Enum):
                valor = valor.value
            setattr(docu, campo, valor)
        self.session.flush()
        return to_documento_entity(docu)

    def get_all(self) -> list[DocumentoEntity]:
        stmt = select(DocumentoOrm).options(defer(DocumentoOrm.contenido))
        results = self.session.execute(stmt).scalars().all()
        return [to_documento_entity(result) for result in results]

    def exists(self, document_hash: str) -> bool:
        stmt = select(exists().where(DocumentoOrm.document_hash == document_hash))
        return self.session.execute(stmt).scalar()

    def add(self, model: DocumentoCreate) -> DocumentoEntity:
        docu = DocumentoOrm(
            document_hash=model.document_hash,
            ciclo_id=model.ciclo_id,
            cierre_id=model.cierre_id,
            tipo=model.tipo,
            nombre=model.nombre,
            tamanio=model.tamanio,
            contenido=model.contenido,
            mime=model.mime,
            descripcion=model.descripcion,
        )
        self.session.add(docu)
        self.session.flush()
        self.session.refresh(docu)
        return to_documento_entity(docu)
