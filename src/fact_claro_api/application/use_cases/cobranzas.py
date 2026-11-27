from fact_claro_api.domain.dto.consultas import (
    CobranzaCuotaDetalle,
    CobranzaEstado,
    CobranzaLineaDetalle,
    EquipoDetalle,
)
from fact_claro_api.domain.dto.create import CobranzaCreate
from fact_claro_api.domain.dto.edit import CobranzaEdit
from fact_claro_api.domain.entities import CobranzaEntity
from fact_claro_api.domain.exceptions import (
    CobranzaNoEncontradaError,
    CobranzaYaExisteError,
    EntidadNoEncontradaError,
    LineaNoEncontradaError,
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
            ciclos_cerrados = sorted(
                {cierre.ciclo.id for cierre in uow.cierres.get_cierres(vigente=True)}
            )
            cobranzas = uow.cobranzas.get_all()
            codigos = [cobranza.cod_cobranza for cobranza in cobranzas]
            # Dos consultas en total (una por conteo), no dos por cobranza.
            lineas = uow.cobranzas.contar_lineas_por_cobranza(codigos)
            pendientes = uow.cobranzas.contar_cuotas_pendientes_por_cobranza(
                codigos, ciclos_cerrados
            )
            estados: list[CobranzaEstado] = []
            for cobranza in cobranzas:
                estados.append(
                    CobranzaEstado(
                        id=cobranza.id,
                        cod_cobranza=cobranza.cod_cobranza,
                        cobranza=cobranza.cobranza,
                        cant_lineas=lineas.get(cobranza.cod_cobranza, 0),
                        tiene_cuotas_pendientes=(
                            pendientes.get(cobranza.cod_cobranza, 0) > 0
                        ),
                    )
                )
            estados.sort(key=lambda e: e.id)
            return estados


class CobranzaDetalleUseCase:
    """Detalle de una cobranza para la UI: líneas (consumo por ciclo), equipos y cuotas."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def _exigir_cobranza(self, uow: UnitOfWorkPort, cod_cobranza: str) -> None:
        if not uow.cobranzas.get_x_keys(cod_cobranza):
            raise CobranzaNoEncontradaError(cod_cobranza)

    def lineas(self, cod_cobranza: str, ciclo_id: int) -> list[CobranzaLineaDetalle]:
        """Líneas de la cobranza con consumo en el ciclo, y su suma de montos."""
        with self.uow as uow:
            self._exigir_cobranza(uow, cod_cobranza)
            ciclo = uow.ciclos.get_x_id(ciclo_id)
            if ciclo is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            consumos = uow.ciclos.get_consumos(
                ciclo.anio, ciclo.mes, cod_cobranza=cod_cobranza
            )
            acumulado: dict[str, dict] = {}
            for consumo in consumos:
                linea = consumo.linea
                fila = acumulado.setdefault(
                    linea.nro_linea,
                    {
                        "nro_linea": linea.nro_linea,
                        "condicion": linea.condicion.value if linea.condicion else None,
                        "propietario": linea.propietario,
                        "usuario": linea.usuario,
                        "ciclo": ciclo.anio_mes,
                        "neto": 0.0,
                        "impuestos": 0.0,
                        "bruto": 0.0,
                    },
                )
                fila["neto"] += float(consumo.monto_neto or 0.0)
                fila["impuestos"] += float(consumo.monto_impuestos or 0.0)
                fila["bruto"] += float(consumo.monto_bruto or 0.0)
            detalle = [
                CobranzaLineaDetalle(
                    nro_linea=f["nro_linea"],
                    condicion=f["condicion"],
                    propietario=f["propietario"],
                    usuario=f["usuario"],
                    ciclo=f["ciclo"],
                    neto=round(f["neto"], 2),
                    impuestos=round(f["impuestos"], 2),
                    bruto=round(f["bruto"], 2),
                )
                for f in acumulado.values()
            ]
            detalle.sort(key=lambda d: d.nro_linea)
            return detalle

    @staticmethod
    def _mapear_equipo(equipo) -> EquipoDetalle:
        return EquipoDetalle(
            equipo_id=equipo.id,
            nro_linea=equipo.linea.nro_linea,
            descripcion=equipo.descripcion,
            condicion=equipo.condicion.value if equipo.condicion else None,
            cant_cuotas=equipo.cant_cuotas,
            primera_cuota=equipo.aniomes_primera_cuota,
            valor_bruto=(
                float(equipo.valor_equipo_bruto)
                if equipo.valor_equipo_bruto is not None
                else None
            ),
        )

    def equipos(self, cod_cobranza: str) -> list[EquipoDetalle]:
        """Equipos de la cobranza (sin nro_serie)."""
        with self.uow as uow:
            self._exigir_cobranza(uow, cod_cobranza)
            return [
                self._mapear_equipo(equipo)
                for equipo in uow.cobranzas.get_equipos(cod_cobranza)
            ]

    def equipos_por_linea(self, nro_linea: str) -> list[EquipoDetalle]:
        """Equipos de una línea (sin nro_serie)."""
        with self.uow as uow:
            if not uow.lineas.get_x_keys(nro_linea):
                raise LineaNoEncontradaError(nro_linea)
            return [
                self._mapear_equipo(equipo)
                for equipo in uow.equipos.get_equipos(nro_linea=nro_linea)
            ]

    def cuotas(self, cod_cobranza: str) -> list[CobranzaCuotaDetalle]:
        """Cuotas de equipos de la cobranza."""
        with self.uow as uow:
            self._exigir_cobranza(uow, cod_cobranza)
            return [
                CobranzaCuotaDetalle(
                    nro_cuota=cuota.nro_cuota,
                    cant_cuotas=cuota.equipo.cant_cuotas,
                    ciclo=cuota.ciclo.anio_mes,
                    descripcion=cuota.equipo.descripcion,
                    nro_linea=cuota.equipo.linea.nro_linea,
                    condicion=cuota.condicion.value if cuota.condicion else None,
                    bruto=float(cuota.monto_cuota_bruto),
                    equipo_id=cuota.equipo.id,
                )
                for cuota in uow.cobranzas.get_cuotas_equipos(cod_cobranza)
            ]


class CuotasCicloUseCase:
    """Cuotas de equipos de un ciclo para la UI del hub."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, ciclo_id: int) -> list[CobranzaCuotaDetalle]:
        """Cuotas de todos los equipos del ciclo, ordenadas por línea y cuota."""
        with self.uow as uow:
            ciclo = uow.ciclos.get_x_id(ciclo_id)
            if ciclo is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            cuotas = uow.cuota_equipos.get_cuotas(anio=ciclo.anio, mes=ciclo.mes)
            detalle = [
                CobranzaCuotaDetalle(
                    nro_cuota=cuota.nro_cuota,
                    cant_cuotas=cuota.equipo.cant_cuotas,
                    ciclo=cuota.ciclo.anio_mes,
                    descripcion=cuota.equipo.descripcion,
                    nro_linea=cuota.equipo.linea.nro_linea,
                    condicion=cuota.condicion.value if cuota.condicion else None,
                    bruto=float(cuota.monto_cuota_bruto),
                    equipo_id=cuota.equipo.id,
                )
                for cuota in cuotas
            ]
            detalle.sort(key=lambda d: (d.nro_linea, d.nro_cuota))
            return detalle
