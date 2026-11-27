from decimal import Decimal

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.consultas import EquipoCuotaDetalle, EquipoResumen
from fact_claro_api.domain.dto.create import (
    CuotaEquipoCreate,
    CuotaEquipoGuardarItemCreate,
    CuotaEquipoMontoCreate,
    EquipoCreate,
)
from fact_claro_api.domain.dto.edit import CuotaEquipoEdit, EquipoEdit
from fact_claro_api.domain.entities import CicloEntity, CuotaEquipoEntity, EquipoEntity
from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CuotaEquipoCicloCerradoError,
    CuotaEquipoCondicionInvalidaError,
    CuotaEquipoNoEncontradaError,
    CuotaEquipoRestanteNegativoError,
    CuotaEquipoSinCuotasNoPagadasError,
    CuotaEquipoYaExistenError,
    EquipoCondicionInvalidaError,
    EquipoIncompletoParaCuotasError,
    EquipoNoEncontradoError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

_CENTAVOS = Decimal("0.01")

# (campo del equipo, campo de la cuota) por concepto, en el mismo orden.
_CAMPOS_MONTO = (
    ("valor_equipo_neto", "monto_cuota_neto"),
    ("valor_equipo_impuestos", "monto_cuota_impuestos"),
    ("valor_equipo_bruto", "monto_cuota_bruto"),
)


def _centavos(valor: float | Decimal | None) -> int:
    """Monto en centavos enteros (sin el ruido del float)."""
    return int(
        (Decimal(str(valor)) * 100).to_integral_value(rounding="ROUND_HALF_UP")
        if valor is not None
        else Decimal(0)
    )


def _desde_centavos(centavos: int) -> Decimal:
    """Centavos enteros -> `Decimal` a 2 decimales."""
    return (Decimal(centavos) / 100).quantize(_CENTAVOS)


def _repartir_centavos(centavos: int, cant_cuotas: int) -> list[Decimal]:
    """Reparte `centavos` entre `cant_cuotas` montos, a 2 decimales (S4).

    El resto se ajusta a la primera cuota (`cuota_1 = total - (N-1)*base`), así
    la suma de las cuotas cuadra exacto con el total.
    """
    base, resto = divmod(centavos, cant_cuotas)
    return [
        _desde_centavos(base + resto if nro_cuota == 1 else base)
        for nro_cuota in range(1, cant_cuotas + 1)
    ]


def _montos_uniformes(
    valor: float | Decimal | None, cant_cuotas: int
) -> list[Decimal]:
    """Reparte `valor` en `cant_cuotas` montos, a 2 decimales (S4)."""
    return _repartir_centavos(_centavos(valor), cant_cuotas)


def _montos_uniformes_equipo(
    equipo_nuevo: EquipoCreate, cant_cuotas: int
) -> list[CuotaEquipoMontoCreate]:
    """Un monto por cuota combinando los tres conceptos, cada uno ajustado."""
    netos = _montos_uniformes(equipo_nuevo.valor_equipo_neto, cant_cuotas)
    impuestos = _montos_uniformes(equipo_nuevo.valor_equipo_impuestos, cant_cuotas)
    brutos = _montos_uniformes(equipo_nuevo.valor_equipo_bruto, cant_cuotas)
    return [
        CuotaEquipoMontoCreate(
            monto_cuota_neto=neto,
            monto_cuota_impuestos=impuesto,
            monto_cuota_bruto=bruto,
        )
        for neto, impuesto, bruto in zip(netos, impuestos, brutos, strict=True)
    ]


