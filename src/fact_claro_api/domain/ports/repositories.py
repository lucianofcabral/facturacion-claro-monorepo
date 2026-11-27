# import hashlib
# import mimetypes
# from pathlib import Path
from dataclasses import dataclass
from typing import Protocol

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoFacturaEnum,
)
from fact_claro_api.domain.dto.consultas import ConsumoPorTipo, EquipoResumen
from fact_claro_api.domain.dto.create import (
    CargoCicloCreate,
    CicloCreate,
    CierreCreate,
    CobranzaCreate,
    ConceptoCreate,
    ConsumoLineaCreate,
    CuotaEquipoCreate,
    DatasetCreate,
    DocumentoCreate,
    EquipoCreate,
    FacturaCreate,
    LineaCreate,
    PlanCreate,
    PlanillaCreate,
    UsuarioCreate,
)
from fact_claro_api.domain.dto.edit import (
    CargoCicloEdit,
    CicloEdit,
    CierreEdit,
    CobranzaEdit,
    ConceptoEdit,
    ConsumoLineaEdit,
    CuotaEquipoEdit,
    DatasetEdit,
    DocumentoEdit,
    EquipoEdit,
    FacturaEdit,
    LineaEdit,
    PlanEdit,
    PlanillaEdit,
)
from fact_claro_api.domain.entities import (
    CargoCicloEntity,
    CicloEntity,
    CierreEntity,
    CobranzaEntity,
    ConceptoEntity,
    ConsumoLineaEntity,
    CuotaEquipoEntity,
    DatasetEntity,
    DocumentoEntity,
    EquipoEntity,
    FacturaEntity,
    LineaEntity,
    PlanEntity,
    PlanillaEntity,
    UsuarioEntity,
)

type totales = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class ConsumoAgrupadoPorCicloPlan:
    """Fila de `consumo_linea` agregada por ciclo y plan.

    Las sumas llegan sin redondear (el redondeo es responsabilidad del use
    case) para no cambiar los valores observados.
    """

    ciclo: int
    id_plan: str | None
    plan: str | None
    neto: float
    impuestos: float
    bruto: float


@dataclass(frozen=True, slots=True)
class ConsumoAgrupadoPorCicloPlanConcepto:
    """Fila de `consumo_linea` agregada por ciclo, plan y concepto."""

    ciclo: int
    id_plan: str | None
    plan: str | None
    id_concepto: str
    concepto: str | None
    neto: float
    impuestos: float
    bruto: float


@dataclass(frozen=True, slots=True)
class ConsumoAgrupadoPorLinea:
    """Fila de `consumo_linea` agregada por línea (con datos de la línea)."""

    nro_linea: str
    cod_cobranza: str | None
    cobranza: str | None
    condicion: str | None
    propietario: str | None
    usuario: str | None
    neto: float
    impuestos: float
    bruto: float


@dataclass(frozen=True, slots=True)
class ConsumoAgrupadoPorLineaPlanConcepto:
    """Fila de `consumo_linea` agregada por línea, plan y concepto."""

    nro_linea: str
    id_plan: str | None
    plan: str | None
    id_concepto: str
    concepto: str | None
    neto: float
    impuestos: float
    bruto: float


class CicloRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> CicloEntity | None: ...

    def get_x_keys(self, anio: int, mes: int) -> CicloEntity | None: ...

    def get_x_ids(self, ids: list[int]) -> list[CicloEntity]:
        """Ciclos cuyo id está en `ids` (lookup batch).

        Omite los ids inexistentes en vez de fallar.
        """
        ...

    def get_x_keys_batch(
        self,
        keys: list[tuple[int, int]],
    ) -> list[CicloEntity]:
        """Ciclos para los pares `(anio, mes)` de `keys` (lookup batch).

        Omite los pares sin ciclo en vez de fallar.
        """
        ...

    def get_last_n(
        self,
        anio: int,
        mes: int,
        n: int = 12,
    ) -> list[CicloEntity]: ...

    def listar_todos(
        self,
        offset: int,
        limit: int,
        solo_con_facturas: bool = True,
    ) -> tuple[int, list[CicloEntity]]: ...

    def contar_lineas(
        self,
        ciclo_ids: list[int],
    ) -> dict[int, int]: ...

    def contar_documentos(
        self,
        ciclo_ids: list[int],
    ) -> dict[int, int]: ...

    def contar_cuotas(
        self,
        ciclo_ids: list[int],
    ) -> dict[int, int]: ...

    def get_amhasta(
        self,
        anio: int,
        mes: int,
        n: int,
    ) -> int: ...

    def get_facturas(
        self,
        anio: int,
        mes: int,
        tipo_factura: TipoFacturaEnum | None = None,
    ) -> list[FacturaEntity]: ...

    def get_consumos_x_keys(
        self,
        anio: int,
        mes: int,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        tipo_concepto: TipoConceptoEnum | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[ConsumoLineaEntity]: ...

    def get_cargos_x_keys(
        self,
        anio: int,
        mes: int,
    ) -> list[CargoCicloEntity]: ...

    def get_cuotas_equipos(
        self,
        anio: int,
        mes: int,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        tipo_concepto: TipoConceptoEnum | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[CuotaEquipoEntity]: ...

    def get_documentos(self, anio: int, mes: int) -> list[DocumentoEntity]: ...

    # setters

    def add(self, model: CicloCreate) -> CicloEntity: ...

    def update(self, model: CicloEdit) -> CicloEntity: ...


class FacturaRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> FacturaEntity | None: ...

    def get_x_keys(self, nro_factura: str, ciclo_id: int) -> FacturaEntity | None: ...

    def get_x_ciclo(self, anio: int, mes: int) -> list[FacturaEntity]: ...

    def get_facturas(
        self,
        anio: int,
        mes: int,
        tipo_factura: list[TipoFacturaEnum] | None = None,
    ) -> list[FacturaEntity]: ...

    def exists(self, nro_factura: str) -> bool: ...

    def exists_x_ciclo(self, ciclo_id: int) -> bool: ...

    # setters

    def add(self, model: FacturaCreate) -> FacturaEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_many(
        self,
        anio: int,
        mes: int,
        nro_factura: str | None = None,
        tipo_factura: TipoFacturaEnum | None = None,
    ) -> None: ...

    def delete_many_by_ciclo(self, ciclo_id: int) -> None: ...

    def update(self, model: FacturaEdit) -> FacturaEntity: ...


class ConceptoRepoPort(Protocol):
    def get_x_id(self, id: int) -> ConceptoEntity | None: ...

    def get_x_keys(self, id_concepto: str) -> ConceptoEntity | None: ...

    def get_all(self) -> list[ConceptoEntity]: ...

    def contar_sin_descripcion(self) -> int: ...

    def listar_sin_descripcion(self) -> list[str]: ...

    def contar_sin_tipo(self) -> int: ...

    def listar_sin_tipo(self) -> list[str]: ...

    def exists(self, id_concepto: str) -> bool: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_x_keys(self, id_concepto: str) -> None: ...

    def add(self, model: ConceptoCreate) -> ConceptoEntity | None: ...

    def update(self, model: ConceptoEdit) -> ConceptoEntity | None: ...


class PlanRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> PlanEntity | None: ...

    def get_x_keys(self, id_plan: str) -> PlanEntity | None: ...

    def get_all(self) -> list[PlanEntity]: ...

    def contar_sin_descripcion(self) -> int: ...

    def listar_sin_descripcion(self) -> list[str]: ...

    def exists(self, id_plan: str) -> bool: ...

    # setters

    def add(self, model: PlanCreate) -> PlanEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_x_keys(self, id_plan: str) -> None: ...

    def update(self, model: PlanEdit) -> PlanEntity | None: ...


class CobranzaRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> CobranzaEntity | None: ...

    def get_x_keys(self, cod_cobranza: str) -> CobranzaEntity | None: ...

    def get_all(self) -> list[CobranzaEntity]: ...

    def exists(self, cod_cobranza: str) -> bool: ...

    def get_lineas(self, cod_cobranza: str) -> list[LineaEntity]: ...

    def get_equipos(self, cod_cobranza: str) -> list[EquipoEntity]: ...

    def get_cuotas_equipos(self, cod_cobranza: str) -> list[CuotaEquipoEntity]: ...

    def contar_lineas_por_cobranza(
        self,
        cod_cobranzas: list[str],
    ) -> dict[str, int]:
        """Cuenta las líneas de cada cobranza en una sola consulta.

        Solo incluye las cobranzas con al menos una línea; quien consume
        resuelve el cero con `dict.get(cod_cobranza, 0)`.
        """
        ...

    def contar_cuotas_pendientes_por_cobranza(
        self,
        cod_cobranzas: list[str],
        ciclos_cerrados: list[int],
    ) -> dict[str, int]:
        """Cuenta, por cobranza, las cuotas cuyo ciclo no está cerrado, en
        una sola consulta.

        Con `ciclos_cerrados` vacío toda cuota cuenta como pendiente. Solo
        incluye las cobranzas con al menos una cuota pendiente.
        """
        ...

    # setters

    def add(self, model: CobranzaCreate) -> CobranzaEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_x_keys(self, cod_cobranza: str) -> None: ...

    def update(self, model: CobranzaEdit) -> CobranzaEntity: ...


class LineaRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> LineaEntity | None: ...

    def get_x_keys(self, nro_linea: str) -> LineaEntity | None: ...

    def get_all(self) -> list[LineaEntity]: ...

    def get_lineas(
        self,
        cod_cobranza: str | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[LineaEntity]: ...

    def contar_sin_cobranza(self) -> int: ...

    def contar_sin_condicion(self) -> int: ...

    def listar_sin_cobranza(self) -> list[str]: ...

    def listar_sin_condicion(self) -> list[str]: ...

    def exists(self, nro_linea: str) -> bool: ...

    def is_active(self, nro_linea: str) -> bool: ...

    # setters

    def add(self, model: LineaCreate) -> LineaEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_x_keys(self, nro_linea: str) -> None: ...

    def update(self, model: LineaEdit) -> LineaEntity | None: ...

    def suspencion(self, nro_linea: str, suspendida: bool) -> LineaEntity | None: ...

    def deactivate(self, nro_linea: str) -> None: ...

    def activate(self, nro_linea: str) -> None: ...


class EquipoRepoPort(Protocol):
    def get_x_id(self, id: int) -> EquipoEntity | None: ...

    def get_equipos(
        self,
        cod_cobranza: str | None = None,
        nro_linea: str | None = None,
        condicion: CondicionEnum | None = None,
    ) -> list[EquipoEntity]: ...

    def get_equipos_resumen(
        self,
        nro_linea_like: str | None = None,
        descripcion_like: str | None = None,
        aniomes_primera_cuota: int | None = None,
    ) -> list[EquipoResumen]: ...

    def contar_sin_cobranza(self) -> int: ...

    def contar_sin_condicion(self) -> int: ...

    def listar_sin_cobranza(self) -> list[str]: ...

    def listar_sin_condicion(self) -> list[str]: ...

    def add(self, model: EquipoCreate) -> EquipoEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def update(self, model: EquipoEdit) -> EquipoEntity: ...


class CuotaEquipoRepoPort(Protocol):
    # getters

    def get_x_id(self, equipo_id: int, ciclo_id: int) -> CuotaEquipoEntity | None: ...

    def get_x_keys(
        self,
        anio: int,
        mes: int,
        equipo_id: int,
    ) -> CuotaEquipoEntity | None: ...

    def get_cuotas(
        self,
        equipo_id: int | None = None,
        nro_linea: str | None = None,
        condicion: CondicionEnum | None = None,
        cod_cobranza: str | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[CuotaEquipoEntity]: ...

    def exists(self, equipo_id: int, ciclo_id: int) -> bool: ...

    # setters

    def add(self, model: CuotaEquipoCreate) -> CuotaEquipoEntity: ...

    def delete_x_id(self, equipo_id: int, ciclo_id: int) -> None: ...

    def update(self, model: CuotaEquipoEdit) -> CuotaEquipoEntity: ...


class CargoCicloRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> CargoCicloEntity | None: ...

    def get_cargo_facturas(
        self,
        concepto_id: int | None = None,
        factura_id: int | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[CargoCicloEntity]: ...

    def get_cargos(self, id_concepto: str) -> list[CargoCicloEntity]: ...

    def get_resumen_tipo_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]: ...

    def get_resumen_por_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]: ...

    # setters

    def add(self, model: CargoCicloCreate) -> CargoCicloEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_many(self, ciclo_id: int) -> None: ...

    def update(self, model: CargoCicloEdit) -> CargoCicloEntity: ...


class ConsumoRepoPort(Protocol):
    # getters

    def get_x_id(self, id: int) -> ConsumoLineaEntity | None: ...

    def get_consumos(
        self,
        anio: int | None = None,
        mes: int | None = None,
        id_concepto: str | None = None,
        id_plan: str | None = None,
        nro_linea: str | None = None,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        sin_equipo: bool = False,
        solo_equipo: bool = False,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[ConsumoLineaEntity]: ...

    def contar_consumos(
        self,
        anio: int | None = None,
        mes: int | None = None,
        id_concepto: str | None = None,
        id_plan: str | None = None,
        nro_linea: str | None = None,
        nro_linea_like: str | None = None,
        concepto_like: str | None = None,
        sin_equipo: bool = False,
        solo_equipo: bool = False,
    ) -> int: ...

    def get_resumen_tipo_plan(self, anio_mes: int) -> list[ConsumoPorTipo]: ...

    def get_resumen_tipo_concepto(self, anio_mes: int) -> list[ConsumoPorTipo]: ...

    def get_consumos_agrupados_por_ciclo_plan(
        self, nro_linea: str
    ) -> list[ConsumoAgrupadoPorCicloPlan]:
        """Consumos de una línea agrupados por (ciclo, plan) con sumas en SQL."""
        ...

    def get_consumos_agrupados_por_ciclo_plan_concepto(
        self, nro_linea: str, ciclo_id: int | None = None
    ) -> list[ConsumoAgrupadoPorCicloPlanConcepto]:
        """Consumos de una línea agrupados por (ciclo, plan, concepto)."""
        ...

    def get_consumos_agrupados_por_linea(
        self, anio: int, mes: int
    ) -> list[ConsumoAgrupadoPorLinea]:
        """Consumos de un ciclo agrupados por línea, con sumas en SQL."""
        ...

    def get_consumos_agrupados_por_linea_plan_concepto(
        self, anio: int, mes: int
    ) -> list[ConsumoAgrupadoPorLineaPlanConcepto]:
        """Consumos de un ciclo agrupados por (línea, plan, concepto)."""
        ...

    # setters

    def add(self, model: ConsumoLineaCreate) -> ConsumoLineaEntity: ...

    def delete_x_id(self, id: int) -> None: ...

    def delete_many(self, ciclo_id: int) -> None: ...

    def update(self, model: ConsumoLineaEdit) -> ConsumoLineaEntity: ...


class DocumentoRepoPort(Protocol):
    # getters

    def get_x_hash(self, document_hash: str) -> DocumentoEntity | None: ...

    def get_x_ciclo(self, ciclo_id: int) -> list[DocumentoEntity]: ...

    def get_x_cierre(self, cierre_id: int) -> list[DocumentoEntity]: ...

    def contar_documentos_por_cierre(
        self,
        cierre_ids: list[int],
    ) -> dict[int, int]:
        """Cantidad de documentos por cierre (una consulta, no una por cierre).

        Solo incluye los cierres con al menos un documento: los cierres sin
        documentos no aparecen como clave (el use case los cuenta como 0).
        """
        ...

    def get_documents(
        self,
        anio: int | None = None,
        mes: int | None = None,
        nombre_like: str = "",
        tipo_like="",
    ) -> list[DocumentoEntity]: ...

    # setters

    def delete_x_hash(self, document_hash: str) -> None: ...

    def update(self, model: DocumentoEdit) -> DocumentoEntity: ...

    def get_all(self) -> list[DocumentoEntity]: ...

    def exists(self, document_hash: str) -> bool: ...

    def add(self, model: DocumentoCreate) -> DocumentoEntity: ...

    # def add_from_path(self, ruta: Path) -> DocumentoEntity:
    #     p = Path(ruta)
    #     data = p.read_bytes()
    #     dc: DocumentoCreate = DocumentoCreate(
    #         document_hash=hashlib.sha256(data).hexdigest(),
    #         type=p.suffix.lstrip(".") or "unknown",
    #         name=p.name,
    #         size=len(data),
    #         mime=mimetypes.guess_type(p.name)[0] or "",
    #     )
    #     res: DocumentoEntity = self.add(dc)
    #     return res

    # def add_from_bytes(self, content: bytes, name: str) -> DocumentoEntity:
    #     dc: DocumentoCreate = DocumentoCreate(
    #         document_hash=hashlib.sha256(content).hexdigest(),
    #         type=Path(name).suffix.lstrip(".") or "unknown",
    #         name=name,
    #         size=len(content),
    #         mime=mimetypes.guess_type(name)[0] or "",
    #     )
    #     res: DocumentoEntity = self.add(dc)
    #     return res


class CierreRepoPort(Protocol):
    # getters

    def get_cierre_x_id(self, id: int) -> CierreEntity | None: ...

    def get_cierre_vigente(self, ciclo_id: int) -> CierreEntity | None: ...

    def get_cierres_vigentes(
        self,
        ciclo_ids: list[int],
    ) -> dict[int, CierreEntity]:
        """Cierre vigente de cada ciclo de `ciclo_ids` (lookup batch).

        La clave es el id del ciclo. Los ciclos sin cierre vigente no
        aparecen en el dict. La base garantiza un solo cierre vigente por
        ciclo (`idx_un_solo_cierre_vigente`).
        """
        ...

    def get_cierres(
        self,
        anio: int | None = None,
        mes: int | None = None,
        vigente: bool | None = None,
    ) -> list[CierreEntity]: ...

    def get_cierres_x_ciclo(self, ciclo_id: int) -> list[CierreEntity]: ...

    # setters
    def delete_x_id(self, id: int) -> None: ...

    def add(self, model: CierreCreate) -> CierreEntity: ...

    def update(self, model: CierreEdit) -> CierreEntity | None: ...


class PlanillaRepoPort(Protocol):
    # getters

    def get_plantilla_x_id(self, plantilla_id: int) -> PlanillaEntity | None: ...

    def get_plantillas(
        self, nombre_like: str = "", descripcion_like: str = ""
    ) -> list[PlanillaEntity]: ...

    # setters
    def add(self, model: PlanillaCreate) -> PlanillaEntity: ...

    def update(self, model: PlanillaEdit) -> PlanillaEntity: ...


class DatasetRepoPort(Protocol):
    # getters

    def get_dataset_x_id(
        self, cierre_id: int, planilla_id: int
    ) -> DatasetEntity | None: ...

    def get_datasets(
        self,
        anio: int | None = None,
        mes: int | None = None,
        cierre_id: int | None = None,
        planilla_id: int | None = None,
        vigente: bool | None = None,
    ) -> list[DatasetEntity]: ...

    def contar_datasets_por_cierre(
        self,
        cierre_ids: list[int],
    ) -> dict[int, int]:
        """Cantidad de planillas (snapshots) por cierre en una sola consulta.

        Solo incluye los cierres con al menos un dataset: los cierres sin
        snapshots no aparecen como clave (el use case los cuenta como 0).
        """
        ...

    def get_dataset_general(self, ciclo_id: int) -> list[dict]: ...

    def get_dataset_cobranza(self, ciclo_id: int) -> list[dict]: ...

    def get_dataset_productores_otros(self, ciclo_id: int) -> list[dict]: ...

    def get_dataset_concejo(self, ciclo_id: int) -> list[dict]: ...

    def get_dataset_empleados(self, ciclo_id: int) -> list[dict]: ...

    def get_dataset_segurometal(self, ciclo_id: int) -> list[dict]: ...

    def get_asiento_valores(self, ciclo_id: int) -> dict: ...

    def get_factura_valores(self, ciclo_id: int) -> dict: ...

    def get_factura_valores_batch(
        self,
        ciclo_ids: list[int],
    ) -> dict[int, dict]:
        """Valores crudos de la factura de cada ciclo en una sola consulta.

        Devuelve una fila por ciclo de `ciclo_ids` (mismos alias que
        `get_factura_valores`), con los importes en 0 y `nro_factura` vacío
        cuando el ciclo no tiene datos.
        """
        ...

    # setters
    def delete_dataset(self, cierre_id: int, planilla_id: int) -> None: ...

    def add(self, model: DatasetCreate) -> DatasetEntity: ...

    def update(self, model: DatasetEdit) -> DatasetEntity | None: ...


class UsuarioRepoPort(Protocol):
    def get_x_username(self, username: str) -> UsuarioEntity | None: ...

    def list_all(self) -> list[UsuarioEntity]: ...

    def add(self, model: UsuarioCreate) -> UsuarioEntity: ...

    def get_x_id(self, id: int) -> UsuarioEntity | None: ...

    def update_password(self, id: int, password_hash: str) -> UsuarioEntity | None: ...
