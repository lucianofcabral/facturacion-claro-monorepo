"""Use case de lectura de los importes de un ciclo (factura y asiento).

Los dos desgloses se derivan de los datasets del ciclo reutilizando los
mismos cálculos que los PDF (`GenerarAsientoPdfUseCase._calcular_valores` y
`GenerarFacturaPdfUseCase._calcular_valores`), así la pestaña "Importes" del
hub muestra exactamente los importes que imprimen los documentos.

Es una lectura pura: no exige cierre vigente, no escribe y no commitea.
"""

from dataclasses import dataclass

from fact_claro_api.application.use_cases.asiento import GenerarAsientoPdfUseCase
from fact_claro_api.application.use_cases.factura import GenerarFacturaPdfUseCase
from fact_claro_api.domain.dto.consultas import AsientoValores, FacturaValores
from fact_claro_api.domain.exceptions import EntidadNoEncontradaError
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


@dataclass(frozen=True)
class ImportesCiclo:
    """Los dos desgloses de importes de un ciclo.

    `factura` son los valores de la factura de Claro y `asiento` los del
    asiento contable del mismo ciclo (de donde sale su IVA no computable).
    """

    factura: FacturaValores
    asiento: AsientoValores


class ImportesCicloUseCase:
    """Importes de factura y asiento de un ciclo (lectura pura).

    Solo lee los datasets del ciclo: no requiere cierre vigente ni persiste
    nada. Un ciclo sin datos devuelve ambos desgloses en cero.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, ciclo_id: int) -> ImportesCiclo:
        with self.uow as uow:
            if uow.ciclos.get_x_id(ciclo_id) is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            asiento = GenerarAsientoPdfUseCase._calcular_valores(
                uow.datasets.get_asiento_valores(ciclo_id)
            )
            factura = GenerarFacturaPdfUseCase._calcular_valores(
                uow.datasets.get_factura_valores(ciclo_id), asiento.no_computable
            )
            return ImportesCiclo(factura=factura, asiento=asiento)
