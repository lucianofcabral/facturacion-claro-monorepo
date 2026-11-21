"""Endpoints del hub de un ciclo: cierre, asiento, documentos, exportación
Excel, cuotas y consumos. Todo bajo ``/ciclos/{ciclo_id}/...``.

Las respuestas de lectura reutilizan entidades/DTOs de dominio ya existentes;
solo se define ``DocumentoResumen`` (metadatos sin el contenido binario) en
``presentation/schemas/ciclo_hub.py``.
"""

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from fact_claro_api.application.use_cases.asiento import GenerarAsientoPdfUseCase
from fact_claro_api.application.use_cases.cobranzas import CuotasCicloUseCase
from fact_claro_api.application.use_cases.consumos import CicloConsumosUseCase
from fact_claro_api.application.use_cases.datasets import (
    CerrarCicloUseCase,
    EstadoCierreUseCase,
    ExportarDatasetExcelUseCase,
    ReabrirCicloUseCase,
)
from fact_claro_api.application.use_cases.documentos import DocumentosCicloUseCase
from fact_claro_api.domain.dto.consultas import (
    CobranzaCuotaDetalle,
    ConsumoCicloDetalle,
    ConsumoCicloResumen,
)
from fact_claro_api.domain.entities import CierreEntity, DocumentoEntity
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.schemas.ciclo_hub import DocumentoResumen
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(prefix="/ciclos/{ciclo_id}", tags=["ciclo-hub"])


def _resumen_documento(documento: DocumentoEntity) -> DocumentoResumen:
    return DocumentoResumen(
        document_hash=documento.document_hash,
        ciclo_id=documento.ciclo_id,
        cierre_id=documento.cierre_id,
        tipo=documento.tipo,
        nombre=documento.nombre,
        tamanio=documento.tamanio,
        mime=documento.mime,
        descripcion=documento.descripcion,
        creado=documento.creado,
    )


# --- Cierre -------------------------------------------------------------------


@router.get("/cierre", response_model=CierreEntity | None)
def estado_cierre(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> CierreEntity | None:
    """Estado del cierre vigente del ciclo (``null`` si no hay cierre)."""
    return EstadoCierreUseCase(uow).execute(ciclo_id)


@router.post("/cierre", response_model=CierreEntity, status_code=201)
def cerrar_ciclo(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> CierreEntity:
    """Cierra el ciclo: snapshot de planillas + factura + asiento."""
    return CerrarCicloUseCase(uow).execute(ciclo_id)


@router.delete("/cierre", status_code=204)
def reabrir_ciclo(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> None:
    """Reabre el ciclo: desmarca el cierre vigente para corregir cuotas."""
    ReabrirCicloUseCase(uow).execute(ciclo_id)


# --- Asiento ------------------------------------------------------------------


@router.post("/asiento")
def generar_asiento(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> Response:
    """Genera el asiento contable (PDF) del cierre vigente y lo devuelve."""
    documento = GenerarAsientoPdfUseCase(uow).execute(ciclo_id)
    return Response(
        content=documento.contenido or b"",
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{documento.nombre}"'},
    )


# --- Documentos ---------------------------------------------------------------


@router.get("/documentos", response_model=list[DocumentoResumen])
def listar_documentos(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> list[DocumentoResumen]:
    """Lista los documentos del ciclo (metadatos, sin contenido)."""
    return [
        _resumen_documento(documento)
        for documento in DocumentosCicloUseCase(uow).listar(ciclo_id)
    ]


@router.post("/documentos", response_model=DocumentoResumen, status_code=201)
async def subir_documento(
    ciclo_id: int,
    archivo: UploadFile = File(...),
    descripcion: str = Form(""),
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> DocumentoResumen:
    """Sube un documento (PDF u otro archivo) atado al ciclo."""
    contenido = await archivo.read()
    documento = DocumentosCicloUseCase(uow).subir(
        ciclo_id,
        contenido,
        nombre=archivo.filename,
        descripcion=descripcion,
    )
    return _resumen_documento(documento)


@router.get("/documentos/{document_hash}")
def descargar_documento(
    ciclo_id: int,
    document_hash: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> Response:
    """Descarga el contenido de un documento del ciclo."""
    documento = DocumentosCicloUseCase(uow).obtener(ciclo_id, document_hash)
    return Response(
        content=documento.contenido or b"",
        media_type=documento.mime or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{documento.nombre}"'},
    )


# --- Exportación Excel --------------------------------------------------------


@router.get("/exportar/{tipo}")
def exportar_excel(
    ciclo_id: int,
    tipo: str,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> Response:
    """Genera el Excel de una planilla del ciclo (por condición)."""
    contenido, nombre = ExportarDatasetExcelUseCase(uow).execute(ciclo_id, tipo)
    return Response(
        content=contenido,
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


# --- Cuotas y consumos --------------------------------------------------------


@router.get("/cuotas", response_model=list[CobranzaCuotaDetalle])
def cuotas_ciclo(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> list[CobranzaCuotaDetalle]:
    """Cuotas de equipos del ciclo."""
    return CuotasCicloUseCase(uow).execute(ciclo_id)


@router.get("/consumos/resumen", response_model=list[ConsumoCicloResumen])
def consumos_resumen(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> list[ConsumoCicloResumen]:
    """Consumos del ciclo consolidados por línea (tabla viva)."""
    return CicloConsumosUseCase(uow).resumen(ciclo_id)


@router.get("/consumos/detalle", response_model=list[ConsumoCicloDetalle])
def consumos_detalle(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> list[ConsumoCicloDetalle]:
    """Consumos del ciclo desglosados por línea, plan y concepto."""
    return CicloConsumosUseCase(uow).detalle(ciclo_id)
