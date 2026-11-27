from decimal import Decimal

from fact_claro_api.application.use_cases.factura import GenerarFacturaPdfUseCase
from fact_claro_api.domain.dto.consultas import CicloCard, CicloConCierre
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


class ListarCiclosConCierreActivo:
    """Lista los ciclos con cierre activo para la UI de la card."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[CicloConCierre]:
        with self.uow as uow:
            cierres = uow.cierres.get_cierres(vigente=True)
            ciclos = [
                CicloConCierre(
                    id=cierre.ciclo.id,
                    anio=cierre.ciclo.anio,
                    mes=cierre.ciclo.mes,
                    anio_mes=cierre.ciclo.anio_mes,
                    nombre_largo=cierre.ciclo.nombre_largo,
                    fecha_inicio=cierre.ciclo.fecha_inicio,
                    fecha_fin=cierre.ciclo.fecha_fin,
                    fecha_cierre=cierre.fecha_cierre,
                )
                for cierre in cierres
            ]
            ciclos.sort(key=lambda c: c.anio_mes, reverse=True)
            return ciclos


class ListarCiclosConTotalesUseCase:
    """Lista paginada de todos los ciclos con métricas de la factura.

    Para cada ciclo de la página devuelve la cantidad de documentos
    subidos, de líneas distintas con consumo y de cuotas de equipos, más
    los importes de IVA 27/21/10,5% y el total final de la factura. El
    total se calcula con la misma derivación que el PDF (reutiliza
    `GenerarFacturaPdfUseCase._calcular_valores`, por lo que el importe
    coincide con el del PDF).
    """

    def __init__(self, uow: UnitOfWorkPort, pagina: int = 1, por_pagina: int = 12):
        self.uow: UnitOfWorkPort = uow
        self.pagina = max(pagina, 1)
        self.por_pagina = max(por_pagina, 1)

    def execute(self) -> tuple[int, list[CicloCard]]:
        offset = (self.pagina - 1) * self.por_pagina
        with self.uow as uow:
            total, ciclos = uow.ciclos.listar_todos(offset, self.por_pagina)
            ids = [c.id for c in ciclos]
            lineas = uow.ciclos.contar_lineas(ids)
            documentos = uow.ciclos.contar_documentos(ids)
            cuotas = uow.ciclos.contar_cuotas(ids)
            # Cierres vigentes y valores de factura de toda la página en una
            # sola consulta cada uno (antes era una por ciclo).
            cierres = uow.cierres.get_cierres_vigentes(ids)
            valores_factura = uow.datasets.get_factura_valores_batch(ids)
            tarjetas = []
            for ciclo in ciclos:
                cierre = cierres.get(ciclo.id)
                valores = GenerarFacturaPdfUseCase._calcular_valores(
                    valores_factura.get(ciclo.id, {}), Decimal("0.00")
                )
                tarjetas.append(
                    CicloCard(
                        id=ciclo.id,
                        anio=ciclo.anio,
                        mes=ciclo.mes,
                        anio_mes=ciclo.anio_mes,
                        nombre_largo=ciclo.nombre_largo,
                        fecha_cierre=cierre.fecha_cierre if cierre else None,
                        cant_documentos=documentos.get(ciclo.id, 0),
                        cant_lineas=lineas.get(ciclo.id, 0),
                        cant_cuotas=cuotas.get(ciclo.id, 0),
                        iva27=valores.iva27,
                        iva21=valores.iva21,
                        iva10_5=valores.iva10_5,
                        total_factura=valores.total_final,
                    )
                )
            return total, tarjetas
