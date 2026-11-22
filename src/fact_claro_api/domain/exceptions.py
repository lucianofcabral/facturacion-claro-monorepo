# ---------------------------------------------------------------------------
# Jerarquía base
# ---------------------------------------------------------------------------


class DomainError(Exception):
    """Raíz de todas las excepciones de dominio."""


class FilaCsvInvalidaError(DomainError):
    """Una fila (o el archivo entero) del CSV de importación no es válida."""

    def __init__(self, fila: int, razon: str):
        self.fila = fila
        self.razon = razon
        super().__init__(f"Fila {fila}: {razon}" if fila else razon)


class EntidadYaExisteError(DomainError):
    """La entidad que se intenta crear ya existe."""


class EntidadNoEncontradaError(DomainError):
    """La entidad buscada no existe."""


class EntidadNoEliminableError(DomainError):
    """La entidad no puede eliminarse (tiene dependencias u otra restricción)."""


class EntidadNoEditableError(DomainError):
    """La entidad no puede modificarse en su estado actual."""


class CredencialesInvalidasError(DomainError):
    """El usuario no existe o la contraseña es incorrecta."""


# ---------------------------------------------------------------------------
# Linea
# ---------------------------------------------------------------------------


class LineaYaExisteError(EntidadYaExisteError):
    def __init__(self, nro_linea: str):
        self.nro_linea = nro_linea
        super().__init__(f"La línea '{nro_linea}' ya existe")


class LineaNoEncontradaError(EntidadNoEncontradaError):
    def __init__(self, nro_linea: str):
        self.nro_linea = nro_linea
        super().__init__(f"La línea '{nro_linea}' no existe")


class LineaNoEliminableError(EntidadNoEliminableError):
    def __init__(self, nro_linea: str, razon: str = ""):
        self.nro_linea = nro_linea
        msg = f"La línea '{nro_linea}' no se puede eliminar"
        super().__init__(f"{msg}: {razon}" if razon else msg)


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------


class PlanYaExisteError(EntidadYaExisteError):
    def __init__(self, id_plan: str):
        self.id_plan = id_plan
        super().__init__(f"El plan '{id_plan}' ya existe")


class PlanNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, id_plan: str):
        self.id_plan = id_plan
        super().__init__(f"El plan '{id_plan}' no existe")


class PlanNoEliminableError(EntidadNoEliminableError):
    def __init__(self, id_plan: str, razon: str = ""):
        self.id_plan = id_plan
        msg = f"El plan '{id_plan}' no se puede eliminar"
        super().__init__(f"{msg}: {razon}" if razon else msg)


# ---------------------------------------------------------------------------
# Concepto
# ---------------------------------------------------------------------------


class ConceptoYaExisteError(EntidadYaExisteError):
    def __init__(self, id_concepto: str):
        self.id_concepto = id_concepto
        super().__init__(f"El concepto '{id_concepto}' ya existe")


class ConceptoNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, id_concepto: str):
        self.id_concepto = id_concepto
        super().__init__(f"El concepto '{id_concepto}' no existe")


class ConceptoNoEliminableError(EntidadNoEliminableError):
    def __init__(self, id_concepto: str, razon: str = ""):
        self.id_concepto = id_concepto
        msg = f"El concepto '{id_concepto}' no se puede eliminar"
        super().__init__(f"{msg}: {razon}" if razon else msg)


# ---------------------------------------------------------------------------
# Ciclo
# ---------------------------------------------------------------------------


class CicloNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, anio: int, mes: int):
        self.anio = anio
        self.mes = mes
        super().__init__(f"No existe ciclo para {anio}/{mes:02d}")


class CicloSiguienteNoDisponibleError(DomainError):
    def __init__(self):
        super().__init__("No hay un ciclo siguiente disponible para activar")


class CicloYaImportadoError(DomainError):
    def __init__(self, anio: int, mes: int):
        self.anio = anio
        self.mes = mes
        super().__init__(f"El ciclo {anio}/{mes:02d} ya fue importado")


class CicloTieneDatosError(DomainError):
    """El ciclo ya tiene consumos/cargos importados; se requiere confirmación
    de admin para reemplazarlos."""

    def __init__(self, anio: int, mes: int):
        self.anio = anio
        self.mes = mes
        super().__init__(
            f"El ciclo {anio}/{mes:02d} ya tiene datos importados. "
            "Sólo un administrador puede reemplazarlos."
        )


# ---------------------------------------------------------------------------
# Factura
# ---------------------------------------------------------------------------


class FacturaNoEncontradaError(EntidadNoEncontradaError):
    def __init__(self, nro_factura: str):
        self.nro_factura = nro_factura
        super().__init__(f"La factura '{nro_factura}' no existe")


# ---------------------------------------------------------------------------
# Equipo
# ---------------------------------------------------------------------------


class EquipoNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, equipo_id: int):
        self.equipo_id = equipo_id
        super().__init__(f"El equipo id={equipo_id} no existe")


class EquipoIncompletoParaCuotasError(DomainError):
    def __init__(self, equipo_id: int, razon: str):
        self.equipo_id = equipo_id
        super().__init__(f"El equipo id={equipo_id} no puede generar cuotas: {razon}")


# ---------------------------------------------------------------------------
# CuotaEquipo
# ---------------------------------------------------------------------------


class CuotaEquipoYaExistenError(EntidadYaExisteError):
    def __init__(self, equipo_id: int):
        self.equipo_id = equipo_id
        super().__init__(f"El equipo id={equipo_id} ya tiene cuotas asociadas")


