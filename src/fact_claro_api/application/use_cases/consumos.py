from fact_claro_api.domain.dto.consultas import (
    ConsumoCandidato,
    ConsumoCicloCobranza,
    ConsumoCicloDetalle,
    ConsumoCicloResumen,
    ConsumoLineaDetalle,
    ConsumoLineaResumen,
    PaginaConsumos,
)
from fact_claro_api.domain.dto.edit import ConsumoLineaEdit
from fact_claro_api.domain.exceptions import (
    ConsumoLineaNoEncontradoError,
    DomainError,
    EntidadNoEncontradaError,
    EquipoNoEncontradoError,
    LineaNoEncontradaError,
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
        id_concepto=consumo.concepto.id_concepto if consumo.concepto else None,
        concepto=(
            consumo.concepto.concepto or consumo.concepto.id_concepto
            if consumo.concepto
            else None
        ),
        monto_bruto=float(consumo.monto_bruto or 0.0),
        equipo_id=consumo.equipo_id,
        equipo_descripcion=consumo.equipo_descripcion,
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
        solo_equipo: bool = False,
    ) -> list[ConsumoCandidato]:
        nro_linea_like = (nro_linea_like or "").strip() or None
        concepto_like = (concepto_like or "").strip() or None
        with self.uow as uow:
            consumos = uow.consumo_lineas.get_consumos(
                anio=anio,
                mes=mes,
                nro_linea_like=nro_linea_like,
                concepto_like=concepto_like,
                sin_equipo=not solo_equipo,
                solo_equipo=solo_equipo,
            )
            return [_a_candidato(c) for c in consumos]

    def execute_paginado(
        self,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        anio: int | None = None,
        mes: int | None = None,
        solo_equipo: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginaConsumos:
        """Devuelve una página de consumos + el total.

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
                sin_equipo=not solo_equipo,
                solo_equipo=solo_equipo,
            )
            consumos = uow.consumo_lineas.get_consumos(
                anio=anio,
                mes=mes,
                nro_linea_like=nro_linea_like,
                concepto_like=concepto_like,
                sin_equipo=not solo_equipo,
                solo_equipo=solo_equipo,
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


class DesasociarConsumos:
    """Desasocia varios consumos (equipo_id=None) en una sola transacción.

    Valida que cada consumo exista antes de tocar ninguno; si alguno no
    existe, no desasocia ninguno (atómico).
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def execute(self, consumo_ids: list[int]) -> None:
        with self.uow as uow:
            for consumo_id in consumo_ids:
                if uow.consumo_lineas.get_x_id(consumo_id) is None:
                    raise ConsumoLineaNoEncontradoError(consumo_id)

            for consumo_id in consumo_ids:
                uow.consumo_lineas.update(
                    ConsumoLineaEdit(id=consumo_id, equipo_id=None)
                )
            uow.commit()


class LineaConsumosUseCase:
    """Consumos de una línea para la UI.

    `resumen` consolida por ciclo y plan; `detalle` desglosa por concepto y
    puede acotarse a un único ciclo.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def _consumos(self, uow: UnitOfWorkPort, nro_linea: str):
        if not uow.lineas.get_x_keys(nro_linea):
            raise LineaNoEncontradaError(nro_linea)
        return uow.consumo_lineas.get_consumos(nro_linea=nro_linea)

    def resumen(self, nro_linea: str) -> list[ConsumoLineaResumen]:
        """Consumo consolidado por ciclo y plan (sin desglose por concepto)."""
        with self.uow as uow:
            consumos = self._consumos(uow, nro_linea)
            agrupado: dict[tuple, dict] = {}
            for c in consumos:
                clave = (
                    c.factura.ciclo.anio_mes,
                    c.plan.id_plan if c.plan else None,
                    c.plan.descripcion if c.plan else None,
                )
                fila = agrupado.setdefault(
                    clave,
                    {
                        "ciclo": clave[0],
                        "id_plan": clave[1],
                        "plan": clave[2],
                        "neto": 0.0,
                        "impuestos": 0.0,
                        "bruto": 0.0,
                    },
                )
                fila["neto"] += float(c.monto_neto or 0.0)
                fila["impuestos"] += float(c.monto_impuestos or 0.0)
                fila["bruto"] += float(c.monto_bruto or 0.0)
            resultado = [
                ConsumoLineaResumen(
                    ciclo=f["ciclo"],
                    id_plan=f["id_plan"],
                    plan=f["plan"],
                    neto=round(f["neto"], 2),
                    impuestos=round(f["impuestos"], 2),
                    bruto=round(f["bruto"], 2),
                )
                for f in agrupado.values()
            ]
            resultado.sort(key=lambda r: (r.ciclo, r.id_plan or ""))
            return resultado

    def detalle(
        self, nro_linea: str, ciclo_id: int | None = None
    ) -> list[ConsumoLineaDetalle]:
        """Consumo desglosado por concepto; `ciclo_id` acota a un ciclo."""
        with self.uow as uow:
            consumos = self._consumos(uow, nro_linea)
            if ciclo_id is not None:
                consumos = [c for c in consumos if c.factura.ciclo.id == ciclo_id]
            agrupado: dict[tuple, dict] = {}
            for c in consumos:
                clave = (
                    c.factura.ciclo.anio_mes,
                    c.plan.id_plan if c.plan else None,
                    c.plan.descripcion if c.plan else None,
                    c.concepto.id_concepto,
                    c.concepto.concepto,
                )
                fila = agrupado.setdefault(
                    clave,
                    {
                        "ciclo": clave[0],
                        "id_plan": clave[1],
                        "plan": clave[2],
                        "id_concepto": clave[3],
                        "concepto": clave[4],
                        "neto": 0.0,
                        "impuestos": 0.0,
                        "bruto": 0.0,
                    },
                )
                fila["neto"] += float(c.monto_neto or 0.0)
                fila["impuestos"] += float(c.monto_impuestos or 0.0)
                fila["bruto"] += float(c.monto_bruto or 0.0)
            resultado = [
                ConsumoLineaDetalle(
                    ciclo=f["ciclo"],
                    id_plan=f["id_plan"],
                    plan=f["plan"],
                    id_concepto=f["id_concepto"],
                    concepto=f["concepto"],
                    neto=round(f["neto"], 2),
                    impuestos=round(f["impuestos"], 2),
                    bruto=round(f["bruto"], 2),
                )
                for f in agrupado.values()
            ]
            resultado.sort(key=lambda r: (r.ciclo, r.id_plan or "", r.id_concepto))
            return resultado


class CicloConsumosUseCase:
    """Consumos de un ciclo (tabla viva) para la UI del hub.

    `resumen` consolida por línea; `detalle` desglosa por línea, plan y
    concepto. Ambos recorren los consumos del ciclo (vía anio/mes).
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow = uow

    def _consumos(self, uow: UnitOfWorkPort, ciclo_id: int):
        ciclo = uow.ciclos.get_x_id(ciclo_id)
        if ciclo is None:
            raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
        return uow.consumo_lineas.get_consumos(anio=ciclo.anio, mes=ciclo.mes)

    def resumen(self, ciclo_id: int) -> list[ConsumoCicloResumen]:
        """Consumo del ciclo consolidado por línea."""
        with self.uow as uow:
            consumos = self._consumos(uow, ciclo_id)
            agrupado: dict[str, dict] = {}
            for c in consumos:
                linea = c.linea
                fila = agrupado.setdefault(
                    linea.nro_linea,
                    {
                        "nro_linea": linea.nro_linea,
                        "cod_cobranza": (
                            linea.cobranza.cod_cobranza if linea.cobranza else None
                        ),
                        "cobranza": linea.cobranza.cobranza if linea.cobranza else None,
                        "condicion": linea.condicion.value if linea.condicion else None,
                        "propietario": linea.propietario,
                        "usuario": linea.usuario,
                        "neto": 0.0,
                        "impuestos": 0.0,
                        "bruto": 0.0,
                    },
                )
                fila["neto"] += float(c.monto_neto or 0.0)
                fila["impuestos"] += float(c.monto_impuestos or 0.0)
                fila["bruto"] += float(c.monto_bruto or 0.0)
            resultado = [
                ConsumoCicloResumen(
                    nro_linea=f["nro_linea"],
                    cod_cobranza=f["cod_cobranza"],
                    cobranza=f["cobranza"],
                    condicion=f["condicion"],
                    propietario=f["propietario"],
                    usuario=f["usuario"],
                    neto=round(f["neto"], 2),
                    impuestos=round(f["impuestos"], 2),
                    bruto=round(f["bruto"], 2),
                )
                for f in agrupado.values()
            ]
            resultado.sort(key=lambda r: r.nro_linea)
            return resultado

    def por_cobranza(self, ciclo_id: int) -> list[ConsumoCicloCobranza]:
        """Consumo del ciclo consolidado por cobranza (una fila por cobranza).

        Agrega, sin filtrar por condición, las mismas métricas que el listado
        de productores: líneas, equipos con cuotas, y los importes de consumos
        (solo los que van al cobrador, ``equipo_id IS NULL``) y de cuotas por
        separado. Las líneas sin cobranza se agrupan bajo ``cod_cobranza="—"``.
        """
        with self.uow as uow:
            ciclo = uow.ciclos.get_x_id(ciclo_id)
            if ciclo is None:
                raise EntidadNoEncontradaError(f"No existe el ciclo {ciclo_id}")
            consumos = uow.consumo_lineas.get_consumos(
                anio=ciclo.anio, mes=ciclo.mes, sin_equipo=True
            )
            cuotas = uow.cuota_equipos.get_cuotas(anio=ciclo.anio, mes=ciclo.mes)

            agrupado: dict[tuple[str, str | None], dict] = {}

            def fila(cobranza) -> dict:
                cod = cobranza.cod_cobranza if cobranza else "—"
                nombre = cobranza.cobranza if cobranza else None
                return agrupado.setdefault(
                    (cod, nombre),
                    {
                        "cod_cobranza": cod,
                        "cobranza": nombre,
                        "lineas": set(),
                        "equipos": set(),
                        "consumos_neto": 0.0,
                        "consumos_impuestos": 0.0,
                        "consumos_bruto": 0.0,
                        "cuotas_neto": 0.0,
                        "cuotas_impuestos": 0.0,
                        "cuotas_bruto": 0.0,
                    },
                )

            for c in consumos:
                f = fila(c.linea.cobranza)
                f["lineas"].add(c.linea.nro_linea)
                f["consumos_neto"] += float(c.monto_neto or 0.0)
                f["consumos_impuestos"] += float(c.monto_impuestos or 0.0)
                f["consumos_bruto"] += float(c.monto_bruto or 0.0)

            for cuota in cuotas:
                f = fila(cuota.equipo.cobranza)
                if cuota.equipo.linea is not None:
                    f["lineas"].add(cuota.equipo.linea.nro_linea)
                f["equipos"].add(cuota.equipo.id)
                f["cuotas_neto"] += float(cuota.monto_cuota_neto or 0.0)
                f["cuotas_impuestos"] += float(cuota.monto_cuota_impuestos or 0.0)
                f["cuotas_bruto"] += float(cuota.monto_cuota_bruto or 0.0)

            resultado = [
                ConsumoCicloCobranza(
                    cod_cobranza=f["cod_cobranza"],
                    cobranza=f["cobranza"],
                    lineas=len(f["lineas"]),
                    equipos=len(f["equipos"]),
                    consumos_neto=round(f["consumos_neto"], 2),
                    consumos_impuestos=round(f["consumos_impuestos"], 2),
                    consumos_bruto=round(f["consumos_bruto"], 2),
                    cuotas_neto=round(f["cuotas_neto"], 2),
                    cuotas_impuestos=round(f["cuotas_impuestos"], 2),
                    cuotas_bruto=round(f["cuotas_bruto"], 2),
                )
                for f in agrupado.values()
            ]
            resultado.sort(key=lambda r: r.cod_cobranza)
            return resultado

    def detalle(self, ciclo_id: int) -> list[ConsumoCicloDetalle]:
        """Consumo del ciclo desglosado por línea, plan y concepto."""
        with self.uow as uow:
            consumos = self._consumos(uow, ciclo_id)
            agrupado: dict[tuple, dict] = {}
            for c in consumos:
                linea = c.linea
                clave = (
                    linea.nro_linea,
                    c.plan.id_plan if c.plan else None,
                    c.plan.descripcion if c.plan else None,
                    c.concepto.id_concepto,
                    c.concepto.concepto,
                )
                fila = agrupado.setdefault(
                    clave,
                    {
                        "nro_linea": linea.nro_linea,
                        "id_plan": clave[1],
                        "plan": clave[2],
                        "id_concepto": clave[3],
                        "concepto": clave[4],
                        "neto": 0.0,
                        "impuestos": 0.0,
                        "bruto": 0.0,
                    },
                )
                fila["neto"] += float(c.monto_neto or 0.0)
                fila["impuestos"] += float(c.monto_impuestos or 0.0)
                fila["bruto"] += float(c.monto_bruto or 0.0)
            resultado = [
                ConsumoCicloDetalle(
                    nro_linea=f["nro_linea"],
                    id_plan=f["id_plan"],
                    plan=f["plan"],
                    id_concepto=f["id_concepto"],
                    concepto=f["concepto"],
                    neto=round(f["neto"], 2),
                    impuestos=round(f["impuestos"], 2),
                    bruto=round(f["bruto"], 2),
                )
                for f in agrupado.values()
            ]
            resultado.sort(key=lambda r: (r.nro_linea, r.id_plan or "", r.id_concepto))
            return resultado
