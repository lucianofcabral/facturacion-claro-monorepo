from enum import StrEnum


class TipoFacturaEnum(StrEnum):
    CONSUMOS = "Factura"
    EQUIPOS = "Factura Cargos"
    OTROS = "Otros"


class TipoPlanEnum(StrEnum):
    MOVILES = "Servicios Móviles"
    FIJOS = "Servicios Fijos"


class CondicionEnum(StrEnum):
    NO_EXISTE = "No Existe"
    SM = "SM"
    PRODUCTORES = "Productores"
    EMPLEADOS = "Empleados"
    CONCEJO = "Concejo"
    EMPLEADOS_SOLO_EXCEDENTES = "Empleados Solo Excedentes"
    OTROS = "Otros"


class TipoConceptoEnum(StrEnum):
    CONSUMO = "Abonos y Servicios Mensuales"
    EQUIPO = "Excedentes"
    OTRO = "A nivel de Cuenta"


DESCRIPCION_SEGUROMETAL = "Segurometal"


def es_cobranza_segurometal(descripcion: str | None) -> bool:
    """True si la descripción corresponde a la cobranza de Segurometal."""
    return (
        bool(descripcion)
        and descripcion.strip().lower() == DESCRIPCION_SEGUROMETAL.lower()
    )
