import hashlib
import mimetypes
from pathlib import Path

from fact_claro_api.domain.dto.create import DocumentoCreate
from fact_claro_api.domain.entities import DocumentoEntity
from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CierreNoEncontradoError,
    EntidadNoEncontradaError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


class SubirDocumentoUseCase:
    """Sube un documento (PDF u otro archivo chico) atado a un ciclo de
    facturación, identificado por año/mes. El almacenamiento es solo en
    Postgres (columna `contenido`), sin copia en filesystem.

    Es idempotente por contenido: si el hash SHA-256 ya existe, devuelve
    el DocumentoEntity existente sin insertar de nuevo (subir el mismo
    archivo dos veces no es un error, es el caso normal).
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self,
        anio: int,
        mes: int,
        contenido: bytes | None = None,
        path: str | Path | None = None,
        nombre: str | None = None,
        descripcion: str = "",
        cierre_id: int | None = None,
    ) -> DocumentoEntity:
        if (contenido is None) == (path is None):
            raise ValueError(
                "Debe proveerse exactamente uno de 'contenido' o 'path', no ambos ni ninguno."
            )

        if path is not None:
            p = Path(path)
            contenido = p.read_bytes()
            nombre = nombre or p.name
            tipo = p.suffix.lstrip(".") or "unknown"
            mime = mimetypes.guess_type(p.name)[0] or ""
        else:
            nombre = nombre or "documento"
            tipo = Path(nombre).suffix.lstrip(".") or "unknown"
            mime = mimetypes.guess_type(nombre)[0] or ""

        document_hash = hashlib.sha256(contenido).hexdigest()

        with self.uow as uow:
            existente = uow.documentos.get_x_hash(document_hash)
            if existente is not None:
                return existente

            ciclo = uow.ciclos.get_x_keys(anio=anio, mes=mes)
            if ciclo is None:
                raise CicloNoEncontradoError(anio, mes)

            if cierre_id is not None:
                cierre = uow.cierres.get_cierre_x_id(cierre_id)
                if cierre is None:
                    raise CierreNoEncontradoError(cierre_id)
                if cierre.ciclo.id != ciclo.id:
                    raise ValueError(
                        f"El cierre {cierre_id} pertenece al ciclo {cierre.ciclo.id}, "
                        f"no al ciclo {ciclo.id} del documento."
                    )

            nuevo = DocumentoCreate(
                document_hash=document_hash,
                ciclo_id=ciclo.id,
                cierre_id=cierre_id,
                tipo=tipo,
                nombre=nombre,
                tamanio=len(contenido),
                contenido=contenido,
                mime=mime,
                descripcion=descripcion,
            )
            documento = uow.documentos.add(nuevo)
            uow.commit()
            return documento


class DocumentosCicloUseCase:
    """Documentos atados a un ciclo para la UI del hub.

    `listar` devuelve los metadatos; `subir` delega en `SubirDocumentoUseCase`
    resolviendo el anio/mes a partir del ciclo; `obtener` devuelve el
    documento (con su contenido) para la descarga.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def _ciclo(self, uow: UnitOfWorkPort, ciclo_id: int):
        ciclo = uow.ciclos.get_x_id(ciclo_id)
        if ciclo is None:
            raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
        return ciclo

    def listar(self, ciclo_id: int) -> list[DocumentoEntity]:
        with self.uow as uow:
            self._ciclo(uow, ciclo_id)
            return uow.documentos.get_x_ciclo(ciclo_id)

    def subir(
        self,
        ciclo_id: int,
        contenido: bytes,
        nombre: str | None = None,
        descripcion: str = "",
    ) -> DocumentoEntity:
        with self.uow as uow:
            ciclo = self._ciclo(uow, ciclo_id)
            anio, mes = ciclo.anio, ciclo.mes
        return SubirDocumentoUseCase(self.uow).execute(
            anio,
            mes,
            contenido=contenido,
            nombre=nombre,
            descripcion=descripcion,
        )

    def obtener(self, ciclo_id: int, document_hash: str) -> DocumentoEntity:
        with self.uow as uow:
            documento = uow.documentos.get_x_hash(document_hash)
            if documento is None or documento.ciclo_id != ciclo_id:
                raise EntidadNoEncontradaError(
                    f"No existe el documento {document_hash} del ciclo {ciclo_id}"
                )
            return documento
