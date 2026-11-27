"""Fake UnitOfWork in-memory para testear use cases sin Postgres.

No implementa todos los repos del Protocol: solo lo que catalogos.py,
equipos.py y documentos.py necesitan hoy. Se amplía a medida que se
testeen más use cases.
"""

from __future__ import annotations

from datetime import date

from fact_claro_api.domain.domain_enums import CondicionEnum
from fact_claro_api.domain.dto.consultas import EquipoResumen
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
    CicloEdit,
    CierreEdit,
    CobranzaEdit,
    ConceptoEdit,
    ConsumoLineaEdit,
    CuotaEquipoEdit,
    DatasetEdit,
    LineaEdit,
    PlanEdit,
    PlanillaEdit,
)
from fact_claro_api.domain.entities import (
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
from fact_claro_api.domain.exceptions import (
    CicloNoEncontradoError,
    CuotaEquipoNoEncontradaError,
    PlanillaNoEncontradaError,
)
from fact_claro_api.domain.ports.repositories import (
    ConsumoAgrupadoPorCicloPlan,
    ConsumoAgrupadoPorCicloPlanConcepto,
    ConsumoAgrupadoPorLinea,
    ConsumoAgrupadoPorLineaPlanConcepto,
)


class FakeLineaRepo:
    def __init__(self):
        self._por_id: dict[int, LineaEntity] = {}
        self._next_id = 1

    def get_x_id(self, id: int) -> LineaEntity | None:
        return self._por_id.get(id)

    def get_x_keys(self, nro_linea: str) -> LineaEntity | None:
        return next(
            (ll for ll in self._por_id.values() if ll.nro_linea == nro_linea), None
        )

    def get_all(self) -> list[LineaEntity]:
        return list(self._por_id.values())

    def seed(
        self,
        nro_linea: str,
        cobranza: CobranzaEntity | None = None,
        condicion: CondicionEnum | None = None,
        suspendida: bool = False,
        active: bool = True,
    ) -> LineaEntity:
        entity = LineaEntity(
            id=self._next_id,
            nro_linea=nro_linea,
            cobranza=cobranza,
            condicion=condicion,
            suspendida=suspendida,
            active=active,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def contar_sin_cobranza(self) -> int:
        return sum(1 for linea in self._por_id.values() if linea.cobranza is None)

    def contar_sin_condicion(self) -> int:
        return sum(1 for linea in self._por_id.values() if linea.condicion is None)

    def listar_sin_cobranza(self) -> list[str]:
        return sorted(
            linea.nro_linea for linea in self._por_id.values() if linea.cobranza is None
        )

    def listar_sin_condicion(self) -> list[str]:
        return sorted(
            linea.nro_linea
            for linea in self._por_id.values()
            if linea.condicion is None
        )

    def exists(self, nro_linea: str) -> bool:
        return self.get_x_keys(nro_linea) is not None

    def add(self, model: LineaCreate) -> LineaEntity:
        entity = LineaEntity(
            id=self._next_id,
            nro_linea=model.nro_linea,
            propietario=model.propietario,
            usuario=model.usuario,
            obs=model.obs,
            suspendida=model.suspendida,
            active=model.active,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def update(self, model: LineaEdit) -> LineaEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            data[campo] = getattr(model, campo)
        actualizado = LineaEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado

    def delete_x_keys(self, nro_linea: str) -> None:
        actual = self.get_x_keys(nro_linea)
        if actual is not None:
            del self._por_id[actual.id]


class FakePlanRepo:
    def __init__(self):
        self._por_id: dict[int, PlanEntity] = {}
        self._next_id = 1

    def get_x_id(self, id: int) -> PlanEntity | None:
        return self._por_id.get(id)

    def get_x_keys(self, id_plan: str) -> PlanEntity | None:
        return next((p for p in self._por_id.values() if p.id_plan == id_plan), None)

    def get_all(self) -> list[PlanEntity]:
        return list(self._por_id.values())

    def contar_sin_descripcion(self) -> int:
        return sum(1 for p in self._por_id.values() if p.descripcion is None)

    def listar_sin_descripcion(self) -> list[str]:
        return sorted(p.id_plan for p in self._por_id.values() if p.descripcion is None)

    def exists(self, id_plan: str) -> bool:
        return self.get_x_keys(id_plan) is not None

    def add(self, model: PlanCreate) -> PlanEntity:
        entity = PlanEntity(
            id=self._next_id,
            id_plan=model.id_plan,
            descripcion=model.descripcion,
            tipo_plan=model.tipo_plan,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def update(self, model: PlanEdit) -> PlanEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            data[campo] = getattr(model, campo)
        actualizado = PlanEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado

    def delete_x_keys(self, id_plan: str) -> None:
        actual = self.get_x_keys(id_plan)
        if actual is not None:
            del self._por_id[actual.id]


class FakeConceptoRepo:
    def __init__(self):
        self._por_id: dict[int, ConceptoEntity] = {}
        self._next_id = 1

    def get_x_id(self, id: int) -> ConceptoEntity | None:
        return self._por_id.get(id)

    def get_x_keys(self, id_concepto: str) -> ConceptoEntity | None:
        return next(
            (c for c in self._por_id.values() if c.id_concepto == id_concepto), None
        )

    def get_all(self) -> list[ConceptoEntity]:
        return list(self._por_id.values())

    def contar_sin_descripcion(self) -> int:
        return sum(1 for c in self._por_id.values() if c.concepto is None)

    def listar_sin_descripcion(self) -> list[str]:
        return sorted(
            c.id_concepto for c in self._por_id.values() if c.concepto is None
        )

    def contar_sin_tipo(self) -> int:
        return sum(1 for c in self._por_id.values() if c.tipo_concepto is None)

    def listar_sin_tipo(self) -> list[str]:
        return sorted(
            c.id_concepto for c in self._por_id.values() if c.tipo_concepto is None
        )

    def exists(self, id_concepto: str) -> bool:
        return self.get_x_keys(id_concepto) is not None

    def add(self, model: ConceptoCreate) -> ConceptoEntity:
        entity = ConceptoEntity(
            id=self._next_id,
            id_concepto=model.id_concepto,
            concepto=model.descripcion,
            tipo_concepto=model.tipo_concepto,
            extra_factura=model.extra_factura,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def update(self, model: ConceptoEdit) -> ConceptoEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            # El DTO de edición usa el mismo nombre que la columna del ORM
            # (descripcion), la entidad lo expone como concepto.
            attr = "concepto" if campo == "descripcion" else campo
            data[attr] = getattr(model, campo)
        actualizado = ConceptoEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado

    def delete_x_keys(self, id_concepto: str) -> None:
        actual = self.get_x_keys(id_concepto)
        if actual is not None:
            del self._por_id[actual.id]


class FakeCicloRepo:
    """Fake en memoria de CicloRepoPort. anio_mes = anio*100 + mes.
    get_amhasta calcula el aniomes n meses después (misma lógica aritmética
    que sql_ciclo_repo.py)."""

    def __init__(self, documento_repo: FakeDocumentoRepo | None = None):
        self._ciclos: dict[int, CicloEntity] = {}
        self._next_id = 1
        self._documentos = documento_repo
        self.consumo_repo: FakeConsumoLineaRepo | None = None
        self._lineas_por_ciclo: dict[int, int] = {}
        self._documentos_por_ciclo: dict[int, int] = {}
        self._cuotas_por_ciclo: dict[int, int] = {}

    def seed_lineas(self, ciclo_id: int, cant: int) -> None:
        self._lineas_por_ciclo[ciclo_id] = cant

    def seed_documentos(self, ciclo_id: int, cant: int) -> None:
        self._documentos_por_ciclo[ciclo_id] = cant

    def seed_cuotas(self, ciclo_id: int, cant: int) -> None:
        self._cuotas_por_ciclo[ciclo_id] = cant

    def seed(
        self,
        anio: int,
        mes: int,
        nombre_corto: str | None = None,
        nombre_largo: str | None = None,
        fecha_inicio: date | None = None,
        fecha_fin: date | None = None,
    ) -> CicloEntity:
        if nombre_corto is None:
            nombre_corto = f"{anio}-{mes:02d}"
        if nombre_largo is None:
            nombre_largo = f"{anio}-{mes:02d}"
        ciclo = CicloEntity(
            id=self._next_id,
            anio=anio,
            mes=mes,
            anio_mes=anio * 100 + mes,
            nombre_corto=nombre_corto,
            nombre_largo=nombre_largo,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
        )
        self._ciclos[self._next_id] = ciclo
        self._next_id += 1
        return ciclo

    def add(self, model: CicloCreate) -> CicloEntity:
        ciclo = CicloEntity(
            id=self._next_id,
            anio=model.anio,
            mes=model.mes,
            anio_mes=model.anio_mes,
            nombre_corto=model.nombre_corto,
            nombre_largo=model.nombre_largo,
            fecha_inicio=model.fecha_inicio,
            fecha_fin=model.fecha_fin,
        )
        self._ciclos[self._next_id] = ciclo
        self._next_id += 1
        return ciclo

    def get_x_id(self, id: int) -> CicloEntity | None:
        return self._ciclos.get(id)

    def get_x_keys(self, anio: int, mes: int) -> CicloEntity | None:
        return next(
            (c for c in self._ciclos.values() if c.anio == anio and c.mes == mes), None
        )

    def get_x_ids(self, ids: list[int]) -> list[CicloEntity]:
        buscados = set(ids)
        return [c for cid, c in self._ciclos.items() if cid in buscados]

    def get_x_keys_batch(
        self,
        keys: list[tuple[int, int]],
    ) -> list[CicloEntity]:
        buscados = set(keys)
        return [c for c in self._ciclos.values() if (c.anio, c.mes) in buscados]

    def get_consumos(
        self,
        anio: int,
        mes: int,
        nro_linea: str | None = None,
        cod_cobranza: str | None = None,
        tipo_concepto=None,
        condicion=None,
    ) -> list[ConsumoLineaEntity]:
        if self.consumo_repo is None:
            return []
        consumos = self.consumo_repo.get_consumos(
            anio=anio, mes=mes, nro_linea=nro_linea
        )
        if cod_cobranza is not None:
            consumos = [
                c
                for c in consumos
                if c.linea.cobranza is not None
                and c.linea.cobranza.cod_cobranza == cod_cobranza
            ]
        if condicion is not None:
            consumos = [c for c in consumos if c.linea.condicion == condicion]
        return consumos

    def get_documentos(self, anio: int, mes: int) -> list[DocumentoEntity]:
        ciclo = self.get_x_keys(anio, mes)
        if ciclo is None or self._documentos is None:
            return []
        return self._documentos.get_x_ciclo(ciclo.id)

    def get_amhasta(self, anio: int, mes: int, n: int) -> int:
        total_meses = anio * 12 + (mes - 1) + n
        anio_final, mes_final = divmod(total_meses, 12)
        return anio_final * 100 + (mes_final + 1)

    def listar_todos(
        self,
        offset: int,
        limit: int,
        solo_con_facturas: bool = True,
    ) -> tuple[int, list[CicloEntity]]:
        candidatos = self._ciclos.values()
        if solo_con_facturas:
            candidatos = [c for c in candidatos if c.id in self._lineas_por_ciclo]
        ordenados = sorted(candidatos, key=lambda c: c.anio_mes, reverse=True)
        return len(ordenados), ordenados[offset : offset + limit]

    def contar_lineas(self, ciclo_ids: list[int]) -> dict[int, int]:
        return {cid: self._lineas_por_ciclo.get(cid, 0) for cid in ciclo_ids}

    def contar_documentos(self, ciclo_ids: list[int]) -> dict[int, int]:
        return {cid: self._documentos_por_ciclo.get(cid, 0) for cid in ciclo_ids}

    def contar_cuotas(self, ciclo_ids: list[int]) -> dict[int, int]:
        return {cid: self._cuotas_por_ciclo.get(cid, 0) for cid in ciclo_ids}

    def update(self, model: CicloEdit) -> CicloEntity:
        actual = self._ciclos.get(model.id)
        if actual is None:
            # CicloNoEncontradoError exige (anio, mes); con solo el id no
            # tenemos valores reales: se usa un centinela documentado.
            raise CicloNoEncontradoError(0, 0)
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            data[campo] = getattr(model, campo)
        actualizado = CicloEntity(**data)
        self._ciclos[model.id] = actualizado
        return actualizado


class FakeCobranzaRepo:
    def __init__(self):
        self._por_id: dict[int, CobranzaEntity] = {}
        self._next_id = 1
        self._lineas: dict[str, list[LineaEntity]] = {}
        self._cuotas: dict[str, list[CuotaEquipoEntity]] = {}
        self._equipos: dict[str, list[EquipoEntity]] = {}

    def get_x_id(self, id: int) -> CobranzaEntity | None:
        return self._por_id.get(id)

    def get_x_keys(self, cod_cobranza: str) -> CobranzaEntity | None:
        return next(
            (c for c in self._por_id.values() if c.cod_cobranza == cod_cobranza), None
        )

    def get_all(self) -> list[CobranzaEntity]:
        return list(self._por_id.values())

    def get_lineas(self, cod_cobranza: str) -> list[LineaEntity]:
        return self._lineas.get(cod_cobranza, [])

    def get_equipos(self, cod_cobranza: str) -> list[EquipoEntity]:
        return self._equipos.get(cod_cobranza, [])

    def get_cuotas_equipos(self, cod_cobranza: str) -> list[CuotaEquipoEntity]:
        return self._cuotas.get(cod_cobranza, [])

    def contar_lineas_por_cobranza(self, cod_cobranzas: list[str]) -> dict[str, int]:
        return {
            cod: len(self._lineas[cod])
            for cod in cod_cobranzas
            if self._lineas.get(cod)
        }

    def contar_cuotas_pendientes_por_cobranza(
        self,
        cod_cobranzas: list[str],
        ciclos_cerrados: list[int],
    ) -> dict[str, int]:
        cerrados = set(ciclos_cerrados)
        pendientes: dict[str, int] = {}
        for cod in cod_cobranzas:
            cantidad = sum(
                1
                for cuota in self._cuotas.get(cod, [])
                if cuota.ciclo.id not in cerrados
            )
            if cantidad:
                pendientes[cod] = cantidad
        return pendientes

    def seed(self, cod_cobranza: str, descripcion: str | None = None) -> CobranzaEntity:
        cobranza = CobranzaEntity(
            id=self._next_id,
            cod_cobranza=cod_cobranza,
            cobranza=descripcion or cod_cobranza,
        )
        self._por_id[self._next_id] = cobranza
        self._next_id += 1
        return cobranza

    def seed_linea(
        self, cod_cobranza: str, nro_linea: str, suspendida: bool | None = False
    ) -> LineaEntity:
        linea = LineaEntity(
            id=self._next_id,
            nro_linea=nro_linea,
            cobranza=self.get_x_keys(cod_cobranza),
            suspendida=suspendida,
        )
        self._lineas.setdefault(cod_cobranza, []).append(linea)
        self._next_id += 1
        return linea

    def seed_cuota(
        self,
        cod_cobranza: str,
        ciclo: CicloEntity,
        nro_cuota: int = 1,
        condicion: CondicionEnum | None = None,
        cant_cuotas: int | None = None,
    ) -> CuotaEquipoEntity:
        lineas = self._lineas.get(cod_cobranza, [])
        linea = lineas[0] if lineas else self.seed_linea(cod_cobranza, "0000000001")
        equipo = EquipoEntity(
            id=self._next_id,
            linea=linea,
            descripcion="equipo",
            aniomes_primera_cuota=202501,
            cant_cuotas=cant_cuotas,
        )
        cuota = CuotaEquipoEntity(
            equipo=equipo,
            ciclo=ciclo,
            nro_cuota=nro_cuota,
            condicion=condicion,
            monto_cuota_neto=100.0,
            monto_cuota_impuestos=21.0,
            monto_cuota_bruto=121.0,
        )
        self._cuotas.setdefault(cod_cobranza, []).append(cuota)
        self._next_id += 1
        return cuota

    def seed_equipo(
        self,
        cod_cobranza: str,
        nro_linea: str = "0000000001",
        descripcion: str = "equipo",
        condicion: CondicionEnum | None = None,
        cant_cuotas: int | None = None,
        aniomes_primera_cuota: int = 202501,
        valor_bruto: float | None = None,
    ) -> EquipoEntity:
        linea = self.seed_linea(cod_cobranza, nro_linea)
        equipo = EquipoEntity(
            id=self._next_id,
            linea=linea,
            descripcion=descripcion,
            cobranza=self.get_x_keys(cod_cobranza),
            condicion=condicion,
            aniomes_primera_cuota=aniomes_primera_cuota,
            cant_cuotas=cant_cuotas,
            valor_equipo_bruto=valor_bruto,
        )
        self._equipos.setdefault(cod_cobranza, []).append(equipo)
        self._next_id += 1
        return equipo

    def add(self, model: CobranzaCreate) -> CobranzaEntity:
        entity = CobranzaEntity(
            id=self._next_id,
            cod_cobranza=model.cod_cobranza,
            cobranza=model.descripcion,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def delete_x_id(self, id: int) -> None:
        self._por_id.pop(id, None)

    def delete_x_keys(self, cod_cobranza: str) -> None:
        actual = self.get_x_keys(cod_cobranza)
        if actual is not None:
            del self._por_id[actual.id]

    def update(self, model: CobranzaEdit) -> CobranzaEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            # El DTO de edición usa el mismo nombre que la columna del ORM
            # (descripcion), la entidad lo expone como cobranza.
            attr = "cobranza" if campo == "descripcion" else campo
            data[attr] = getattr(model, campo)
        actualizado = CobranzaEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado


class FakeCierreRepo:
    def __init__(self, ciclo_repo: FakeCicloRepo | None = None):
        self.ciclo_repo = ciclo_repo
        self._por_id: dict[int, CierreEntity] = {}
        self._next_id = 1

    def get_cierre_x_id(self, id: int) -> CierreEntity | None:
        return self._por_id.get(id)

    def get_cierre_vigente(self, ciclo_id: int) -> CierreEntity | None:
        return next(
            (c for c in self._por_id.values() if c.vigente and c.ciclo.id == ciclo_id),
            None,
        )

    def get_cierres_vigentes(self, ciclo_ids: list[int]) -> dict[int, CierreEntity]:
        # Mismo criterio que get_cierre_vigente: el primero que aparece en el
        # repo (la base no permite dos vigentes por ciclo).
        ids = set(ciclo_ids)
        vigentes: dict[int, CierreEntity] = {}
        for cierre in self._por_id.values():
            ciclo = cierre.ciclo
            if cierre.vigente and ciclo is not None and ciclo.id in ids:
                vigentes.setdefault(ciclo.id, cierre)
        return vigentes

    def get_cierres(
        self,
        anio: int | None = None,
        mes: int | None = None,
        vigente: bool | None = None,
    ) -> list[CierreEntity]:
        return [
            c
            for c in self._por_id.values()
            if (anio is None or c.ciclo.anio == anio)
            and (mes is None or c.ciclo.mes == mes)
            and (vigente is None or c.vigente == vigente)
        ]

    def get_cierres_x_ciclo(self, ciclo_id: int) -> list[CierreEntity]:
        # Mismo orden que el adapter: más reciente primero (id DESC).
        return sorted(
            (c for c in self._por_id.values() if c.ciclo.id == ciclo_id),
            key=lambda c: c.id,
            reverse=True,
        )

    def seed(self, ciclo: CicloEntity, vigente: bool = True) -> CierreEntity:
        cierre = CierreEntity(
            id=self._next_id,
            ciclo=ciclo,
            vigente=vigente,
        )
        self._por_id[self._next_id] = cierre
        self._next_id += 1
        return cierre

    def add(self, model: CierreCreate) -> CierreEntity:
        ciclo = self.ciclo_repo.get_x_id(model.ciclo_id) if self.ciclo_repo else None
        cierre = CierreEntity(
            id=self._next_id,
            ciclo=ciclo,
            fecha_cierre=model.fecha_cierre,
            vigente=model.vigente,
        )
        self._por_id[self._next_id] = cierre
        self._next_id += 1
        return cierre

    def update(self, model: CierreEdit) -> CierreEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            data[campo] = getattr(model, campo)
        actualizado = CierreEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado

    def delete_x_id(self, id: int) -> None:
        self._por_id.pop(id, None)


class FakePlanillaRepo:
    def __init__(self):
        self._por_id: dict[int, PlanillaEntity] = {}
        self._next_id = 1

    def seed(self, planilla: PlanillaEntity) -> PlanillaEntity:
        self._por_id[planilla.id] = planilla
        self._next_id = max(self._next_id, planilla.id + 1)
        return planilla

    def get_plantilla_x_id(self, plantilla_id: int) -> PlanillaEntity | None:
        return self._por_id.get(plantilla_id)

    def get_plantillas(
        self, nombre_like: str = "", descripcion_like: str = ""
    ) -> list[PlanillaEntity]:
        nombre = nombre_like.lower()
        descripcion = descripcion_like.lower()
        return [
            p
            for p in self._por_id.values()
            if (not nombre_like or nombre in p.nombre.lower())
            and (not descripcion_like or descripcion in (p.descripcion or "").lower())
        ]

    def add(self, model: PlanillaCreate) -> PlanillaEntity:
        planilla = PlanillaEntity(
            id=self._next_id,
            nombre=model.nombre,
            descripcion=model.descripcion,
        )
        self._por_id[self._next_id] = planilla
        self._next_id += 1
        return planilla

    def update(self, model: PlanillaEdit) -> PlanillaEntity:
        actual = self._por_id.get(model.id)
        if actual is None:
            raise PlanillaNoEncontradaError(model.id)
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            data[campo] = getattr(model, campo)
        actualizado = PlanillaEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado


class FakeDatasetRepo:
    def __init__(
        self,
        cierres: FakeCierreRepo | None = None,
        planillas: FakePlanillaRepo | None = None,
    ):
        self.cierres = cierres
        self.planillas = planillas
        self._por_clave: dict[tuple[int, int], DatasetEntity] = {}
        self._filas_general: list[dict] = []
        self._filas_cobranza: list[dict] = []
        self._filas_concejo: list[dict] = []
        self._filas_empleados: list[dict] = []
        self._filas_segurometal: list[dict] = []
        self._filas_productores_otros: list[dict] = []
        self._asiento_valores: dict = {}
        self._factura_valores: dict = {}
        self._factura_valores_por_ciclo: dict[int, dict] = {}

    def seed(self, filas: list[dict]) -> None:
        self._filas_general = filas

    def seed_cobranza(self, filas: list[dict]) -> None:
        self._filas_cobranza = filas

    def seed_concejo(self, filas: list[dict]) -> None:
        self._filas_concejo = filas

    def seed_empleados(self, filas: list[dict]) -> None:
        self._filas_empleados = filas

    def seed_segurometal(self, filas: list[dict]) -> None:
        self._filas_segurometal = filas

    def seed_productores_otros(self, filas: list[dict]) -> None:
        self._filas_productores_otros = filas

    def seed_asiento(self, valores: dict) -> None:
        self._asiento_valores = dict(valores)

    def get_asiento_valores(self, ciclo_id: int) -> dict:
        return dict(self._asiento_valores)

    def seed_factura(self, valores: dict, ciclo_id: int | None = None) -> None:
        """Siembra los valores de la factura.

        Sin `ciclo_id` el valor es el default de todo ciclo; con `ciclo_id`
        solo aplica a ese ciclo (permite distinguir ciclos en un batch).
        """
        if ciclo_id is None:
            self._factura_valores = dict(valores)
        else:
            self._factura_valores_por_ciclo[ciclo_id] = dict(valores)

    def get_factura_valores(self, ciclo_id: int) -> dict:
        return dict(
            self._factura_valores_por_ciclo.get(ciclo_id, self._factura_valores)
        )

    def get_factura_valores_batch(self, ciclo_ids: list[int]) -> dict[int, dict]:
        return {ciclo_id: self.get_factura_valores(ciclo_id) for ciclo_id in ciclo_ids}

    def get_dataset_general(self, ciclo_id: int) -> list[dict]:
        return [dict(fila) for fila in self._filas_general]

    def get_dataset_cobranza(self, ciclo_id: int) -> list[dict]:
        return [dict(fila) for fila in self._filas_cobranza]

    def get_dataset_productores_otros(self, ciclo_id: int) -> list[dict]:
        return [dict(fila) for fila in self._filas_productores_otros]

    def get_dataset_concejo(self, ciclo_id: int) -> list[dict]:
        return [dict(fila) for fila in self._filas_concejo]

    def get_dataset_empleados(self, ciclo_id: int) -> list[dict]:
        return [dict(fila) for fila in self._filas_empleados]

    def get_dataset_segurometal(self, ciclo_id: int) -> list[dict]:
        return [dict(fila) for fila in self._filas_segurometal]

    def get_dataset_x_id(
        self, cierre_id: int, planilla_id: int
    ) -> DatasetEntity | None:
        return self._por_clave.get((cierre_id, planilla_id))

    def contar_datasets_por_cierre(self, cierre_ids: list[int]) -> dict[int, int]:
        ids = set(cierre_ids)
        conteo: dict[int, int] = {}
        for cierre_id, _planilla_id in self._por_clave:
            if cierre_id in ids:
                conteo[cierre_id] = conteo.get(cierre_id, 0) + 1
        return conteo

    def get_datasets(
        self,
        anio: int | None = None,
        mes: int | None = None,
        cierre_id: int | None = None,
        planilla_id: int | None = None,
        vigente: bool | None = None,
    ) -> list[DatasetEntity]:
        result = []
        for (dataset_cierre_id, dataset_planilla_id), dataset in self._por_clave.items():
            if cierre_id is not None and dataset_cierre_id != cierre_id:
                continue
            if planilla_id is not None and dataset_planilla_id != planilla_id:
                continue
            cierre = dataset.cierre
            if vigente is not None and (cierre is None or cierre.vigente != vigente):
                continue
            if anio is not None and (cierre is None or cierre.ciclo.anio != anio):
                continue
            if mes is not None and (cierre is None or cierre.ciclo.mes != mes):
                continue
            result.append(dataset)
        return result

    def add(self, model: DatasetCreate) -> DatasetEntity:
        cierre = self.cierres.get_cierre_x_id(model.cierre_id) if self.cierres else None
        planilla = (
            self.planillas.get_plantilla_x_id(model.planilla_id)
            if self.planillas
            else None
        )
        dataset = DatasetEntity(
            cierre=cierre,
            planilla=planilla,
            datos=model.datos,
        )
        self._por_clave[(model.cierre_id, model.planilla_id)] = dataset
        return dataset

    def delete_dataset(self, cierre_id: int, planilla_id: int) -> None:
        self._por_clave.pop((cierre_id, planilla_id), None)

    def update(self, model: DatasetEdit) -> DatasetEntity | None:
        actual = self._por_clave.get((model.cierre_id, model.planilla_id))
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo in ("cierre_id", "planilla_id"):
                continue
            data[campo] = getattr(model, campo)
        actualizado = DatasetEntity(**data)
        self._por_clave[(model.cierre_id, model.planilla_id)] = actualizado
        return actualizado


class FakeEquipoRepo:
    def __init__(self, linea_repo=None, cobranza_repo=None):
        self._por_id: dict[int, EquipoEntity] = {}
        self._next_id = 1
        self.linea_repo = linea_repo
        self.cobranza_repo = cobranza_repo
        self.cuota_repo: FakeCuotaEquipoRepo | None = None

    def get_x_id(self, id: int) -> EquipoEntity | None:
        return self._por_id.get(id)

    def get_equipos(self, nro_linea: str | None = None, **kwargs) -> list:
        if nro_linea is None:
            return list(self._por_id.values())
        return [
            e
            for e in self._por_id.values()
            if e.linea is not None and e.linea.nro_linea == nro_linea
        ]

    def get_equipos_resumen(
        self,
        nro_linea_like: str | None = None,
        descripcion_like: str | None = None,
        aniomes_primera_cuota: int | None = None,
    ) -> list[EquipoResumen]:
        resumenes = []
        for equipo in self._por_id.values():
            if aniomes_primera_cuota is not None and (
                equipo.aniomes_primera_cuota != aniomes_primera_cuota
            ):
                continue
            if nro_linea_like is not None:
                nro = equipo.linea.nro_linea if equipo.linea else ""
                if nro_linea_like.lower() not in nro.lower():
                    continue
            if (
                descripcion_like is not None
                and descripcion_like.lower() not in (equipo.descripcion or "").lower()
            ):
                continue
            valor_cuota_bruto = None
            if self.cuota_repo is not None:
                for cuota in self.cuota_repo.get_cuotas(equipo_id=equipo.id):
                    if cuota.nro_cuota == 1:
                        valor_cuota_bruto = float(cuota.monto_cuota_bruto)
                        break
            resumenes.append(
                EquipoResumen(
                    id=equipo.id,
                    nro_linea=equipo.linea.nro_linea if equipo.linea else "",
                    descripcion=equipo.descripcion or "",
                    valor_bruto=(
                        float(equipo.valor_equipo_bruto)
                        if equipo.valor_equipo_bruto is not None
                        else None
                    ),
                    valor_cuota_bruto=valor_cuota_bruto,
                    aniomes_primera_cuota=equipo.aniomes_primera_cuota,
                )
            )
        return resumenes

    def seed(
        self,
        linea: LineaEntity,
        cobranza: CobranzaEntity | None = None,
        condicion: CondicionEnum | None = None,
        nro_serie: str | None = None,
        descripcion: str = "Equipo",
        aniomes_primera_cuota: int = 202501,
    ) -> EquipoEntity:
        entity = EquipoEntity(
            id=self._next_id,
            linea=linea,
            descripcion=descripcion,
            nro_serie=nro_serie,
            cobranza=cobranza,
            condicion=condicion,
            aniomes_primera_cuota=aniomes_primera_cuota,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def contar_sin_cobranza(self) -> int:
        return sum(1 for equipo in self._por_id.values() if equipo.cobranza is None)

    def contar_sin_condicion(self) -> int:
        return sum(1 for equipo in self._por_id.values() if equipo.condicion is None)

    def listar_sin_cobranza(self) -> list[str]:
        return sorted(
            (equipo.nro_serie or str(equipo.id))
            for equipo in self._por_id.values()
            if equipo.cobranza is None
        )

    def listar_sin_condicion(self) -> list[str]:
        return sorted(
            (equipo.nro_serie or str(equipo.id))
            for equipo in self._por_id.values()
            if equipo.condicion is None
        )

    def add(self, model: EquipoCreate) -> EquipoEntity:
        # Resolver la linea si existe linea_id
        linea = None
        if model.linea_id and self.linea_repo:
            linea = self.linea_repo.get_x_id(model.linea_id)

        # Resolver cobranza si existe cobranza_id
        cobranza = None
        if model.cobranza_id and self.cobranza_repo:
            cobranza = self.cobranza_repo.get_x_id(model.cobranza_id)

        entity = EquipoEntity(
            id=self._next_id,
            linea=linea,
            descripcion=model.descripcion,
            nro_serie=model.nro_serie,
            cobranza=cobranza,
            condicion=model.condicion,
            aniomes_primera_cuota=model.aniomes_primera_cuota,
            valor_equipo_neto=model.valor_equipo_neto,
            valor_equipo_impuestos=model.valor_equipo_impuestos,
            valor_equipo_bruto=model.valor_equipo_bruto,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def update(self, model) -> EquipoEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo == "id":
                continue
            data[campo] = getattr(model, campo)
        actualizado = EquipoEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado

    def set_directo(self, equipo: EquipoEntity) -> None:
        """Helper de test: inyectar un equipo ya armado (con cobranza,
        condicion, etc.) sin pasar por add()."""
        self._por_id[equipo.id] = equipo


class FakeCuotaEquipoRepo:
    """Fake en memoria de CuotaEquipoRepoPort.

    Guarda `CuotaEquipoEntity` completas (con equipo y ciclo resueltos) por
    clave `(equipo_id, ciclo_id)`, que es el PK lógico de la tabla. `update`
    sólo muta los campos presentes en `model_fields_set`, igual que el
    adapter SQLAlchemy; si la cuota no existe levanta
    `CuotaEquipoNoEncontradaError` (mismo contrato que el adapter).
    """

    def __init__(
        self,
        equipo_repo: FakeEquipoRepo | None = None,
        ciclo_repo: FakeCicloRepo | None = None,
    ):
        self.equipo_repo = equipo_repo
        self.ciclo_repo = ciclo_repo
        self._por_clave: dict[tuple[int, int], CuotaEquipoEntity] = {}

    def get_cuotas(self, equipo_id: int | None = None, **kwargs) -> list:
        anio = kwargs.get("anio")
        mes = kwargs.get("mes")
        nro_linea = kwargs.get("nro_linea")
        cod_cobranza = kwargs.get("cod_cobranza")
        resultado = list(self._por_clave.values())
        if equipo_id is not None:
            resultado = [
                cuota
                for (equipo, _ciclo), cuota in self._por_clave.items()
                if equipo == equipo_id
            ]
        if anio is not None:
            resultado = [c for c in resultado if c.ciclo.anio == anio]
        if mes is not None:
            resultado = [c for c in resultado if c.ciclo.mes == mes]
        if nro_linea is not None:
            resultado = [
                c for c in resultado if c.equipo.linea.nro_linea == nro_linea
            ]
        if cod_cobranza is not None:
            resultado = [
                c
                for c in resultado
                if c.equipo.cobranza is not None
                and c.equipo.cobranza.cod_cobranza == cod_cobranza
            ]
        return resultado

    def get_x_id(self, equipo_id: int, ciclo_id: int) -> CuotaEquipoEntity | None:
        return self._por_clave.get((equipo_id, ciclo_id))

    def exists(self, equipo_id: int, ciclo_id: int) -> bool:
        return (equipo_id, ciclo_id) in self._por_clave

    def add(self, model: CuotaEquipoCreate) -> CuotaEquipoEntity:
        equipo = (
            self.equipo_repo.get_x_id(model.equipo_id) if self.equipo_repo else None
        )
        ciclo = self.ciclo_repo.get_x_id(model.ciclo_id) if self.ciclo_repo else None
        entity = CuotaEquipoEntity(
            equipo=equipo,
            ciclo=ciclo,
            nro_cuota=model.nro_cuota,
            monto_cuota_neto=float(model.monto_cuota_neto),
            monto_cuota_impuestos=float(model.monto_cuota_impuestos),
            monto_cuota_bruto=float(model.monto_cuota_bruto),
        )
        self._por_clave[(model.equipo_id, model.ciclo_id)] = entity
        return entity

    def update(self, model: CuotaEquipoEdit) -> CuotaEquipoEntity:
        actual = self._por_clave.get((model.equipo_id, model.ciclo_id))
        if actual is None:
            raise CuotaEquipoNoEncontradaError(model.equipo_id, model.ciclo_id)
        cambios = {
            campo: getattr(model, campo)
            for campo in model.model_fields_set
            if campo not in ("equipo_id", "ciclo_id")
        }
        actualizado = actual.model_copy(update=cambios)
        self._por_clave[(model.equipo_id, model.ciclo_id)] = actualizado
        return actualizado

    def delete_x_id(self, equipo_id: int, ciclo_id: int) -> None:
        self._por_clave.pop((equipo_id, ciclo_id), None)


class FakeDocumentoRepo:
    def __init__(self):
        self._por_hash: dict[str, DocumentoEntity] = {}

    def get_x_hash(self, document_hash: str) -> DocumentoEntity | None:
        return self._por_hash.get(document_hash)

    def get_x_ciclo(self, ciclo_id: int) -> list[DocumentoEntity]:
        return [d for d in self._por_hash.values() if d.ciclo_id == ciclo_id]

    def get_x_cierre(self, cierre_id: int) -> list[DocumentoEntity]:
        return [d for d in self._por_hash.values() if d.cierre_id == cierre_id]

    def contar_documentos_por_cierre(self, cierre_ids: list[int]) -> dict[int, int]:
        ids = set(cierre_ids)
        conteo: dict[int, int] = {}
        for documento in self._por_hash.values():
            if documento.cierre_id in ids:
                conteo[documento.cierre_id] = conteo.get(documento.cierre_id, 0) + 1
        return conteo

    def delete_x_hash(self, document_hash: str) -> None:
        self._por_hash.pop(document_hash, None)

    def exists(self, document_hash: str) -> bool:
        return document_hash in self._por_hash

    def add(self, model: DocumentoCreate) -> DocumentoEntity:
        entity = DocumentoEntity(
            document_hash=model.document_hash,
            ciclo_id=model.ciclo_id,
            cierre_id=model.cierre_id,
            tipo=model.tipo,
            nombre=model.nombre,
            tamanio=model.tamanio,
            contenido=model.contenido,
            mime=model.mime,
            descripcion=model.descripcion,
        )
        self._por_hash[model.document_hash] = entity
        return entity


class FakeFacturaRepo:
    """Facturas en memoria, con get-or-create por (nro_factura, ciclo_id)."""

    def __init__(self, ciclo_repo: FakeCicloRepo | None = None):
        self.ciclo_repo = ciclo_repo
        self._por_id: dict[int, FacturaEntity] = {}
        self._next_id = 1

    def get_x_keys(self, nro_factura: str, ciclo_id: int) -> FacturaEntity | None:
        return next(
            (
                f
                for f in self._por_id.values()
                if f.nro_factura == nro_factura and f.ciclo.id == ciclo_id
            ),
            None,
        )

    def exists_x_ciclo(self, ciclo_id: int) -> bool:
        return any(
            f.ciclo is not None and f.ciclo.id == ciclo_id
            for f in self._por_id.values()
        )

    def add(self, model: FacturaCreate) -> FacturaEntity:
        ciclo = self.ciclo_repo.get_x_id(model.ciclo_id) if self.ciclo_repo else None
        entity = FacturaEntity(
            id=self._next_id,
            ciclo=ciclo,
            nro_factura=model.nro_factura,
            tipo_factura=model.tipo_factura,
            fecha_emision=model.fecha_emision,
            fecha_vencimiento=model.fecha_vencimiento,
        )
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def delete_many_by_ciclo(self, ciclo_id: int) -> None:
        ids = [
            f.id for f in self._por_id.values() if f.ciclo and f.ciclo.id == ciclo_id
        ]
        for id_ in ids:
            del self._por_id[id_]


class FakeConsumoLineaRepo:
    """Registra los ConsumoLineaCreate agregados (add real) y conserva el
    mecanismo `relaciones` que usan los tests de catalogos para simular
    consumos asociados a una linea/concepto. Además guarda en memoria
    (seed) las ConsumoLineaEntity completas para los use cases que
    leen/actualizan consumos por id."""

    def __init__(self, factura_repo: FakeFacturaRepo | None = None):
        self.factura_repo = factura_repo
        self.creados: list[ConsumoLineaCreate] = []
        self.relaciones: dict[str, list] = {}
        self._por_id: dict[int, ConsumoLineaEntity] = {}

    def seed(self, entity: ConsumoLineaEntity) -> ConsumoLineaEntity:
        self._por_id[entity.id] = entity
        return entity

    def get_x_id(self, id: int) -> ConsumoLineaEntity | None:
        return self._por_id.get(id)

    def _filtrar_consumos(self, kwargs) -> list:
        anio = kwargs.get("anio")
        mes = kwargs.get("mes")
        nro_linea = kwargs.get("nro_linea")
        nro_linea_like = kwargs.get("nro_linea_like")
        concepto_like = kwargs.get("concepto_like")
        sin_equipo = kwargs.get("sin_equipo", False)
        solo_equipo = kwargs.get("solo_equipo", False)
        result = []
        for c in self._por_id.values():
            if anio is not None and c.factura.ciclo.anio != anio:
                continue
            if mes is not None and c.factura.ciclo.mes != mes:
                continue
            if nro_linea is not None and c.linea.nro_linea != nro_linea:
                continue
            if nro_linea_like and (
                nro_linea_like.lower() not in (c.linea.nro_linea or "").lower()
            ):
                continue
            if concepto_like:
                texto = c.concepto.concepto or c.concepto.id_concepto or ""
                if concepto_like.lower() not in texto.lower():
                    continue
            if sin_equipo and c.equipo_id is not None:
                continue
            if solo_equipo and c.equipo_id is None:
                continue
            result.append(c)
        return result

    def get_consumos(self, **kwargs) -> list:
        key = next(iter(kwargs.values()), None)
        if key in self.relaciones:
            return self.relaciones[key]
        result = self._filtrar_consumos(kwargs)
        limit = kwargs.get("limit")
        offset = kwargs.get("offset") or 0
        if limit is not None:
            return result[offset : offset + limit]
        return result[offset:]

    def contar_consumos(self, **kwargs) -> int:
        return len(self._filtrar_consumos(kwargs))

    @staticmethod
    def _agregar(consumos, clave, fila_base) -> dict[tuple, dict]:
        """Agrupa consumos por `clave` sumando neto/impuestos/bruto (float).

        Espeja lo que el repo SQL hace con GROUP BY + SUM, manteniendo la
        suma en float y el redondeo fuera del repo.
        """
        agrupado: dict[tuple, dict] = {}
        for c in consumos:
            fila = agrupado.setdefault(clave(c), fila_base(c))
            fila["neto"] += float(c.monto_neto or 0.0)
            fila["impuestos"] += float(c.monto_impuestos or 0.0)
            fila["bruto"] += float(c.monto_bruto or 0.0)
        return agrupado

    def get_consumos_agrupados_por_ciclo_plan(
        self, nro_linea: str
    ) -> list[ConsumoAgrupadoPorCicloPlan]:
        agrupado = self._agregar(
            self.get_consumos(nro_linea=nro_linea),
            lambda c: (
                c.factura.ciclo.anio_mes,
                c.plan.id_plan if c.plan else None,
                c.plan.descripcion if c.plan else None,
            ),
            lambda c: {"neto": 0.0, "impuestos": 0.0, "bruto": 0.0},
        )
        return [
            ConsumoAgrupadoPorCicloPlan(
                ciclo=clave[0],
                id_plan=clave[1],
                plan=clave[2],
                neto=f["neto"],
                impuestos=f["impuestos"],
                bruto=f["bruto"],
            )
            for clave, f in agrupado.items()
        ]

    def get_consumos_agrupados_por_ciclo_plan_concepto(
        self, nro_linea: str, ciclo_id: int | None = None
    ) -> list[ConsumoAgrupadoPorCicloPlanConcepto]:
        consumos = self.get_consumos(nro_linea=nro_linea)
        if ciclo_id is not None:
            consumos = [c for c in consumos if c.factura.ciclo.id == ciclo_id]
        agrupado = self._agregar(
            consumos,
            lambda c: (
                c.factura.ciclo.anio_mes,
                c.plan.id_plan if c.plan else None,
                c.plan.descripcion if c.plan else None,
                c.concepto.id_concepto,
                c.concepto.concepto,
            ),
            lambda c: {"neto": 0.0, "impuestos": 0.0, "bruto": 0.0},
        )
        return [
            ConsumoAgrupadoPorCicloPlanConcepto(
                ciclo=clave[0],
                id_plan=clave[1],
                plan=clave[2],
                id_concepto=clave[3],
                concepto=clave[4],
                neto=f["neto"],
                impuestos=f["impuestos"],
                bruto=f["bruto"],
            )
            for clave, f in agrupado.items()
        ]

    def get_consumos_agrupados_por_linea(
        self, anio: int, mes: int
    ) -> list[ConsumoAgrupadoPorLinea]:
        def fila_base(c) -> dict:
            linea = c.linea
            return {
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
            }

        agrupado = self._agregar(
            self.get_consumos(anio=anio, mes=mes),
            lambda c: c.linea.nro_linea,
            fila_base,
        )
        return [
            ConsumoAgrupadoPorLinea(
                nro_linea=f["nro_linea"],
                cod_cobranza=f["cod_cobranza"],
                cobranza=f["cobranza"],
                condicion=f["condicion"],
                propietario=f["propietario"],
                usuario=f["usuario"],
                neto=f["neto"],
                impuestos=f["impuestos"],
                bruto=f["bruto"],
            )
            for f in agrupado.values()
        ]

    def get_consumos_agrupados_por_linea_plan_concepto(
        self, anio: int, mes: int
    ) -> list[ConsumoAgrupadoPorLineaPlanConcepto]:
        agrupado = self._agregar(
            self.get_consumos(anio=anio, mes=mes),
            lambda c: (
                c.linea.nro_linea,
                c.plan.id_plan if c.plan else None,
                c.plan.descripcion if c.plan else None,
                c.concepto.id_concepto,
                c.concepto.concepto,
            ),
            lambda c: {"neto": 0.0, "impuestos": 0.0, "bruto": 0.0},
        )
        return [
            ConsumoAgrupadoPorLineaPlanConcepto(
                nro_linea=clave[0],
                id_plan=clave[1],
                plan=clave[2],
                id_concepto=clave[3],
                concepto=clave[4],
                neto=f["neto"],
                impuestos=f["impuestos"],
                bruto=f["bruto"],
            )
            for clave, f in agrupado.items()
        ]

    def update(self, model: ConsumoLineaEdit) -> ConsumoLineaEntity | None:
        actual = self._por_id.get(model.id)
        if actual is None:
            return None
        data = actual.model_dump()
        for campo in model.model_fields_set:
            if campo in ("id", "concepto_id", "factura_id", "linea_id", "plan_id"):
                continue
            data[campo] = getattr(model, campo)
        actualizado = ConsumoLineaEntity(**data)
        self._por_id[model.id] = actualizado
        return actualizado

    def add(self, model: ConsumoLineaCreate) -> None:
        self.creados.append(model)

    def delete_many(self, ciclo_id: int) -> None:
        if self.factura_repo is None:
            self.creados.clear()
            self._por_id.clear()
            return
        factura_ids = {
            f.id
            for f in self.factura_repo._por_id.values()
            if f.ciclo and f.ciclo.id == ciclo_id
        }
        self.creados = [c for c in self.creados if c.factura_id not in factura_ids]
        ids = [cid for cid, c in self._por_id.items() if c.factura.id in factura_ids]
        for cid in ids:
            del self._por_id[cid]


class FakeCargoCicloRepo:
    """Registra los CargoCicloCreate agregados (add real); get_cargos queda
    atado a `relaciones` para los tests de catalogos."""

    def __init__(self, factura_repo: FakeFacturaRepo | None = None):
        self.factura_repo = factura_repo
        self.creados: list[CargoCicloCreate] = []
        self.relaciones: dict[str, list] = {}

    def get_cargos(self, **kwargs) -> list:
        key = next(iter(kwargs.values()), None)
        if key in self.relaciones:
            return self.relaciones[key]
        return []

    def add(self, model: CargoCicloCreate) -> None:
        self.creados.append(model)

    def delete_many(self, ciclo_id: int) -> None:
        if self.factura_repo is None:
            self.creados.clear()
            return
        factura_ids = {
            f.id
            for f in self.factura_repo._por_id.values()
            if f.ciclo and f.ciclo.id == ciclo_id
        }
        self.creados = [c for c in self.creados if c.factura_id not in factura_ids]


class FakeRelacionVaciaRepo:
    """Fake para repos que solo se consultan (equipos/consumos/cargos
    asociados) y en los tests por defecto no tienen relaciones."""

    def __init__(self):
        self.relaciones: dict[str, list] = {}

    def get_equipos(self, nro_linea: str) -> list:
        return self.relaciones.get(nro_linea, [])

    def get_consumos(self, **kwargs) -> list:
        key = next(iter(kwargs.values()), None)
        return self.relaciones.get(key, [])

    def get_cargos(self, **kwargs) -> list:
        key = next(iter(kwargs.values()), None)
        return self.relaciones.get(key, [])


class FakeUsuarioRepo:
    def __init__(self):
        self._por_username: dict[str, UsuarioEntity] = {}
        self._por_id: dict[int, UsuarioEntity] = {}
        self._next_id = 1

    def seed(
        self,
        username: str,
        password_hash: str,
        role: str = "admin",
        active: bool = True,
    ) -> UsuarioEntity:
        entity = UsuarioEntity(
            id=self._next_id,
            username=username,
            password_hash=password_hash,
            role=role,
            active=active,
        )
        self._por_username[username] = entity
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def get_x_username(self, username: str) -> UsuarioEntity | None:
        return self._por_username.get(username)

    def get_x_id(self, id: int) -> UsuarioEntity | None:
        return self._por_id.get(id)

    def list_all(self) -> list[UsuarioEntity]:
        return list(self._por_username.values())

    def add(self, model: UsuarioCreate) -> UsuarioEntity:
        entity = UsuarioEntity(
            id=self._next_id,
            username=model.username,
            password_hash=model.password_hash,
            role=model.role,
            active=True,
        )
        self._por_username[model.username] = entity
        self._por_id[self._next_id] = entity
        self._next_id += 1
        return entity

    def update_password(self, id: int, password_hash: str) -> UsuarioEntity | None:
        actual = self._por_id.get(id)
        if actual is None:
            return None
        actualizado = actual.model_copy(update={"password_hash": password_hash})
        self._por_id[id] = actualizado
        self._por_username[actualizado.username] = actualizado
        return actualizado


class FakeUnitOfWork:
    """Fake in-memory de UnitOfWorkPort. commit()/rollback() son no-ops:
    no hay transacción real que confirmar, los fakes ya mutan en memoria."""

    def __init__(self):
        self.lineas = FakeLineaRepo()
        self.planes = FakePlanRepo()
        self.conceptos = FakeConceptoRepo()
        self.documentos = FakeDocumentoRepo()
        self.ciclos = FakeCicloRepo(documento_repo=self.documentos)
        self.cobranzas = FakeCobranzaRepo()
        self.planillas = FakePlanillaRepo()
        self.cierres = FakeCierreRepo(ciclo_repo=self.ciclos)
        self.datasets = FakeDatasetRepo(cierres=self.cierres, planillas=self.planillas)
        # FakeEquipoRepo necesita referencias para resolver relaciones
        self.equipos = FakeEquipoRepo(
            linea_repo=self.lineas, cobranza_repo=self.cobranzas
        )
        self.cuota_equipos = FakeCuotaEquipoRepo(
            equipo_repo=self.equipos, ciclo_repo=self.ciclos
        )
        self.equipos.cuota_repo = self.cuota_equipos
        self.facturas = FakeFacturaRepo(ciclo_repo=self.ciclos)
        self.consumo_lineas = FakeConsumoLineaRepo(factura_repo=self.facturas)
        self.ciclos.consumo_repo = self.consumo_lineas
        self.consumo_planes = FakeRelacionVaciaRepo()
        self.cargo_ciclos = FakeCargoCicloRepo(factura_repo=self.facturas)
        self.usuarios = FakeUsuarioRepo()
        self.committed = False
        self.rolled_back = False
        self.commit_count = 0

    def __enter__(self) -> FakeUnitOfWork:
        return self

    def __exit__(self, *args) -> None:
        if not self.committed:
            self.rolled_back = True

    def commit(self) -> None:
        self.committed = True
        self.commit_count += 1

    def rollback(self) -> None:
        self.rolled_back = True
