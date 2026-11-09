"""Use case de salud de datos: chequeos de completitud de los catálogos."""

from typing import Literal

from fact_claro_api.domain.dto.salud import ChequeoSalud
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


class SaludDatosUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[ChequeoSalud]:
        with self.uow as uow:
            return [
                self._chequeo(
                    nombre="Conceptos sin descripción",
                    count=uow.conceptos.contar_sin_descripcion(),
                    items=uow.conceptos.listar_sin_descripcion(),
                ),
                self._chequeo(
                    nombre="Conceptos sin tipo",
                    count=uow.conceptos.contar_sin_tipo(),
                    items=uow.conceptos.listar_sin_tipo(),
                ),
                self._chequeo(
                    nombre="Planes sin descripción",
                    count=uow.planes.contar_sin_descripcion(),
                    items=uow.planes.listar_sin_descripcion(),
                ),
                self._chequeo(
                    nombre="Líneas sin cobranza",
                    count=uow.lineas.contar_sin_cobranza(),
                    items=uow.lineas.listar_sin_cobranza(),
                ),
                self._chequeo(
                    nombre="Líneas sin condición",
                    count=uow.lineas.contar_sin_condicion(),
                    items=uow.lineas.listar_sin_condicion(),
                ),
                self._chequeo(
                    nombre="Equipos sin cobranza",
                    count=uow.equipos.contar_sin_cobranza(),
                    items=uow.equipos.listar_sin_cobranza(),
                ),
                self._chequeo(
                    nombre="Equipos sin condición",
                    count=uow.equipos.contar_sin_condicion(),
                    items=uow.equipos.listar_sin_condicion(),
                ),
            ]

    def _chequeo(self, nombre: str, count: int, items: list[str]) -> ChequeoSalud:
        return ChequeoSalud(
            nombre=nombre,
            count=count,
            estado=self._estado(count),
            items=items if count > 0 else [],
        )

    @staticmethod
    def _estado(count: int) -> Literal["ok", "alerta"]:
        return "alerta" if count > 0 else "ok"
