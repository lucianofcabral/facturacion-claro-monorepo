from fact_claro_api.domain.domain_enums import CondicionEnum, es_cobranza_segurometal
from fact_claro_api.domain.dto.create import (
    ConceptoCreate,
    LineaCreate,
    PlanCreate,
)
from fact_claro_api.domain.dto.edit import ConceptoEdit, LineaEdit, PlanEdit
from fact_claro_api.domain.entities import (
    CobranzaEntity,
    ConceptoEntity,
    LineaEntity,
    PlanEntity,
)
from fact_claro_api.domain.exceptions import (
    ConceptoNoEliminableError,
    ConceptoNoEncontradoError,
    ConceptoYaExisteError,
    LineaCondicionInvalidaError,
    LineaNoEliminableError,
    LineaNoEncontradaError,
    LineaYaExisteError,
    PlanNoEliminableError,
    PlanNoEncontradoError,
    PlanYaExisteError,
)
from fact_claro_api.domain.ports.uow import UnitOfWorkPort


class ListarConceptosUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[ConceptoEntity]:
        with self.uow as uow:
            return uow.conceptos.get_all()


class ListarPlanesUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[PlanEntity]:
        with self.uow as uow:
            return uow.planes.get_all()


class ListarLineasUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[LineaEntity]:
        with self.uow as uow:
            return uow.lineas.get_all()


class ListarCobranzasUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self) -> list[CobranzaEntity]:
        with self.uow as uow:
            return uow.cobranzas.get_all()


class CrearLineaUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, linea_nueva: LineaCreate) -> LineaEntity | None:
        with self.uow as uow:
            if uow.lineas.get_x_keys(nro_linea=linea_nueva.nro_linea):
                raise LineaYaExisteError(linea_nueva.nro_linea)
            if (
                linea_nueva.condicion == CondicionEnum.EMPLEADOS_SOLO_EXCEDENTES
                and linea_nueva.cobranza_id is not None
            ):
                cobranza = uow.cobranzas.get_x_id(linea_nueva.cobranza_id)
                if cobranza is not None and es_cobranza_segurometal(cobranza.cobranza):
                    raise LineaCondicionInvalidaError(nro_linea=linea_nueva.nro_linea)
            uow.lineas.add(linea_nueva)
            uow.commit()
            return uow.lineas.get_x_keys(nro_linea=linea_nueva.nro_linea)


class EditarLineaUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, linea_edit: LineaEdit) -> LineaEntity | None:
        with self.uow as uow:
            if not uow.lineas.get_x_id(linea_edit.id):
                raise LineaNoEncontradaError(str(linea_edit.id))
            uow.lineas.update(linea_edit)
            uow.commit()
            return uow.lineas.get_x_id(linea_edit.id)


class EliminarLineaUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, nro_linea: str) -> None:
        with self.uow as uow:
            if not uow.lineas.exists(nro_linea=nro_linea):
                return
            if uow.equipos.get_equipos(nro_linea=nro_linea):
                raise LineaNoEliminableError(nro_linea, "tiene equipos asociados")
            if uow.consumo_lineas.get_consumos(nro_linea=nro_linea):
                raise LineaNoEliminableError(nro_linea, "tiene consumos asociados")
            uow.lineas.delete_x_keys(nro_linea=nro_linea)
            uow.commit()


class CrearPlanUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, plan_nuevo: PlanCreate) -> PlanCreate | None:
        with self.uow as uow:
            if uow.planes.get_x_keys(id_plan=plan_nuevo.id_plan):
                raise PlanYaExisteError(plan_nuevo.id_plan)
            uow.planes.add(plan_nuevo)
            uow.commit()
            return uow.planes.get_x_keys(id_plan=plan_nuevo.id_plan)


class EditarPlanUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, plan_edit: PlanEdit) -> PlanCreate | None:
        with self.uow as uow:
            if not uow.planes.get_x_id(plan_edit.id):
                raise PlanNoEncontradoError(str(plan_edit.id))
            uow.planes.update(plan_edit)
            uow.commit()
            return uow.planes.get_x_id(plan_edit.id)


class EliminarPlanUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, id_plan: str) -> None:
        with self.uow as uow:
            if not uow.planes.exists(id_plan=id_plan):
                return
            if uow.consumo_lineas.get_consumos(id_plan=id_plan):
                raise PlanNoEliminableError(id_plan, "tiene consumos asociados")
            uow.planes.delete_x_keys(id_plan=id_plan)
            uow.commit()


class CrearConceptoUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, concepto_nuevo: ConceptoCreate) -> ConceptoCreate | None:
        with self.uow as uow:
            if uow.conceptos.get_x_keys(id_concepto=concepto_nuevo.id_concepto):
                raise ConceptoYaExisteError(concepto_nuevo.id_concepto)
            uow.conceptos.add(concepto_nuevo)
            uow.commit()
            return uow.conceptos.get_x_keys(id_concepto=concepto_nuevo.id_concepto)


class EditarConceptoUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, concepto_edit: ConceptoEdit) -> ConceptoCreate | None:
        with self.uow as uow:
            if not uow.conceptos.get_x_id(concepto_edit.id):
                raise ConceptoNoEncontradoError(str(concepto_edit.id))
            uow.conceptos.update(concepto_edit)
            uow.commit()
            return uow.conceptos.get_x_id(concepto_edit.id)


class EliminarConceptoUseCase:
    def __init__(self, uow: UnitOfWorkPort):
        self.uow: UnitOfWorkPort = uow

    def execute(self, id_concepto: str) -> None:
        with self.uow as uow:
            if not uow.conceptos.exists(id_concepto=id_concepto):
                return
            if uow.consumo_lineas.get_consumos(id_concepto=id_concepto):
                raise ConceptoNoEliminableError(id_concepto, "tiene consumos asociados")
            if uow.cargo_ciclos.get_cargos(id_concepto=id_concepto):
                raise ConceptoNoEliminableError(id_concepto, "tiene cargos asociados")
            uow.conceptos.delete_x_keys(id_concepto=id_concepto)
            uow.commit()