def _ciclos_de_cuotas(
    uow: UnitOfWorkPort, aniomes_primera_cuota: int, cant_cuotas: int
) -> list[CicloEntity]:
    """Resuelve los `cant_cuotas` ciclos consecutivos desde la primera cuota.

    Los aniomes se calculan con aritmética pura (`get_amhasta`) y se resuelven
    con un único lookup batch, no uno por cuota. Falla con un `ValueError`
    claro (mapeado a 422) si falta alguno, antes de persistir nada, y en el
    mismo orden que la resolución cuota por cuota (el primero que falta).
    """
    anio, mes = divmod(aniomes_primera_cuota, 100)
    aniomes_cuotas = [
        uow.ciclos.get_amhasta(anio=anio, mes=mes, n=i) for i in range(cant_cuotas)
    ]
    ciclos_por_keys = {
        (ciclo.anio, ciclo.mes): ciclo
        for ciclo in uow.ciclos.get_x_keys_batch(
            [divmod(aniomes_cuota, 100) for aniomes_cuota in aniomes_cuotas]
        )
    }
    ciclos: list[CicloEntity] = []
    for aniomes_cuota in aniomes_cuotas:
        ciclo = ciclos_por_keys.get(divmod(aniomes_cuota, 100))
        if ciclo is None:
            raise ValueError(f"No existe ciclo para aniomes_cuota={aniomes_cuota}")
        ciclos.append(ciclo)
    return ciclos


def _crear_cuotas(
    uow: UnitOfWorkPort,
    *,
    equipo: EquipoEntity,
    cobranza_id: int,
    condicion: CondicionEnum,
    ciclos: list[CicloEntity],
    montos: list[CuotaEquipoMontoCreate],
) -> None:
    """Persiste una cuota por ciclo y sincroniza los agregados del equipo.

    `montos` viene en el mismo orden que `ciclos`: la cuota `nro_cuota = i` usa
    `montos[i-1]` tal cual (los montos editados del alta no se recalculan).
    Opera sobre un `uow` ya abierto: la transacción la cierra quien llama, así
    el equipo y sus cuotas se confirman juntos.
    """
    for nro_cuota, (ciclo, monto) in enumerate(
        zip(ciclos, montos, strict=True), start=1
    ):
        uow.cuota_equipos.add(
            CuotaEquipoCreate(
                equipo_id=equipo.id,
                ciclo_id=ciclo.id,
                cobranza_id=cobranza_id,
                condicion=condicion,
                nro_cuota=nro_cuota,
                monto_cuota_neto=monto.monto_cuota_neto,
                monto_cuota_impuestos=monto.monto_cuota_impuestos,
                monto_cuota_bruto=monto.monto_cuota_bruto,
            )
        )
    uow.equipos.update(
        EquipoEdit(
            id=equipo.id,
            descripcion=equipo.descripcion,
            cant_cuotas=len(ciclos),
            aniomes_ultima_cuota=_aniomes(ciclos[-1]) if ciclos else None,
        )
    )


class NuevoEquipoUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self,
        equipo_nuevo: EquipoCreate,
    ) -> EquipoEntity:
        # Alta de un equipo. Las cuotas se generan en la MISMA transacción que
        # el equipo (S3): si el formulario manda las cuotas editadas (S6) se
        # usan esos montos tal cual y N = len(cuotas); si manda solo
        # `cant_cuotas`, N cuotas uniformes con el resto ajustado en la primera
        # (S4). Sin ninguno de los dos queda como antes: las cuotas se generan
        # después, en otro use case.
        with self.uow as uow:
            if equipo_nuevo.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
                raise EquipoCondicionInvalidaError(
                    condicion=equipo_nuevo.condicion.value
                )

            # Los ciclos se resuelven antes de escribir: si falta alguno no
            # queda ni el equipo creado.
            cuotas_editadas: list[CuotaEquipoMontoCreate] = equipo_nuevo.cuotas or []
            cant_cuotas = len(cuotas_editadas) or equipo_nuevo.cant_cuotas
            ciclos: list[CicloEntity] = []
            montos: list[CuotaEquipoMontoCreate] = []
            if cant_cuotas is not None and cant_cuotas >= 1:
                ciclos = _ciclos_de_cuotas(
                    uow, equipo_nuevo.aniomes_primera_cuota, cant_cuotas
                )
                montos = (
                    cuotas_editadas
                    if cuotas_editadas
                    else _montos_uniformes_equipo(equipo_nuevo, cant_cuotas)
                )

            eq_e: EquipoEntity = uow.equipos.add(equipo_nuevo)

            if ciclos:
                if eq_e.cobranza is None or eq_e.condicion is None:
                    raise EquipoIncompletoParaCuotasError(
                        eq_e.id, "falta cobranza o condición"
                    )
                _crear_cuotas(
                    uow,
                    equipo=eq_e,
                    cobranza_id=eq_e.cobranza.id,
                    condicion=eq_e.condicion,
                    ciclos=ciclos,
                    montos=montos,
                )
                eq_e = uow.equipos.get_x_id(eq_e.id) or eq_e

            uow.commit()
            return eq_e


class ListarEquiposUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[EquipoEntity]:
        with self.uow as uow:
            return uow.equipos.get_equipos()


class ListarEquiposResumenUseCase:
    """Equipos en formato resumen para la tabla de asociación de consumos.

    Trae el valor bruto del equipo y el monto bruto de su cuota del primer
    ciclo (nro_cuota=1), con filtros opcionales de búsqueda por línea,
    descripción y ciclo de primera cuota.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self,
        nro_linea_like: str | None = None,
        descripcion_like: str | None = None,
        aniomes_primera_cuota: int | None = None,
    ) -> list[EquipoResumen]:
        nro_linea_like = (nro_linea_like or "").strip() or None
        descripcion_like = (descripcion_like or "").strip() or None
        with self.uow as uow:
            return uow.equipos.get_equipos_resumen(
                nro_linea_like=nro_linea_like,
                descripcion_like=descripcion_like,
                aniomes_primera_cuota=aniomes_primera_cuota,
            )


class EditarEquipoUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, equipo_edit: EquipoEdit) -> EquipoEntity:
        with self.uow as uow:
            if equipo_edit.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
                raise EquipoCondicionInvalidaError(
                    condicion=equipo_edit.condicion.value
                )
            eq_e: EquipoEntity = uow.equipos.update(equipo_edit)
            uow.commit()
            return eq_e


class ListarCuotasEquipoUseCase:
    """Cuotas de un equipo con su estado de pago para el formulario.

    `pagada` es True cuando el ciclo de la cuota tiene un cierre vigente.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, equipo_id: int) -> list[EquipoCuotaDetalle]:
        with self.uow as uow:
            equipo = uow.equipos.get_x_id(equipo_id)
            if equipo is None:
                raise EquipoNoEncontradoError(equipo_id)
            return _detalles_cuotas(
                equipo=equipo,
                cuotas=uow.cuota_equipos.get_cuotas(equipo_id=equipo_id),
                ciclos_cerrados=_ciclos_cerrados(uow),
            )


