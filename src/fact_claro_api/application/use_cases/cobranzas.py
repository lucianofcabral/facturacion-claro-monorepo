from fact_claro_api.domain.dto.consultas import CobranzaEstado
from fact_claro_api.domain.dto.create import CobranzaCreate
from fact_claro_api.domain.dto.edit import CobranzaEdit
from fact_claro_api.domain.entities import CobranzaEntity
from fact_claro_api.domain.exceptions import (
    CobranzaNoEncontradaError,
    CobranzaYaExisteError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


class CrearCobranzaUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, cobranza_nueva: CobranzaCreate) -> CobranzaEntity | None:
        with self.uow as uow:
            if uow.cobranzas.get_x_keys(cod_cobranza=cobranza_nueva.cod_cobranza):
                raise CobranzaYaExisteError(cobranza_nueva.cod_cobranza)
            uow.cobranzas.add(cobranza_nueva)
            uow.commit()
            return uow.cobranzas.get_x_keys(cod_cobranza=cobranza_nueva.cod_cobranza)


class EditarCobranzaUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, cobranza_edit: CobranzaEdit) -> CobranzaEntity | None:
        with self.uow as uow:
            if not uow.cobranzas.get_x_id(cobranza_edit.id):
                raise CobranzaNoEncontradaError(str(cobranza_edit.id))
            uow.cobranzas.update(cobranza_edit)
            uow.commit()
            return uow.cobranzas.get_x_id(cobranza_edit.id)


class EstadoCobranzasUseCase:
    """Resume el estado de todas las cobranzas para la UI de catálogos."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[CobranzaEstado]:
        with self.uow as uow:
            ciclos_cerrados = {
                cierre.ciclo.id for cierre in uow.cierres.get_cierres(vigente=True)
            }
            estados: list[CobranzaEstado] = []
            for cobranza in uow.cobranzas.get_all():
                lineas = uow.cobranzas.get_lineas(cobranza.cod_cobranza)
                cuotas = uow.cobranzas.get_cuotas_equipos(cobranza.cod_cobranza)
                tiene_pendientes = any(
                    cuota.ciclo.id not in ciclos_cerrados for cuota in cuotas
                )
                estados.append(
                    CobranzaEstado(
                        id=cobranza.id,
                        cod_cobranza=cobranza.cod_cobranza,
                        cobranza=cobranza.cobranza,
                        cant_lineas=len(lineas),
                        tiene_cuotas_pendientes=tiene_pendientes,
                    )
                )
            estados.sort(key=lambda e: e.id)
            return estados
