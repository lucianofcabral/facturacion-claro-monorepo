"""Rutas de factura: generación del PDF de factura de un cierre."""

from fastapi import APIRouter, Depends, Response

from fact_claro_api.application.use_cases.factura import GenerarFacturaPdfUseCase
from fact_claro_api.domain.ports.uow import UnitOfWorkPort
from fact_claro_api.presentation.deps import get_uow
from fact_claro_api.presentation.security import get_current_user

router = APIRouter(prefix="/ciclos/{ciclo_id}/factura", tags=["facturas"])


@router.post("")
def generar_factura(
    ciclo_id: int,
    uow: UnitOfWorkPort = Depends(get_uow),
    _: object = Depends(get_current_user),
) -> Response:
    """Genera la factura PDF del cierre vigente y la devuelve como adjunto."""
    documento = GenerarFacturaPdfUseCase(uow).execute(ciclo_id)
    return Response(
        content=documento.contenido or b"",
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{documento.nombre}"'},
    )