class RecalcularCuotasEquipoUseCase:
    """S8: reparte el total del equipo entre las cuotas NO pagadas.

    Las pagadas (ciclo con cierre vigente) quedan intactas: el total a repartir
    por concepto es `total del equipo - suma de las pagadas`, en centavos. La
    primera no pagada -orden (ciclo, nro_cuota)- absorbe el resto, con la misma
    regla que el alta (S4). No se toca `nro_cuota`, `cant_cuotas` ni
    `aniomes_ultima_cuota`.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, equipo_id: int) -> list[EquipoCuotaDetalle]:
        with self.uow as uow:
            equipo = uow.equipos.get_x_id(equipo_id)
            if equipo is None:
                raise EquipoNoEncontradoError(equipo_id)

            ciclos_cerrados = _ciclos_cerrados(uow)
            cuotas = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
            pagadas = [c for c in cuotas if c.ciclo.id in ciclos_cerrados]
            no_pagadas = [c for c in cuotas if c.ciclo.id not in ciclos_cerrados]
            if not no_pagadas:
                raise CuotaEquipoSinCuotasNoPagadasError(equipo_id)
            no_pagadas.sort(key=lambda c: (_aniomes(c.ciclo), c.nro_cuota))

            # Restante por concepto, en centavos: total - pagadas. Se valida
            # todo antes de escribir: si algo no cierra no se toca ninguna cuota.
            restantes = {
                campo: _centavos(getattr(equipo, campo))
                - sum(_centavos(getattr(cuota, campo_cuota)) for cuota in pagadas)
                for campo, campo_cuota in _CAMPOS_MONTO
            }
            negativos = {
                campo: valor for campo, valor in restantes.items() if valor < 0
            }
            if negativos:
                raise CuotaEquipoRestanteNegativoError(
                    equipo_id,
                    ", ".join(
                        f"{campo}={_desde_centavos(valor)}"
                        for campo, valor in negativos.items()
                    ),
                )

            montos = {
                campo_cuota: _repartir_centavos(restantes[campo], len(no_pagadas))
                for campo, campo_cuota in _CAMPOS_MONTO
            }
            for indice, cuota in enumerate(no_pagadas):
                uow.cuota_equipos.update(
                    CuotaEquipoEdit(
                        equipo_id=equipo_id,
                        ciclo_id=cuota.ciclo.id,
                        nro_cuota=cuota.nro_cuota,
                        monto_cuota_neto=montos["monto_cuota_neto"][indice],
                        monto_cuota_impuestos=montos["monto_cuota_impuestos"][indice],
                        monto_cuota_bruto=montos["monto_cuota_bruto"][indice],
                    )
                )

            uow.commit()
            return _detalles_cuotas(
                equipo=equipo,
                cuotas=uow.cuota_equipos.get_cuotas(equipo_id=equipo_id),
                ciclos_cerrados=ciclos_cerrados,
            )


class GuardarCuotasEquipoUseCase:
    """S9: el "Guardar" del formulario reemplaza TODAS las cuotas no pagadas.

    Las pagadas (ciclo con cierre vigente) quedan intactas. Todo se valida
    antes de escribir y se persiste en una sola transacción: borrar las no
    pagadas, insertar la lista enviada con sus montos tal cual, renumerar
    todas (pagadas + nuevas) 1..N por orden de periodo y sincronizar los
    agregados del equipo.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self, equipo_id: int, cuotas: list[CuotaEquipoGuardarItemCreate]
    ) -> list[EquipoCuotaDetalle]:
        with self.uow as uow:
            equipo = uow.equipos.get_x_id(equipo_id)
            if equipo is None:
                raise EquipoNoEncontradoError(equipo_id)

            ciclos_cerrados = _ciclos_cerrados(uow)
            existentes = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)

            # --- Validación completa ANTES de escribir nada ---
            if any(
                monto < 0
                for item in cuotas
                for monto in (
                    item.monto_cuota_neto,
                    item.monto_cuota_impuestos,
                    item.monto_cuota_bruto,
                )
            ):
                raise ValueError("Los montos de la cuota no pueden ser negativos")

            nuevas: list[tuple[CicloEntity, CuotaEquipoGuardarItemCreate]] = []
            vistos: set[int] = set()
            # Un único lookup batch de ciclos: la validación por item de abajo
            # conserva el orden, los mensajes y los errores de antes.
            ciclos_por_id = {
                ciclo.id: ciclo
                for ciclo in uow.ciclos.get_x_ids([item.ciclo_id for item in cuotas])
            }
            for item in cuotas:
                if item.ciclo_id in vistos:
                    raise ValueError(
                        f"El ciclo id={item.ciclo_id} está repetido "
                        "en la lista de cuotas"
                    )
                vistos.add(item.ciclo_id)

                ciclo = ciclos_por_id.get(item.ciclo_id)
                if ciclo is None:
                    # Sólo se conoce el ciclo_id: sentinela documentado (mismo
                    # criterio que AgregarCuotaEquipoUseCase).
                    raise CicloNoEncontradoError(0, 0)
                # Una cuota pagada no se puede reemplazar: hay que reabrir el
                # ciclo primero (mismo criterio que CE-1/CE-2/CE-3).
                if item.ciclo_id in ciclos_cerrados:
                    raise CuotaEquipoCicloCerradoError(equipo_id, item.ciclo_id)
                nuevas.append((ciclo, item))

            if nuevas:
                if equipo.cobranza is None or equipo.condicion is None:
                    raise EquipoIncompletoParaCuotasError(
                        equipo_id, "falta cobranza o condición"
                    )
                if equipo.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
                    raise CuotaEquipoCondicionInvalidaError(
                        equipo_id=equipo_id, condicion=equipo.condicion.value
                    )

            # --- Escritura: reemplazo atómico de las no pagadas ---
            for cuota in existentes:
                if cuota.ciclo.id not in ciclos_cerrados:
                    uow.cuota_equipos.delete_x_id(equipo_id, cuota.ciclo.id)

            # `nro_cuota=0` es provisorio: la renumeración de abajo lo pisa en
            # la misma transacción y no colisiona, porque la PK de la cuota es
            # (equipo_id, ciclo_id, nro_cuota) y cada fila nueva tiene su ciclo.
            for _ciclo, item in nuevas:
                uow.cuota_equipos.add(
                    CuotaEquipoCreate(
                        equipo_id=equipo_id,
                        ciclo_id=item.ciclo_id,
                        cobranza_id=equipo.cobranza.id,
                        condicion=equipo.condicion,
                        nro_cuota=0,
                        monto_cuota_neto=item.monto_cuota_neto,
                        monto_cuota_impuestos=item.monto_cuota_impuestos,
                        monto_cuota_bruto=item.monto_cuota_bruto,
                    )
                )

            # Renumerar TODAS (pagadas + nuevas) 1..N por orden de periodo.
            todas = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
            for nro_cuota, cuota in enumerate(
                sorted(todas, key=lambda c: _aniomes(c.ciclo)), start=1
            ):
                if cuota.nro_cuota != nro_cuota:
                    uow.cuota_equipos.update(
                        CuotaEquipoEdit(
                            equipo_id=equipo_id,
                            ciclo_id=cuota.ciclo.id,
                            nro_cuota=nro_cuota,
                        )
                    )

            _sincronizar_agregados(uow, equipo_id)
            uow.commit()

            # `cant_cuotas` cambió: se relee el equipo además de las cuotas.
            equipo = uow.equipos.get_x_id(equipo_id)
            if equipo is None:  # pragma: no cover - _sincronizar_agregados
                raise EquipoNoEncontradoError(equipo_id)
            return _detalles_cuotas(
                equipo=equipo,
                cuotas=uow.cuota_equipos.get_cuotas(equipo_id=equipo_id),
                ciclos_cerrados=ciclos_cerrados,
            )


class CrearCuotasUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self,
        equipo_id: int,
        cant_cuotas: int,
        monto_cuota_bruto: float,
        monto_cuota_neto: float,
        monto_cuota_impuestos: float,
    ) -> EquipoEntity | None:

        with self.uow as uow:
            hay_cuotas = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
            if hay_cuotas:
                raise CuotaEquipoYaExistenError(equipo_id)

            equipo: EquipoEntity | None = uow.equipos.get_x_id(equipo_id)
            if not equipo:
                raise EquipoNoEncontradoError(equipo_id)

            if equipo.cobranza is None or equipo.condicion is None:
                raise EquipoIncompletoParaCuotasError(
                    equipo_id, "falta cobranza o condición"
                )

            if equipo.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
                raise CuotaEquipoCondicionInvalidaError(
                    equipo_id=equipo_id, condicion=equipo.condicion.value
                )

            # Crear las cuotas en los ciclos consecutivos desde la primera.
            ciclos = _ciclos_de_cuotas(uow, equipo.aniomes_primera_cuota, cant_cuotas)
            _crear_cuotas(
                uow,
                equipo=equipo,
                cobranza_id=equipo.cobranza.id,
                condicion=equipo.condicion,
                ciclos=ciclos,
                montos=[
                    CuotaEquipoMontoCreate(
                        monto_cuota_neto=monto_cuota_neto,
                        monto_cuota_impuestos=monto_cuota_impuestos,
                        monto_cuota_bruto=monto_cuota_bruto,
                    )
                    for _ in ciclos
                ],
            )
            uow.commit()
            return uow.equipos.get_x_id(equipo_id)


