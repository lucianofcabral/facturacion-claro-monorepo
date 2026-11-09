from fact_claro_api.domain.dto.consultas import ConsumoCandidato, PaginaConsumos
from fact_claro_api.domain.dto.edit import ConsumoLineaEdit
from fact_claro_api.domain.exceptions import (
    ConsumoLineaNoEncontradoError,
    DomainError,
    EquipoNoEncontradoError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


class AsociarConsumoAEquipo:
    """Asocia un consumo a un equipo (o lo desasocia con equipo_id=None)."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, consumo_id: int, equipo_id: int | None) -> None:
        with self.uow as uow:
            consumo = uow.consumo_lineas.get_x_id(consumo_id)
            if consumo is None:
                raise ConsumoLineaNoEncontradoError(consumo_id)
            if equipo_id is not None:
                equipo = uow.equipos.get_x_id(equipo_id)
                if equipo is None:
                    raise EquipoNoEncontradoError(equipo_id)
                if equipo.linea.id != consumo.linea.id:
                    raise DomainError(
                        f"El equipo {equipo_id} no pertenece a la línea {consumo.linea.nro_linea} del consumo"
                    )
            uow.consumo_lineas.update(
                ConsumoLineaEdit(id=consumo_id, equipo_id=equipo_id)
            )
            uow.commit()


def _a_candidato(consumo) -> ConsumoCandidato:
    """Mapea una ConsumoLineaEntity a ConsumoCandidato plano."""
    ciclo = consumo.factura.ciclo
    return ConsumoCandidato(
        id=consumo.id,
        nro_linea=consumo.linea.nro_linea,
        concepto=(
            consumo.concepto.concepto or consumo.concepto.id_concepto
            if consumo.concepto
            else None
        ),
        monto_bruto=float(consumo.monto_bruto or 0.0),
        equipo_id=consumo.equipo_id,
        nro_serie=None,
        anio=ciclo.anio,
        mes=ciclo.mes,
    )


class ListarConsumosParaAsociar:
    """Lista consumos sin equipo asociado para la pantalla de asociación."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(
        self,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[ConsumoCandidato]:
        nro_linea_like = (nro_linea_like or "").strip() or None
        concepto_like = (concepto_like or "").strip() or None
        with self.uow as uow:
            consumos = uow.consumo_lineas.get_consumos(
                anio=anio,
                mes=mes,
                nro_linea_like=nro_linea_like,
                concepto_like=concepto_like,
                sin_equipo=True,
            )
            return [_a_candidato(c) for c in consumos]

    def execute_paginado(
        self,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        anio: int | None = None,
        mes: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginaConsumos:
        """Devuelve una página de consumos sin equipo + el total.

        Pagina en la base (LIMIT/OFFSET + COUNT) para no traer todo a memoria.
        """
        page = max(1, page)
        page_size = max(1, page_size)
        offset = (page - 1) * page_size
        nro_linea_like = (nro_linea_like or "").strip() or None
        concepto_like = (concepto_like or "").strip() or None
        with self.uow as uow:
            total = uow.consumo_lineas.contar_consumos(
                anio=anio,
                mes=mes,
                nro_linea_like=nro_linea_like,
                concepto_like=concepto_like,
                sin_equipo=True,
            )
            consumos = uow.consumo_lineas.get_consumos(
                anio=anio,
                mes=mes,
                nro_linea_like=nro_linea_like,
                concepto_like=concepto_like,
                sin_equipo=True,
                limit=page_size,
                offset=offset,
            )
            return PaginaConsumos(
                filas=[_a_candidato(c) for c in consumos], total=total
            )


class AsociarConsumosAEquipos:
    """Asocia varios consumos a un equipo en una sola transacción.

    Valida que el equipo exista y que cada consumo pertenezca a la misma
    línea que el equipo; si algún consumo no cumple, no asocia ninguno.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, consumo_ids: list[int], equipo_id: int) -> None:
        with self.uow as uow:
            equipo = uow.equipos.get_x_id(equipo_id)
            if equipo is None:
                raise EquipoNoEncontradoError(equipo_id)

            for consumo_id in consumo_ids:
                consumo = uow.consumo_lineas.get_x_id(consumo_id)
                if consumo is None:
                    raise ConsumoLineaNoEncontradoError(consumo_id)
                if equipo.linea.id != consumo.linea.id:
                    raise DomainError(
                        f"El consumo {consumo_id} pertenece a la línea "
                        f"{consumo.linea.nro_linea} y el equipo {equipo_id} "
                        f"a la línea {equipo.linea.nro_linea}: no se puede asociar"
                    )

            for consumo_id in consumo_ids:
                uow.consumo_lineas.update(
                    ConsumoLineaEdit(id=consumo_id, equipo_id=equipo_id)
                )
            uow.commit()
