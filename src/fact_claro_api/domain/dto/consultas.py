"""DTOs de consultas de estado."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class CobranzaEstado(BaseModel):
    """Resumen del estado de una cobranza para la UI.

    `tiene_cuotas_pendientes` es True si existe al menos una cuota cuyo
    ciclo no tiene un cierre activo.
    """

    id: int
    cod_cobranza: str
    cobranza: str | None
    cant_lineas: int
    tiene_cuotas_pendientes: bool


class CicloConCierre(BaseModel):
    """Ciclo con datos de su cierre activo para la card de la UI.

    `fecha_cierre` proviene del cierre; el resto, del ciclo anidado.
    """

    id: int
    anio: int
    mes: int
    anio_mes: int
    nombre_largo: str | None
    fecha_inicio: date | None
    fecha_fin: date | None
    fecha_cierre: date | None


class CicloCard(BaseModel):
    """Ciclo para la grilla del home con métricas de la factura.

    `cant_documentos` es la cantidad de archivos subidos al ciclo,
    `cant_lineas` la cantidad de líneas distintas con consumo y
    `cant_cuotas` la cantidad de filas de cuotas de equipos. `iva27`,
    `iva21` e `iva10_5` son los importes de IVA derivados del dataset de
    la factura y `total_factura` es el mismo total que imprime el PDF en
    la línea "TOTAL FACTURA:" (el `total_final` del FacturaValores, que
    incluye las cuotas de equipos).
    """

    id: int
    anio: int
    mes: int
    anio_mes: int
    nombre_largo: str | None
    fecha_cierre: date | None
    cant_documentos: int
    cant_lineas: int
    cant_cuotas: int
    iva27: Decimal
    iva21: Decimal
    iva10_5: Decimal
    total_factura: Decimal


class DatasetGeneralPreview(BaseModel):
    """Vista previa del dataset general de un ciclo (filas efímeras para UI/Excel).

    `columnas` fija el orden de las columnas; cada elemento de `filas` es un
    dict cuyas claves coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class DatasetCobranzaPreview(BaseModel):
    """Vista previa del dataset por cobranza de un ciclo (filas efímeras).

    Igual forma que DatasetGeneralPreview: `columnas` fija el orden y cada
    elemento de `filas` es un dict con claves que coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class DatasetProductoresOtrosPreview(BaseModel):
    """Vista previa del dataset productores y otros de un ciclo (filas efímeras).

    Igual forma que DatasetCobranzaPreview: `columnas` fija el orden y cada
    elemento de `filas` es un dict con claves que coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class DatasetConcejoPreview(BaseModel):
    """Vista previa del dataset por concejo de un ciclo (filas efímeras).

    Igual forma que DatasetCobranzaPreview: `columnas` fija el orden y cada
    elemento de `filas` es un dict con claves que coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class DatasetEmpleadosPreview(BaseModel):
    """Vista previa del dataset por empleados de un ciclo (filas efímeras).

    Igual forma que DatasetCobranzaPreview: `columnas` fija el orden y cada
    elemento de `filas` es un dict con claves que coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class DatasetSegurometalPreview(BaseModel):
    """Vista previa del dataset segurometal de un ciclo (filas efímeras).

    Igual forma que DatasetGeneralPreview: `columnas` fija el orden y cada
    elemento de `filas` es un dict con claves que coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class ResumenLineaPreview(BaseModel):
    """Resumen por línea de las cobranzas seleccionadas de un ciclo.

    Se construye proyectando las filas del snapshot persistido de la planilla
    "general" del cierre vigente: solo línea, propietario, usuario, cobranza,
    monto bruto, cantidad de cuotas de equipos e importe bruto de las cuotas.

    Igual forma que DatasetGeneralPreview: `columnas` fija el orden y cada
    elemento de `filas` es un dict con claves que coinciden con esos nombres.
    """

    columnas: list[str]
    filas: list[dict]


class ConsumoPorTipo(BaseModel):
    """Suma de neto/impuestos/bruto agrupada por un tipo (plan o concepto).

    Se usa en el resumen del ciclo para mostrar los consumos de la factura
    agrupados por tipo de plan (Servicios Móviles/Fijos) o por tipo de
    concepto (Abonos, Excedentes, A nivel de Cuenta), excluyendo los
    consumos con equipo asociado y los conceptos con `extra_factura`
    (los que no cuentan en la factura).
    """

    tipo: str
    neto: Decimal
    impuestos: Decimal
    bruto: Decimal


class ConsumoCandidato(BaseModel):
    """Un consumo individual con datos planos para la UI de detección.

    `concepto` es la descripción del concepto (o el `id_concepto` si no hay
    descripción); `id_concepto` es el código del concepto; `equipo_descripcion`
    es la descripción del equipo asociado (vacía si el consumo no tiene equipo).
    """

    id: int
    nro_linea: str
    id_concepto: str | None
    concepto: str | None
    monto_bruto: float
    equipo_id: int | None
    equipo_descripcion: str | None = None
    nro_serie: str | None
    anio: int | None = None
    mes: int | None = None


class PaginaConsumos(BaseModel):
    """Página de consumos candidatos para la UI con paginación server-side.

    `filas` son solo los consumos de la página actual; `total` es la
    cantidad total que matchea los filtros (para pintar el paginador).
    """

    filas: list[ConsumoCandidato]
    total: int


class EquipoResumen(BaseModel):
    """Resumen de un equipo para la tabla de asociación de consumos.

    `valor_bruto` es el valor bruto del equipo y `valor_cuota_bruto` el
    monto bruto de su cuota del primer ciclo (nro_cuota=1).
    """

    id: int
    nro_linea: str
    descripcion: str
    valor_bruto: float | None
    valor_cuota_bruto: float | None
    aniomes_primera_cuota: int


class CobranzaLineaDetalle(BaseModel):
    """Línea de una cobranza con el total de consumo de un ciclo.

    `neto`/`impuestos`/`bruto` suman los montos de `consumo_linea` de la
    línea en el ciclo seleccionado; `ciclo` es el `anio_mes` de ese ciclo.
    """

    nro_linea: str
    condicion: str | None
    propietario: str | None
    usuario: str | None
    ciclo: int
    neto: float
    impuestos: float
    bruto: float


class EquipoDetalle(BaseModel):
    """Equipo para la tabla de detalle (sin nro_serie).

    ``equipo_id`` identifica la fila para el link form→form (abrir el equipo en
    su formulario): ``nro_serie`` no sirve como clave porque es opcional.
    """

    equipo_id: int
    nro_linea: str
    descripcion: str | None
    condicion: str | None
    cant_cuotas: int | None
    primera_cuota: int
    valor_bruto: float | None


class ConsumoLineaResumen(BaseModel):
    """Consumo de una línea consolidado por ciclo y plan."""

    ciclo: int
    id_plan: str | None
    plan: str | None
    neto: float
    impuestos: float
    bruto: float


class ConsumoLineaDetalle(BaseModel):
    """Consumo de una línea detallado por ciclo, plan y concepto."""

    ciclo: int
    id_plan: str | None
    plan: str | None
    id_concepto: str
    concepto: str | None
    neto: float
    impuestos: float
    bruto: float


class CobranzaCuotaDetalle(BaseModel):
    """Cuota de equipo de una cobranza para la tabla de detalle.

    `cant_cuotas` es el total de cuotas del equipo (para mostrar
    "nro_cuota de cant_cuotas"); `ciclo` es el `anio_mes` del ciclo.
    `equipo_id` identifica al equipo de la cuota: es la clave del link
    form→form para abrir su formulario desde la tabla de cuotas.
    """

    nro_cuota: int
    cant_cuotas: int | None
    ciclo: int
    descripcion: str | None
    nro_linea: str
    condicion: str | None
    bruto: float
    equipo_id: int


class EquipoCuotaDetalle(BaseModel):
    """Cuota de un equipo para el formulario de edición.

    `pagada` es True cuando el ciclo de la cuota tiene un cierre vigente.
    `ciclo` es el `anio_mes` del ciclo; `ciclo_id` es el id de la PK (junto
    con `equipo_id` y `nro_cuota`).
    """

    ciclo_id: int
    nro_cuota: int
    cant_cuotas: int | None
    ciclo: int
    neto: float
    impuestos: float
    bruto: float
    pagada: bool


class AsientoValores(BaseModel):
    """Valores calculados del asiento contable de un cierre.

    Todos los montos son Decimales redondeados a 2 decimales. `haber` es la
    contrapartida derivada de los DEBE redondeados para que el asiento cuadre.
    """

    servicios_telefonos: Decimal
    iva27: Decimal
    iva21: Decimal
    iva10_5: Decimal
    iibb: Decimal
    total_iva: Decimal
    sm_equipos: Decimal
    sm_lineas: Decimal
    sm_total: Decimal
    no_computable: Decimal
    haber: Decimal


class FacturaValores(BaseModel):
    """Valores calculados de la factura de Claro de un cierre.

    Todos los montos son Decimales redondeados a 2 decimales. `total_final`
    es la suma de la factura base (`total_factura`) más las cuotas de
    equipos. `no_computable` es el IVA no computable del asiento del mismo
    ciclo.
    """

    nro_factura: str
    consumo_movil: Decimal
    consumo_fijo: Decimal
    consumo_neto: Decimal
    cargo_neto: Decimal
    cargo_imp: Decimal
    cargo_bruto: Decimal
    total_sin_imp: Decimal
    iva27: Decimal
    iva21: Decimal
    iva10_5: Decimal
    imint: Decimal
    impuestos: Decimal
    total_factura: Decimal
    cuota_equipos: Decimal
    cuota_equipos_neto: Decimal
    cuota_equipos_imp: Decimal
    cuota_smm: Decimal
    cuota_smm_neto: Decimal
    cuota_smm_imp: Decimal
    cuota_otros: Decimal
    cuota_otros_neto: Decimal
    cuota_otros_imp: Decimal
    consumo_sm_neto: Decimal
    consumo_sm_imp: Decimal
    consumo_sm_bruto: Decimal
    consumo_otro_neto: Decimal
    consumo_otro_imp: Decimal
    consumo_otro_bruto: Decimal
    total_final: Decimal
    no_computable: Decimal


class ConsumoCicloResumen(BaseModel):
    """Consumos de un ciclo consolidados por línea (tabla viva, no snapshot).

    `neto`/`impuestos`/`bruto` suman los montos de `consumo_linea` de la
    línea en el ciclo; `condicion`/`propietario`/`usuario` vienen de la línea.
    """

    nro_linea: str
    cod_cobranza: str | None
    cobranza: str | None
    condicion: str | None
    propietario: str | None
    usuario: str | None
    neto: float
    impuestos: float
    bruto: float


class ConsumoCicloCobranza(BaseModel):
    """Consumos de un ciclo consolidados por cobranza (tabla viva, no snapshot).

    Una fila por cobranza, con las mismas métricas que el listado de
    productores: cantidad de líneas, cantidad de equipos con cuotas, y los
    importes de consumos y de cuotas por separado. Los consumos solo incluyen
    los que van al cobrador (``equipo_id IS NULL``). Las líneas sin cobranza
    se agrupan bajo ``cod_cobranza="—"``.
    """

    cod_cobranza: str
    cobranza: str | None
    lineas: int
    equipos: int
    consumos_neto: float
    consumos_impuestos: float
    consumos_bruto: float
    cuotas_neto: float
    cuotas_impuestos: float
    cuotas_bruto: float


class ConsumoCicloDetalle(BaseModel):
    """Consumos de un ciclo desglosados por línea, plan y concepto.

    Igual que `ConsumoCicloResumen` pero con el desglose por plan/concepto
    en vez de consolidar por línea.
    """

    nro_linea: str
    id_plan: str | None
    plan: str | None
    id_concepto: str
    concepto: str | None
    neto: float
    impuestos: float
    bruto: float
