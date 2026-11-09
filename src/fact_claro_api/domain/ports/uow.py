from typing import Protocol

from fact_claro_api.domain.ports.repositories import (
    CargoCicloRepoPort,
    CicloRepoPort,
    CierreRepoPort,
    CobranzaRepoPort,
    ConceptoRepoPort,
    ConsumoRepoPort,
    CuotaEquipoRepoPort,
    DatasetRepoPort,
    DocumentoRepoPort,
    EquipoRepoPort,
    FacturaRepoPort,
    LineaRepoPort,
    PlanillaRepoPort,
    PlanRepoPort,
    UsuarioRepoPort,
)


class UnitOfWorkPort(Protocol):
    cargo_ciclos: CargoCicloRepoPort
    ciclos: CicloRepoPort
    cierres: CierreRepoPort
    cobranzas: CobranzaRepoPort
    conceptos: ConceptoRepoPort
    consumo_lineas: ConsumoRepoPort
    cuota_equipos: CuotaEquipoRepoPort
    datasets: DatasetRepoPort
    documentos: DocumentoRepoPort
    equipos: EquipoRepoPort
    facturas: FacturaRepoPort
    lineas: LineaRepoPort
    planes: PlanRepoPort
    planillas: PlanillaRepoPort
    usuarios: UsuarioRepoPort

    def __enter__(self) -> UnitOfWorkPort: ...

    def __exit__(self, *args) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