def _aniomes(ciclo: CicloEntity) -> int:
    """Normaliza el ciclo a AAAAMM (evita depender de `anio_mes` opcional)."""
    return ciclo.anio * 100 + ciclo.mes


def _ciclos_cerrados(uow: UnitOfWorkPort) -> set[int]:
    """Ids de los ciclos con cierre vigente (criterio único de `pagada`)."""
    return {cierre.ciclo.id for cierre in uow.cierres.get_cierres(vigente=True)}


def _detalles_cuotas(
    *,
    equipo: EquipoEntity,
    cuotas: list[CuotaEquipoEntity],
    ciclos_cerrados: set[int],
) -> list[EquipoCuotaDetalle]:
    """Detalle del formulario de cuotas, en orden (ciclo, nro_cuota)."""
    detalle = [
        EquipoCuotaDetalle(
            ciclo_id=cuota.ciclo.id,
            nro_cuota=cuota.nro_cuota,
            cant_cuotas=equipo.cant_cuotas,
            ciclo=cuota.ciclo.anio_mes or 0,
            neto=float(cuota.monto_cuota_neto),
            impuestos=float(cuota.monto_cuota_impuestos),
            bruto=float(cuota.monto_cuota_bruto),
            pagada=cuota.ciclo.id in ciclos_cerrados,
        )
        for cuota in cuotas
    ]
    detalle.sort(key=lambda c: (c.ciclo, c.nro_cuota))
    return detalle


def _sincronizar_agregados(uow: UnitOfWorkPort, equipo_id: int) -> None:
    """Recomputa `cant_cuotas` y `aniomes_ultima_cuota` desde las cuotas reales.

    Un equipo sin cuotas vuelve a los centinelas `None`/`None`, igual que un
    equipo recién dado de alta.
    """
    equipo = uow.equipos.get_x_id(equipo_id)
    if equipo is None:
        raise EquipoNoEncontradoError(equipo_id)
    cuotas = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
    cant_cuotas = len(cuotas) if cuotas else None
    aniomes_ultima_cuota = max(_aniomes(c.ciclo) for c in cuotas) if cuotas else None
    uow.equipos.update(
        EquipoEdit(
            id=equipo_id,
            descripcion=equipo.descripcion,
            cant_cuotas=cant_cuotas,
            aniomes_ultima_cuota=aniomes_ultima_cuota,
        )
    )


def _exigir_ciclo_abierto(uow: UnitOfWorkPort, ciclo_id: int, equipo_id: int) -> None:
    """Bloquea la modificación de cuotas de un ciclo con cierre vigente.

    Regla de negocio: solo se tocan cuotas sin cierre oficial; para corregir
    una pagada hay que reabrir el ciclo.
    """
    if uow.cierres.get_cierre_vigente(ciclo_id) is not None:
        raise CuotaEquipoCicloCerradoError(equipo_id, ciclo_id)


