"""Use case de resumen por línea de cobranzas de un ciclo.

El resumen se construye EXCLUSIVAMENTE a partir del snapshot persistido de
la planilla "general" del cierre vigente: no se consultan las tablas de
consumos ni de cuotas en vivo. Si el ciclo no tiene cierre vigente o el
snapshot no existe, se lanza un DomainError.
"""

from fact_claro_api.domain.dto.consultas import ConsumoPorTipo, ResumenLineaPreview
from fact_claro_api.domain.exceptions import CierreVigenteNoEncontradoError, DomainError
from fact_claro_api.domain.ports.uow import UnitOfWorkPort

COLUMNAS_RESUMEN_LINEA: list[str] = [
    "Nro Linea",
    "Propietario",
    "Usuario",
    "Cobranza",
    "Monto Bruto",
    "Cant. Cuotas Equipos",
    "Importe Bruto Cuotas",
]

NOMBRE_PLANILLA_GENERAL = "general"

# clave en el snapshot de la planilla "general" -> columna del resumen
_MAPEO_COLUMNAS = {
    "Nro Linea": "Nro Linea",
    "Propietario": "Propietario",
    "Usuario": "Usuario",
    "Cobranza": "Cobranza",
    "Monto Total": "Monto Bruto",
    "Equipos": "Cant. Cuotas Equipos",
    "Monto Cuota Total": "Importe Bruto Cuotas",
}
_CAMPOS_TEXTO = {"Nro Linea", "Propietario", "Usuario", "Cobranza"}


def _proyectar_fila(fila: dict) -> dict:
    resultado: dict = {}
    for origen, destino in _MAPEO_COLUMNAS.items():
        valor = fila.get(origen)
        resultado[destino] = (valor or "") if origen in _CAMPOS_TEXTO else (valor or 0)
    return resultado


class ResumenLineasCierreUseCase:
    """Resume por línea las cobranzas seleccionadas de un ciclo a partir del
    dataset de la planilla "general" del cierre vigente."""

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, ciclo_id: int, cod_cobranzas: list[str]) -> ResumenLineaPreview:
        filas = self._filas_snapshot_general(ciclo_id)
        seleccion = set(cod_cobranzas or [])
        proyectadas = [
            _proyectar_fila(fila)
            for fila in filas
            if fila.get("Cod Cobranza") in seleccion
        ]
        return ResumenLineaPreview(columnas=COLUMNAS_RESUMEN_LINEA, filas=proyectadas)

    def get_cobranzas_snapshot(self, ciclo_id: int) -> list[tuple[str, str | None]]:
        """Devuelve las cobranzas presentes en el snapshot "general" del
        cierre vigente, ordenadas por código. Cada ítem es (cod_cobranza,
        descripcion), para alimentar el selector de la UI sin consultar el
        maestro de cobranzas."""
        filas = self._filas_snapshot_general(ciclo_id)
        pares: dict[str, str | None] = {}
        for fila in filas:
            cod = fila.get("Cod Cobranza")
            if cod is None:
                continue
            pares.setdefault(str(cod), fila.get("Cobranza"))
        return sorted(pares.items())

    def _filas_snapshot_general(self, ciclo_id: int) -> list[dict]:
        with self.uow as uow:
            cierre = uow.cierres.get_cierre_vigente(ciclo_id)
            if cierre is None:
                raise CierreVigenteNoEncontradoError(ciclo_id)

            planillas = uow.planillas.get_plantillas(
                nombre_like=NOMBRE_PLANILLA_GENERAL
            )
            if not planillas:
                raise DomainError(
                    f"El ciclo id={ciclo_id} no tiene planilla '{NOMBRE_PLANILLA_GENERAL}'"
                )

            dataset = uow.datasets.get_dataset_x_id(cierre.id, planillas[0].id)
            if dataset is None or not dataset.datos:
                raise DomainError(
                    f"El cierre vigente del ciclo id={ciclo_id} no tiene "
                    f"dataset de la planilla '{NOMBRE_PLANILLA_GENERAL}'"
                )

            return list(dataset.datos.get("filas") or [])


class ResumenConsumosCicloUseCase:
    """Suma los consumos y cargos de un ciclo agrupados por tipo de plan y
    por tipo de concepto, para el resumen de la página del ciclo.

    Los consumos directos (`consumo_linea`) excluyen los asociados a equipos
    y los de conceptos con `extra_factura` (los que no cuentan en la factura).
    Los cargos de ciclo (`cargo_ciclo`) se suman sin excepciones. Los valores
    son exactamente los mismos que entrega el PDF de la factura.
    """

    ID_IIBB = "00883"
    ID_IMPUESTO_INTERNO = "IMINT"
    ID_IMPUESTO_INTERNO_EQUIPOS = "IINTP"

    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def por_tipo_plan(self, anio_mes: int) -> list[ConsumoPorTipo]:
        with self.uow as uow:
            return uow.consumo_lineas.get_resumen_tipo_plan(anio_mes)

    def por_tipo_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]:
        with self.uow as uow:
            consumos = uow.consumo_lineas.get_resumen_tipo_concepto(anio_mes)
            cargos = uow.cargo_ciclos.get_resumen_tipo_concepto(anio_mes)
        combinado: dict[str, ConsumoPorTipo] = {}
        for item in [*consumos, *cargos]:
            anterior = combinado.get(item.tipo)
            if anterior is None:
                combinado[item.tipo] = item
                continue
            combinado[item.tipo] = ConsumoPorTipo(
                tipo=item.tipo,
                neto=anterior.neto + item.neto,
                impuestos=anterior.impuestos + item.impuestos,
                bruto=anterior.bruto + item.bruto,
            )
        return list(combinado.values())

    def impuestos(self, anio_mes: int) -> dict[str, ConsumoPorTipo]:
        """Cargos de ciclo de los conceptos de impuesto (IIBB, impuesto
        interno de servicios y de equipos) para la columna de la factura."""
        with self.uow as uow:
            por_concepto = uow.cargo_ciclos.get_resumen_por_concepto(anio_mes)
        return {item.tipo: item for item in por_concepto}
