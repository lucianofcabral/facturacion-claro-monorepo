"""Use case: importa el CSV de un ciclo (gzip, latin-1) en una única transacción.

La identidad del ciclo sale de las fechas del propio CSV (INICIO_CICLO ->
anio/mes). Si el ciclo no existe, se crea automaticamente. Si el ciclo ya
 tiene consumos o cargos:

- User comun: se rechaza con CicloTieneDatosError.
- Admin (con forzar_reemplazo=True): se borran facturas, consumos y cargos del
  ciclo y se reimporta desde el archivo. El ciclo, sus cierres, datasets y
  cuotas/equipos se conservan.

El commit es unico y explicito al final; cualquier error revierte todo
(el __exit__ del UoW solo hace rollback).
"""

import logging
from dataclasses import dataclass
from datetime import date

from fact_claro_api.application.importadores.importer_csv import CsvRecord, parse_csv
from fact_claro_api.domain.dto.create import (
    CargoCicloCreate,
    CicloCreate,
    ConceptoCreate,
    ConsumoLineaCreate,
    FacturaCreate,
    LineaCreate,
    PlanCreate,
)
from fact_claro_api.domain.dto.edit import CicloEdit
from fact_claro_api.domain.entities import (
    CicloEntity,
    ConceptoEntity,
    FacturaEntity,
    LineaEntity,
    PlanEntity,
)
from fact_claro_api.domain.exceptions import (
    CicloTieneDatosError,
    FilaCsvInvalidaError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ImportCicloResult:
    """Conteos del import: facturas y catalogos CREADOS (get-or-create), y
    filas importadas como consumo/cargo."""

    ciclo_id: int
    facturas: int
    conceptos: int
    planes: int
    lineas: int
    consumos: int
    cargos: int
    reemplazado: bool


class ImportarCicloUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(
        self, zip_bytes: bytes, forzar_reemplazo: bool = False
    ) -> ImportCicloResult:
        ciclo_id = None
        with self.uow as uow:
            try:
                parseado = parse_csv(zip_bytes)
                anio, mes = self._anio_mes_desde_fechas(
                    parseado.inicio_ciclo, parseado.fin_ciclo
                )
                ciclo = uow.ciclos.get_x_keys(anio, mes)
                reemplazado = False
                if ciclo is None:
                    ciclo = self._crear_ciclo(
                        uow, anio, mes, parseado.inicio_ciclo, parseado.fin_ciclo
                    )
                else:
                    tiene_datos = self._ciclo_tiene_datos(uow, ciclo.id)
                    if tiene_datos and not forzar_reemplazo:
                        raise CicloTieneDatosError(anio, mes)
                    if tiene_datos and forzar_reemplazo:
                        self._borrar_datos_ciclo(uow, ciclo.id)
                        reemplazado = True

                ciclo_id = ciclo.id
                logger.info(
                    "Import del ciclo %s iniciado: %d registros",
                    ciclo.id,
                    len(parseado.records),
                )
                uow.ciclos.update(
                    CicloEdit(
                        id=ciclo.id,
                        fecha_inicio=parseado.inicio_ciclo,
                        fecha_fin=parseado.fin_ciclo,
                    )
                )

                facturas: dict[tuple[str, int], FacturaEntity] = {}
                conceptos: dict[str, ConceptoEntity] = {}
                planes: dict[str, PlanEntity] = {}
                lineas: dict[str, LineaEntity] = {}

                n_facturas = n_conceptos = n_planes = n_lineas = 0
                n_consumos = n_cargos = 0

                for rec in parseado.records:
                    factura, factura_creada = self._get_o_crear_factura(
                        uow, facturas, ciclo, rec
                    )
                    concepto, concepto_creado = self._get_o_crear_concepto(
                        uow, conceptos, rec
                    )

                    if rec.nro_linea:
                        linea, linea_creada = self._get_o_crear_linea(uow, lineas, rec)
                        if rec.id_plan is not None:
                            plan, plan_creado = self._get_o_crear_plan(uow, planes, rec)
                            plan_id = plan.id
                        else:
                            plan_creado = False
                            plan_id = None
                        uow.consumo_lineas.add(
                            ConsumoLineaCreate(
                                factura_id=factura.id,
                                linea_id=linea.id,
                                plan_id=plan_id,
                                concepto_id=concepto.id,
                                fin_bonificacion=rec.fin_bonif,
                                cantidad=rec.cantidad,
                                monto_neto=rec.monto_neto,
                                monto_impuestos=rec.monto_impuestos,
                                monto_bruto=rec.monto_bruto,
                            )
                        )
                        n_consumos += 1
                        n_planes += int(plan_creado)
                        n_lineas += int(linea_creada)
                    else:
                        uow.cargo_ciclos.add(
                            CargoCicloCreate(
                                factura_id=factura.id,
                                concepto_id=concepto.id,
                                fin_bonificacion=rec.fin_bonif,
                                cantidad=rec.cantidad,
                                monto_neto=rec.monto_neto,
                                monto_impuestos=rec.monto_impuestos,
                                monto_bruto=rec.monto_bruto,
                            )
                        )
                        n_cargos += 1

                    n_facturas += int(factura_creada)
                    n_conceptos += int(concepto_creado)

                uow.commit()
                resultado = ImportCicloResult(
                    ciclo_id=ciclo.id,
                    facturas=n_facturas,
                    conceptos=n_conceptos,
                    planes=n_planes,
                    lineas=n_lineas,
                    consumos=n_consumos,
                    cargos=n_cargos,
                    reemplazado=reemplazado,
                )
                logger.info(
                    "Import del ciclo %s completo: facturas=%d conceptos=%d "
                    "planes=%d lineas=%d consumos=%d cargos=%d reemplazado=%s",
                    ciclo.id,
                    resultado.facturas,
                    resultado.conceptos,
                    resultado.planes,
                    resultado.lineas,
                    resultado.consumos,
                    resultado.cargos,
                    resultado.reemplazado,
                )
                return resultado
            except Exception:
                logger.exception(
                    "Fallo el import del ciclo %s", ciclo_id or "desconocido"
                )
                raise

    # ------------------------------------------------------------------
    # helpers de ciclo
    # ------------------------------------------------------------------

    @staticmethod
    def _anio_mes_desde_fechas(
        inicio: date | None, fin: date | None
    ) -> tuple[int, int]:
        """Identidad del ciclo desde las fechas del CSV: anio/mes del inicio
        (si falta, se usa el fin). Sin fechas, el archivo no dice que ciclo
        es y no se puede importar."""
        fecha = inicio or fin
        if fecha is None:
            raise FilaCsvInvalidaError(
                0, "El CSV no incluye fechas de ciclo (INICIO_CICLO/FIN_CICLO)"
            )
        return fecha.year, fecha.month

    @staticmethod
    def _nombres_ciclo(fecha: date) -> tuple[str, str]:
        """Genera nombre_corto y nombre_largo para un ciclo nuevo en español.

        Ejemplo para agosto 2026:
            nombre_corto = "ago, 2026"
            nombre_largo = "Agosto de 2026"
        """
        meses_abr = (
            "",
            "ene",
            "feb",
            "mar",
            "abr",
            "may",
            "jun",
            "jul",
            "ago",
            "sep",
            "oct",
            "nov",
            "dic",
        )
        meses_largo = (
            "",
            "Enero",
            "Febrero",
            "Marzo",
            "Abril",
            "Mayo",
            "Junio",
            "Julio",
            "Agosto",
            "Septiembre",
            "Octubre",
            "Noviembre",
            "Diciembre",
        )
        return (
            f"{meses_abr[fecha.month]}, {fecha.year}",
            f"{meses_largo[fecha.month]} de {fecha.year}",
        )

    def _crear_ciclo(
        self,
        uow: UnitOfWorkPort,
        anio: int,
        mes: int,
        fecha_inicio: date | None,
        fecha_fin: date | None,
    ) -> CicloEntity:
        """Crea un ciclo nuevo a partir de las fechas del CSV."""
        fecha = fecha_inicio or fecha_fin
        assert fecha is not None  # ya validado por _anio_mes_desde_fechas
        nombre_corto, nombre_largo = self._nombres_ciclo(fecha)
        return uow.ciclos.add(
            CicloCreate(
                anio=anio,
                mes=mes,
                anio_mes=anio * 100 + mes,
                nombre_corto=nombre_corto,
                nombre_largo=nombre_largo,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
            )
        )

    @staticmethod
    def _ciclo_tiene_datos(uow: UnitOfWorkPort, ciclo_id: int) -> bool:
        """True si el ciclo ya tiene consumos o cargos importados."""
        return bool(uow.facturas.exists_x_ciclo(ciclo_id))

    @staticmethod
    def _borrar_datos_ciclo(uow: UnitOfWorkPort, ciclo_id: int) -> None:
        """Borra las facturas, consumos y cargos de un ciclo.

        El ciclo, sus cierres, datasets y cuotas/equipos se conservan.
        """
        logger.warning("Reemplazando datos del ciclo %s", ciclo_id)
        uow.consumo_lineas.delete_many(ciclo_id)
        uow.cargo_ciclos.delete_many(ciclo_id)
        uow.facturas.delete_many_by_ciclo(ciclo_id)

    # ------------------------------------------------------------------
    # get-or-create memoizado por clave natural
    # ------------------------------------------------------------------

    def _get_o_crear_factura(
        self,
        uow: UnitOfWorkPort,
        memo: dict[tuple[str, int], FacturaEntity],
        ciclo: CicloEntity,
        rec: CsvRecord,
    ) -> tuple[FacturaEntity, bool]:
        clave = (rec.nro_factura, ciclo.id)
        entidad = memo.get(clave)
        if entidad is not None:
            return entidad, False
        entidad = uow.facturas.get_x_keys(
            nro_factura=rec.nro_factura, ciclo_id=ciclo.id
        )
        if entidad is None:
            entidad = uow.facturas.add(
                FacturaCreate(
                    ciclo_id=ciclo.id,
                    nro_factura=rec.nro_factura,
                    fecha_emision=None,
                    fecha_vencimiento=None,
                    tipo_factura=rec.tipo_factura,
                )
            )
            memo[clave] = entidad
            return entidad, True
        memo[clave] = entidad
        return entidad, False

    def _get_o_crear_concepto(
        self,
        uow: UnitOfWorkPort,
        memo: dict[str, ConceptoEntity],
        rec: CsvRecord,
    ) -> tuple[ConceptoEntity, bool]:
        entidad = memo.get(rec.id_concepto)
        if entidad is not None:
            return entidad, False
        entidad = uow.conceptos.get_x_keys(id_concepto=rec.id_concepto)
        if entidad is None:
            entidad = uow.conceptos.add(
                ConceptoCreate(id_concepto=rec.id_concepto, descripcion=rec.concepto)
            )
            memo[rec.id_concepto] = entidad
            return entidad, True
        memo[rec.id_concepto] = entidad
        return entidad, False

    def _get_o_crear_plan(
        self,
        uow: UnitOfWorkPort,
        memo: dict[str, PlanEntity],
        rec: CsvRecord,
    ) -> tuple[PlanEntity, bool]:
        assert rec.id_plan is not None
        entidad = memo.get(rec.id_plan)
        if entidad is not None:
            return entidad, False
        entidad = uow.planes.get_x_keys(id_plan=rec.id_plan)
        if entidad is None:
            entidad = uow.planes.add(PlanCreate(id_plan=rec.id_plan))
            memo[rec.id_plan] = entidad
            return entidad, True
        memo[rec.id_plan] = entidad
        return entidad, False

    def _get_o_crear_linea(
        self,
        uow: UnitOfWorkPort,
        memo: dict[str, LineaEntity],
        rec: CsvRecord,
    ) -> tuple[LineaEntity, bool]:
        assert rec.nro_linea is not None
        entidad = memo.get(rec.nro_linea)
        if entidad is not None:
            return entidad, False
        entidad = uow.lineas.get_x_keys(nro_linea=rec.nro_linea)
        if entidad is None:
            entidad = uow.lineas.add(LineaCreate(nro_linea=rec.nro_linea))
            memo[rec.nro_linea] = entidad
            return entidad, True
        memo[rec.nro_linea] = entidad
        return entidad, False
