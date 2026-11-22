from decimal import Decimal

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.consultas import EquipoCuotaDetalle
from fact_claro_api.domain.dto.create import CuotaEquipoCreate, EquipoCreate
from fact_claro_api.domain.dto.edit import CuotaEquipoEdit, EquipoEdit
from fact_claro_api.domain.entities import CicloEntity, CuotaEquipoEntity, EquipoEntity
from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CuotaEquipoCicloCerradoError,
    CuotaEquipoCondicionInvalidaError,
    CuotaEquipoNoEncontradaError,
    CuotaEquipoYaExistenError,
    EquipoCondicionInvalidaError,
    EquipoIncompletoParaCuotasError,
    EquipoNoEncontradoError,
    EquipoValorNoDivisibleError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

_CENTAVOS = Decimal("0.01")


def _centavos(valor: float | Decimal | None) -> int:
    """Monto en centavos enteros (sin el ruido del float)."""
    return int(
        (Decimal(str(valor)) * 100).to_integral_value(rounding="ROUND_HALF_UP")
        if valor is not None
        else Decimal(0)
    )


def _monto_uniforme(valor: float | Decimal | None, cant_cuotas: int) -> Decimal:
    """Parte un valor en `cant_cuotas` cuotas iguales, a 2 decimales."""
    bruto = Decimal(str(valor)) if valor is not None else Decimal(0)
    return (bruto / cant_cuotas).quantize(_CENTAVOS)


def _exigir_division_exacta(
    valor: float | Decimal | None, cant_cuotas: int, concepto: str
) -> None:
    """S4: el total en centavos tiene que dividir exacto por la cantidad."""
    if _centavos(valor) % cant_cuotas != 0:
        raise EquipoValorNoDivisibleError(concepto, cant_cuotas)


def _ciclos_de_cuotas(
    uow: UnitOfWorkPort, aniomes_primera_cuota: int, cant_cuotas: int
) -> list[CicloEntity]:
    """Resuelve los `cant_cuotas` ciclos consecutivos desde la primera cuota.

    Falla con un `ValueError` claro (mapeado a 422) si falta alguno, antes de
    persistir nada.
    """
    anio, mes = divmod(aniomes_primera_cuota, 100)
    ciclos: list[CicloEntity] = []
    for i in range(cant_cuotas):
        aniomes_cuota = uow.ciclos.get_amhasta(anio=anio, mes=mes, n=i)
        anio_cuota, mes_cuota = divmod(aniomes_cuota, 100)
        ciclo = uow.ciclos.get_x_keys(anio=anio_cuota, mes=mes_cuota)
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
    monto_cuota_neto: float | Decimal,
    monto_cuota_impuestos: float | Decimal,
    monto_cuota_bruto: float | Decimal,
) -> None:
    """Persiste una cuota por ciclo y sincroniza los agregados del equipo.

    Opera sobre un `uow` ya abierto: la transacción la cierra quien llama, así
    el equipo y sus cuotas se confirman juntos.
    """
    for nro_cuota, ciclo in enumerate(ciclos, start=1):
        uow.cuota_equipos.add(
            CuotaEquipoCreate(
                equipo_id=equipo.id,
                ciclo_id=ciclo.id,
                cobranza_id=cobranza_id,
                condicion=condicion,
                nro_cuota=nro_cuota,
                monto_cuota_neto=monto_cuota_neto,
                monto_cuota_impuestos=monto_cuota_impuestos,
                monto_cuota_bruto=monto_cuota_bruto,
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
        # Alta de un equipo. Si llega `cant_cuotas`, se generan N cuotas
        # uniformes en la MISMA transacción que el equipo (S3); si no, queda
        # como antes: solo linea_id + aniomes_primera_cuota y las cuotas se
        # generan después.
        cant_cuotas = equipo_nuevo.cant_cuotas
        with self.uow as uow:
            if equipo_nuevo.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES:
                raise EquipoCondicionInvalidaError(
                    condicion=equipo_nuevo.condicion.value
                )

            # Se valida todo antes de escribir: sin ciclo o sin división
            # exacta no queda ni el equipo creado (S4).
            ciclos: list[CicloEntity] = []
            if cant_cuotas is not None and cant_cuotas >= 1:
                _exigir_division_exacta(
                    equipo_nuevo.valor_equipo_neto, cant_cuotas, "neto"
                )
                _exigir_division_exacta(
                    equipo_nuevo.valor_equipo_impuestos, cant_cuotas, "impuestos"
                )
                _exigir_division_exacta(
                    equipo_nuevo.valor_equipo_bruto, cant_cuotas, "bruto"
                )
                ciclos = _ciclos_de_cuotas(
                    uow, equipo_nuevo.aniomes_primera_cuota, cant_cuotas
                )

            eq_e: EquipoEntity = uow.equipos.add(equipo_nuevo)

            if ciclos and cant_cuotas is not None:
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
                    monto_cuota_neto=_monto_uniforme(
                        equipo_nuevo.valor_equipo_neto, cant_cuotas
                    ),
                    monto_cuota_impuestos=_monto_uniforme(
                        equipo_nuevo.valor_equipo_impuestos, cant_cuotas
                    ),
                    monto_cuota_bruto=_monto_uniforme(
                        equipo_nuevo.valor_equipo_bruto, cant_cuotas
                    ),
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
            if uow.equipos.get_x_id(equipo_id) is None:
                raise EquipoNoEncontradoError(equipo_id)
            ciclos_cerrados = {
                cierre.ciclo.id for cierre in uow.cierres.get_cierres(vigente=True)
            }
            cuotas = uow.cuota_equipos.get_cuotas(equipo_id=equipo_id)
            detalle = [
                EquipoCuotaDetalle(
                    ciclo_id=cuota.ciclo.id,
                    nro_cuota=cuota.nro_cuota,
                    cant_cuotas=cuota.equipo.cant_cuotas,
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
                monto_cuota_neto=monto_cuota_neto,
                monto_cuota_impuestos=monto_cuota_impuestos,
                monto_cuota_bruto=monto_cuota_bruto,
            )
            uow.commit()
            return uow.equipos.get_x_id(equipo_id)


def _aniomes(ciclo: CicloEntity) -> int:
    """Normaliza el ciclo a AAAAMM (evita depender de `anio_mes` opcional)."""
    return ciclo.anio * 100 + ciclo.mes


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