class EditarCuotaEquipoUseCase:
    """CE-1: actualiza los montos de una cuota sin mover su PK."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, cuota_edit: CuotaEquipoEdit) -> CuotaEquipoEntity:
        with self.uow as uow:
            actual = uow.cuota_equipos.get_x_id(
                cuota_edit.equipo_id, cuota_edit.ciclo_id
            )
            if actual is None:
                raise CuotaEquipoNoEncontradaError(
                    cuota_edit.equipo_id, cuota_edit.ciclo_id
                )
            _exigir_ciclo_abierto(uow, cuota_edit.ciclo_id, cuota_edit.equipo_id)
            # El nro_cuota persistido manda: el formulario de edición no lo toca.
            cuota_edit = cuota_edit.model_copy(update={"nro_cuota": actual.nro_cuota})
            resultado = uow.cuota_equipos.update(cuota_edit)
            _sincronizar_agregados(uow, cuota_edit.equipo_id)
            uow.commit()
            return resultado


class AgregarCuotaEquipoUseCase:
    """CE-2: agrega una cuota y mantiene `nro_cuota` contiguo 1..N.

    La condición y la cobranza se derivan del equipo (nunca de input del
    usuario); se rechaza explícitamente la condición ESE.
    """

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self,
        equipo_id: int,
        ciclo_id: int,
        monto_cuota_neto: float | Decimal,
        monto_cuota_impuestos: float | Decimal,
        monto_cuota_bruto: float | Decimal,
    ) -> CuotaEquipoEntity:
        montos = (monto_cuota_neto, monto_cuota_impuestos, monto_cuota_bruto)
        with self.uow as uow:
            equipo = uow.equipos.get_x_id(equipo_id)
            if equipo is None:
                raise EquipoNoEncontradoError(equipo_id)

            ciclo = uow.ciclos.get_x_id(ciclo_id)
            if ciclo is None:
                # Sólo se conoce el ciclo_id: sentinela documentado (mismo
                # criterio que sql_ciclo_repo.update).
                raise CicloNoEncontradoError(0, 0)

            _exigir_ciclo_abierto(uow, ciclo_id, equipo_id)

            if uow.cuota_equipos.exists(equipo_id, ciclo_id):
                raise CuotaEquipoYaExistenError(equipo_id)

            if any(monto < 0 for monto in montos):
                raise ValueError("Los montos de la cuota no pueden ser negativos")

            if equipo.cobranza is None or equipo.condicion is None:
                raise EquipoIncompletoParaCuotasError(
                    equipo_id, "falta cobranza o condición"
                )

            if equipo.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
                raise CuotaEquipoCondicionInvalidaError(
                    equipo_id=equipo_id, condicion=equipo.condicion.value
                )

            cuotas = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
            target = 1 + sum(
                1 for cuota in cuotas if _aniomes(cuota.ciclo) < _aniomes(ciclo)
            )
            # Renumerar DESCENDENTE para no colisionar el nro que se libera.
            for cuota in sorted(cuotas, key=lambda c: c.nro_cuota, reverse=True):
                if cuota.nro_cuota >= target:
                    uow.cuota_equipos.update(
                        CuotaEquipoEdit(
                            equipo_id=equipo_id,
                            ciclo_id=cuota.ciclo.id,
                            nro_cuota=cuota.nro_cuota + 1,
                        )
                    )

            resultado = uow.cuota_equipos.add(
                CuotaEquipoCreate(
                    equipo_id=equipo_id,
                    ciclo_id=ciclo_id,
                    cobranza_id=equipo.cobranza.id,
                    condicion=equipo.condicion,
                    nro_cuota=target,
                    monto_cuota_neto=monto_cuota_neto,
                    monto_cuota_impuestos=monto_cuota_impuestos,
                    monto_cuota_bruto=monto_cuota_bruto,
                )
            )
            _sincronizar_agregados(uow, equipo_id)
            uow.commit()
            return resultado


class EliminarCuotaEquipoUseCase:
    """CE-3: elimina la cuota de `(equipo_id, ciclo_id)` y renumera 1..N."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, equipo_id: int, ciclo_id: int) -> None:
        with self.uow as uow:
            cuota = uow.cuota_equipos.get_x_id(equipo_id, ciclo_id)
            if cuota is None:
                raise CuotaEquipoNoEncontradaError(equipo_id, ciclo_id)

            _exigir_ciclo_abierto(uow, ciclo_id, equipo_id)

            nro_eliminado = cuota.nro_cuota
            uow.cuota_equipos.delete_x_id(equipo_id, ciclo_id)

            restantes = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
            # Renumerar ASCENDENTE: cada hueco se cierra desde abajo.
            for restante in sorted(restantes, key=lambda c: c.nro_cuota):
                if restante.nro_cuota > nro_eliminado:
                    uow.cuota_equipos.update(
                        CuotaEquipoEdit(
                            equipo_id=equipo_id,
                            ciclo_id=restante.ciclo.id,
                            nro_cuota=restante.nro_cuota - 1,
                        )
                    )

            _sincronizar_agregados(uow, equipo_id)
            uow.commit()