class CuotaEquipoNoEncontradaError(EntidadNoEncontradaError):
    def __init__(self, equipo_id: int, ciclo_id: int):
        self.equipo_id = equipo_id
        self.ciclo_id = ciclo_id
        super().__init__(
            f"Cuota de equipo (equipo_id={equipo_id}, ciclo_id={ciclo_id}) no existe"
        )


class CuotaEquipoRestanteNegativoError(DomainError):
    """El total del equipo no alcanza a cubrir lo ya pagado.

    Recalcular reparte `total del equipo - suma de las pagadas`: si el total
    del equipo es menor, no hay nada que repartir sin bajar cuotas pagadas.
    """

    def __init__(self, equipo_id: int, conceptos: str = ""):
        self.equipo_id = equipo_id
        msg = (
            f"El equipo id={equipo_id} no puede recalcular cuotas: "
            "el total a repartir es negativo"
        )
        super().__init__(f"{msg} ({conceptos})" if conceptos else msg)


class CuotaEquipoSinCuotasNoPagadasError(DomainError):
    """No hay cuotas sin cierre vigente: no hay nada que recalcular."""

    def __init__(self, equipo_id: int):
        self.equipo_id = equipo_id
        super().__init__(
            f"El equipo id={equipo_id} no tiene cuotas no pagadas para recalcular"
        )


# ---------------------------------------------------------------------------
# Cobranza
# ---------------------------------------------------------------------------


class CobranzaYaExisteError(EntidadYaExisteError):
    def __init__(self, cod_cobranza: str):
        self.cod_cobranza = cod_cobranza
        super().__init__(f"La cobranza '{cod_cobranza}' ya existe")


class CobranzaNoEncontradaError(EntidadNoEncontradaError):
    def __init__(self, cod_cobranza: str):
        self.cod_cobranza = cod_cobranza
        super().__init__(f"La cobranza '{cod_cobranza}' no existe")


# ---------------------------------------------------------------------------
# ConsumoLinea
# ---------------------------------------------------------------------------


class ConsumoLineaNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, consumo_id: int):
        self.consumo_id = consumo_id
        super().__init__(f"El consumo id={consumo_id} no existe")


# ---------------------------------------------------------------------------
# CargoCiclo
# ---------------------------------------------------------------------------


class CargoCicloNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, cargo_id: int):
        self.cargo_id = cargo_id
        super().__init__(f"El cargo de ciclo id={cargo_id} no existe")


# ---------------------------------------------------------------------------
# Cierre
# ---------------------------------------------------------------------------


class CierreNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, cierre_id: int):
        self.cierre_id = cierre_id
        super().__init__(f"El cierre id={cierre_id} no existe")


class CierreVigenteNoEncontradoError(DomainError):
    """El ciclo no tiene un cierre vigente: no hay snapshot persistido para
    consultar el resumen por línea."""

    def __init__(self, ciclo_id: int):
        self.ciclo_id = ciclo_id
        super().__init__(f"El ciclo id={ciclo_id} no tiene un cierre vigente")


# ---------------------------------------------------------------------------
# Documento
# ---------------------------------------------------------------------------


class DocumentoNoEncontradoError(EntidadNoEncontradaError):
    def __init__(self, document_hash: str):
        self.document_hash = document_hash
        super().__init__(f"El documento con hash '{document_hash}' no existe")


# ---------------------------------------------------------------------------
# Planilla
# ---------------------------------------------------------------------------


class PlanillaNoEncontradaError(EntidadNoEncontradaError):
    def __init__(self, planilla_id: int):
        self.planilla_id = planilla_id
        super().__init__(f"La planilla id={planilla_id} no existe")


# ---------------------------------------------------------------------------
# Reglas de dominio
# ---------------------------------------------------------------------------


class EquipoCondicionInvalidaError(DomainError):
    def __init__(self, equipo_id: int | None = None, condicion: str = ""):
        self.equipo_id = equipo_id
        msg = "Los equipos no admiten la condición 'Empleados Solo Excedentes'"
        super().__init__(f"{msg} (condición '{condicion}')" if condicion else msg)


class CuotaEquipoCondicionInvalidaError(DomainError):
    def __init__(self, equipo_id: int | None = None, condicion: str = ""):
        self.equipo_id = equipo_id
        msg = "Las cuotas no admiten la condición 'Empleados Solo Excedentes'"
        super().__init__(f"{msg} (condición '{condicion}')" if condicion else msg)


class CuotaEquipoCicloCerradoError(EntidadNoEditableError):
    """No se pueden modificar cuotas cuyo ciclo tiene un cierre vigente.

    Para corregir una cuota ya pagada hay que reabrir el ciclo primero.
    """

    def __init__(self, equipo_id: int, ciclo_id: int):
        self.equipo_id = equipo_id
        self.ciclo_id = ciclo_id
        super().__init__(
            f"La cuota del equipo id={equipo_id} en el ciclo id={ciclo_id} "
            "tiene un cierre vigente: reabrí el ciclo para modificarla"
        )


class LineaCondicionInvalidaError(DomainError):
    def __init__(self, nro_linea: str = "", condicion: str = "", cobranza: str = ""):
        self.nro_linea = nro_linea
        msg = "Una línea con condición 'Empleados Solo Excedentes' no puede tener cobranza Segurometal"
        super().__init__(f"{msg} (línea '{nro_linea}')" if nro_linea else msg)
