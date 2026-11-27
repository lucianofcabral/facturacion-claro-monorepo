"""Tests de integración de repos contra Postgres real y descartable
(testcontainers). Cada test verifica un comportamiento no trivial del repo
que solo se puede validar en una BD real."""

from decimal import Decimal

from fact_claro_api.domain.domain_enums import (
    CondicionEnum,
    TipoConceptoEnum,
    TipoFacturaEnum,
    TipoPlanEnum,
)
from fact_claro_api.domain.dto.create import (
    ConceptoCreate,
    ConsumoLineaCreate,
    CuotaEquipoCreate,
    DocumentoCreate,
    PlanCreate,
    UsuarioCreate,
)
from fact_claro_api.domain.dto.edit import (
    ConceptoEdit,
    ConsumoLineaEdit,
    LineaEdit,
    PlanEdit,
)
from fact_claro_api.domain.entities import (
    CobranzaEntity,
    ConceptoEntity,
    LineaEntity,
)
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CicloOrm,
    CierreOrm,
    CobranzaOrm,
    ConceptoOrm,
    CuotaEquipoOrm,
    DatasetOrm,
    EquipoOrm,
    FacturaOrm,
    LineaOrm,
    PlanillaOrm,
    PlanOrm,
)
from fact_claro_api.infrastructure.adapters.repos.sql_ciclo_repo import (
    SqlAlchemyCicloRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_cierre_repo import (
    SqlAlchemyCierreRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_cobranza_repo import (
    SqlAlchemyCobranzaRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_concepto_repo import (
    SqlAlchemyConceptoRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_consumo_linea_repo import (
    SqlAlchemyConsumoLineaRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_cuota_equipo_repo import (
    SqlAlchemyCuotaEquipoRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_dataset_repo import (
    SqlAlchemyDatasetRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_documento_repo import (
    SqlAlchemyDocumentoRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_linea_repo import (
    SqlAlchemyLineaRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_plan_repo import (
    SqlAlchemyPlanRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_usuario_repo import (
    SqlAlchemyUsuarioRepository,
)


class TestCicloRepository:
    """Tests quirúrgicos de listar_todos, get_x_keys y relaciones."""

    def test_listar_todos_devuelve_ciclos_ordenados_por_anio_mes_desc(self, db_session):
        repo = SqlAlchemyCicloRepository(db_session)

        ciclos = [
            (2026, 1, "202601", "Enero 2026"),
            (2026, 2, "202602", "Febrero 2026"),
            (2026, 3, "202603", "Marzo 2026"),
            (2026, 4, "202604", "Abril 2026"),
        ]
        for anio, mes, corto, largo in ciclos:
            ciclo_orm = CicloOrm(
                anio=anio,
                mes=mes,
                anio_mes=anio * 100 + mes,
                nombre_corto=corto,
                nombre_largo=largo,
            )
            db_session.add(ciclo_orm)
        db_session.commit()

        total, resultado = repo.listar_todos(
            offset=0, limit=10, solo_con_facturas=False
        )

        assert total == 4
        assert [c.anio_mes for c in resultado] == [202604, 202603, 202602, 202601]

    def test_get_x_keys_retorna_ciclo_por_anio_mes(self, db_session):
        repo = SqlAlchemyCicloRepository(db_session)

        ciclo_orm = CicloOrm(
            anio=2026,
            mes=5,
            anio_mes=202605,
            nombre_corto="202605",
            nombre_largo="Mayo 2026",
        )
        db_session.add(ciclo_orm)
        db_session.commit()

        ciclo = repo.get_x_keys(anio=2026, mes=5)

        assert ciclo is not None
        assert ciclo.anio == 2026
        assert ciclo.mes == 5

    def test_get_x_ids_devuelve_los_existentes_y_omite_los_que_no_estan(
        self, db_session
    ):
        repo = SqlAlchemyCicloRepository(db_session)

        ids = []
        for anio, mes in ((2026, 1), (2026, 2)):
            ciclo_orm = CicloOrm(
                anio=anio,
                mes=mes,
                anio_mes=anio * 100 + mes,
                nombre_corto=f"{anio}{mes:02d}",
                nombre_largo=f"Ciclo {mes} 2026",
            )
            db_session.add(ciclo_orm)
            db_session.flush()
            ids.append(ciclo_orm.id)
        db_session.commit()

        ciclos = repo.get_x_ids([ids[1], 999_999, ids[0]])

        # Sin excepción por los ids inexistentes y sin filas de más.
        assert sorted(c.id for c in ciclos) == sorted(ids)
        assert repo.get_x_ids([]) == []

    def test_get_x_keys_batch_resuelve_los_pares_anio_mes(self, db_session):
        repo = SqlAlchemyCicloRepository(db_session)

        for anio, mes in ((2026, 1), (2026, 3)):
            db_session.add(
                CicloOrm(
                    anio=anio,
                    mes=mes,
                    anio_mes=anio * 100 + mes,
                    nombre_corto=f"{anio}{mes:02d}",
                    nombre_largo=f"Ciclo {mes} 2026",
                )
            )
        db_session.commit()

        ciclos = repo.get_x_keys_batch([(2026, 1), (2026, 2), (2026, 3)])

        assert sorted(c.anio_mes for c in ciclos) == [202601, 202603]
        assert repo.get_x_keys_batch([]) == []


class TestCierreRepository:
    """Tests de cierre: el lookup batch de cierres vigentes."""

    def test_get_cierres_vigentes_devuelve_el_vigente_de_cada_ciclo(self, db_session):
        # Arrange: dos ciclos con cierre vigente (uno con un cierre viejo
        # adelante) y un ciclo sin ningún cierre.
        ciclos = [
            CicloOrm(
                anio=2026,
                mes=mes,
                anio_mes=202600 + mes,
                nombre_corto=f"2026{mes:02d}",
                nombre_largo=f"Mes {mes} 2026",
            )
            for mes in (1, 2, 3)
        ]
        db_session.add_all(ciclos)
        db_session.flush()
        viejo = CierreOrm(ciclo_id=ciclos[0].id, vigente=False)
        vigente_enero = CierreOrm(ciclo_id=ciclos[0].id, vigente=True)
        vigente_febrero = CierreOrm(ciclo_id=ciclos[1].id, vigente=True)
        db_session.add_all([viejo, vigente_enero, vigente_febrero])
        db_session.commit()

        repo = SqlAlchemyCierreRepository(db_session)

        # Act
        vigentes = repo.get_cierres_vigentes([c.id for c in ciclos])

        # Assert: el ciclo sin cierre no aparece; el resto trae solo el vigente
        # con el ciclo resuelto.
        assert set(vigentes) == {ciclos[0].id, ciclos[1].id}
        assert vigentes[ciclos[0].id].id == vigente_enero.id
        assert vigentes[ciclos[0].id].vigente is True
        assert vigentes[ciclos[0].id].ciclo.anio_mes == 202601
        assert vigentes[ciclos[1].id].id == vigente_febrero.id

    def test_get_cierres_vigentes_sin_ids_no_consulta(self, db_session):
        repo = SqlAlchemyCierreRepository(db_session)

        assert repo.get_cierres_vigentes([]) == {}


class TestDatasetRepository:
    """Tests de dataset: conteo batch por cierre y valores de factura batch."""

    def test_contar_datasets_por_cierre_agrupa_y_omite_cierres_vacios(self, db_session):
        # Arrange: un cierre con dos planillas, uno con una y uno sin ninguna.
        ciclo = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        db_session.add(ciclo)
        db_session.flush()
        cierre_con_dos, cierre_con_una, cierre_vacio = (
            CierreOrm(ciclo_id=ciclo.id, vigente=False),
            CierreOrm(ciclo_id=ciclo.id, vigente=False),
            CierreOrm(ciclo_id=ciclo.id, vigente=True),
        )
        db_session.add_all([cierre_con_dos, cierre_con_una, cierre_vacio])
        planillas = [
            PlanillaOrm(nombre=f"Planilla {i}", descripcion=f"Planilla {i}")
            for i in range(3)
        ]
        db_session.add_all(planillas)
        db_session.commit()

        repo = SqlAlchemyDatasetRepository(db_session)
        for cierre, planilla in (
            (cierre_con_dos, planillas[0]),
            (cierre_con_dos, planillas[1]),
            (cierre_con_una, planillas[2]),
        ):
            db_session.add(
                DatasetOrm(
                    cierre_id=cierre.id,
                    planilla_id=planilla.id,
                    datos={"columnas": [], "filas": []},
                )
            )
        db_session.commit()

        # Act
        conteo = repo.contar_datasets_por_cierre(
            [cierre_con_dos.id, cierre_con_una.id, cierre_vacio.id]
        )

        # Assert
        assert conteo == {cierre_con_dos.id: 2, cierre_con_una.id: 1}
        assert cierre_vacio.id not in conteo
        assert repo.contar_datasets_por_cierre([]) == {}

    def test_get_factura_valores_batch_devuelve_una_fila_por_ciclo(self, db_session):
        # Arrange: un ciclo con factura y consumos, otro completamente vacío.
        con_datos = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        vacio = CicloOrm(
            anio=2026,
            mes=2,
            anio_mes=202602,
            nombre_corto="202602",
            nombre_largo="Febrero 2026",
        )
        db_session.add_all([con_datos, vacio])
        db_session.flush()
        factura = FacturaOrm(
            ciclo_id=con_datos.id,
            nro_factura="F100",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        cobranza = CobranzaOrm(cod_cobranza="COB100", descripcion="Test")
        db_session.add_all([factura, cobranza])
        db_session.flush()
        linea = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza.id,
            condicion=CondicionEnum.SM.value,
        )
        concepto = ConceptoOrm(id_concepto="DAT100", descripcion="Datos")
        plan = PlanOrm(
            id_plan="PLAN100",
            descripcion="Plan test",
            tipo_plan=TipoPlanEnum.MOVILES.value,
        )
        db_session.add_all([linea, concepto, plan])
        db_session.commit()

        SqlAlchemyConsumoLineaRepository(db_session).add(
            ConsumoLineaCreate(
                factura_id=factura.id,
                linea_id=linea.id,
                concepto_id=concepto.id,
                plan_id=plan.id,
                monto_neto=Decimal("100.00"),
                monto_impuestos=Decimal("21.00"),
                monto_bruto=Decimal("121.00"),
            )
        )
        db_session.commit()

        repo = SqlAlchemyDatasetRepository(db_session)

        # Act
        batch = repo.get_factura_valores_batch([vacio.id, con_datos.id])

        # Assert: una fila por ciclo, con los mismos valores que el singular.
        assert set(batch) == {con_datos.id, vacio.id}
        singular = repo.get_factura_valores(con_datos.id)
        del batch[con_datos.id]["ciclo_id"]
        assert batch[con_datos.id] == singular
        assert singular["nro_factura"] == "F100"
        assert Decimal(str(singular["consumo_movil"])) == Decimal("100.00")
        # El ciclo sin datos repite los ceros del singular.
        vacio_singular = repo.get_factura_valores(vacio.id)
        del batch[vacio.id]["ciclo_id"]
        assert batch[vacio.id] == vacio_singular
        assert Decimal(str(batch[vacio.id]["total_s_factura"])) == Decimal("0")
        assert batch[vacio.id]["nro_factura"] == ""
        assert repo.get_factura_valores_batch([]) == {}


class TestCobranzaRepository:
    """Tests de cobranza: get_all, get_lineas, get_equipos con selectinload."""

    def test_get_all_retorna_todas_las_cobranzas(self, db_session):
        repo = SqlAlchemyCobranzaRepository(db_session)

        for i in range(3):
            cobranza_orm = CobranzaOrm(
                cod_cobranza=f"COB{i:03d}", descripcion=f"Cobranza {i}"
            )
            db_session.add(cobranza_orm)
        db_session.commit()

        cobranzas = repo.get_all()

        assert len(cobranzas) == 3
        assert all(isinstance(c, CobranzaEntity) for c in cobranzas)

    def test_get_lineas_retorna_lineas_con_selectinload(self, db_session):
        # Arrange: crear cobranza + 2 líneas
        cobranza_orm = CobranzaOrm(
            cod_cobranza="COB001", descripcion="Cobranza principal"
        )
        db_session.add(cobranza_orm)
        db_session.flush()

        for i in range(2):
            linea_orm = LineaOrm(
                nro_linea=f"112233445{i}",
                cobranza_id=cobranza_orm.id,
                condicion=CondicionEnum.SM.value,
            )
            db_session.add(linea_orm)
        db_session.commit()

        repo = SqlAlchemyCobranzaRepository(db_session)

        # Act
        lineas = repo.get_lineas(cod_cobranza="COB001")

        # Assert
        assert len(lineas) == 2
        assert all(linea.cobranza.cod_cobranza == "COB001" for linea in lineas)

    def test_contar_lineas_por_cobranza_agrupa_y_omite_las_sin_lineas(self, db_session):
        con_dos = CobranzaOrm(cod_cobranza="COB001", descripcion="Dos líneas")
        con_una = CobranzaOrm(cod_cobranza="COB002", descripcion="Una línea")
        sin_lineas = CobranzaOrm(cod_cobranza="COB003", descripcion="Sin líneas")
        db_session.add_all([con_dos, con_una, sin_lineas])
        db_session.flush()
        db_session.add_all(
            [
                LineaOrm(
                    nro_linea="1111111111",
                    cobranza_id=con_dos.id,
                    condicion=CondicionEnum.SM.value,
                ),
                LineaOrm(
                    nro_linea="2222222222",
                    cobranza_id=con_dos.id,
                    condicion=CondicionEnum.SM.value,
                ),
                LineaOrm(
                    nro_linea="3333333333",
                    cobranza_id=con_una.id,
                    condicion=CondicionEnum.SM.value,
                ),
            ]
        )
        db_session.commit()

        repo = SqlAlchemyCobranzaRepository(db_session)

        assert repo.contar_lineas_por_cobranza(["COB001", "COB002", "COB003"]) == {
            "COB001": 2,
            "COB002": 1,
        }
        assert repo.contar_lineas_por_cobranza([]) == {}

    def test_contar_cuotas_pendientes_por_cobranza_excluye_ciclos_cerrados(
        self, db_session
    ):
        cerrado = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        abierto = CicloOrm(
            anio=2026,
            mes=2,
            anio_mes=202602,
            nombre_corto="202602",
            nombre_largo="Febrero 2026",
        )
        mixta = CobranzaOrm(cod_cobranza="COB001", descripcion="Mixta")
        solo_cerrada = CobranzaOrm(cod_cobranza="COB002", descripcion="Cerrada")
        db_session.add_all([cerrado, abierto, mixta, solo_cerrada])
        db_session.flush()

        linea_mixta = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=mixta.id,
            condicion=CondicionEnum.SM.value,
        )
        db_session.add(linea_mixta)
        db_session.flush()
        equipo_mixta = EquipoOrm(linea_id=linea_mixta.id, aniomes_primera_cuota=202601)
        db_session.add(equipo_mixta)
        db_session.flush()

        def _cuota(equipo_orm, cobranza_orm, ciclo_orm, nro_cuota):
            return CuotaEquipoOrm(
                equipo_id=equipo_orm.id,
                ciclo_id=ciclo_orm.id,
                cobranza_id=cobranza_orm.id,
                condicion=CondicionEnum.SM.value,
                nro_cuota=nro_cuota,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )

        linea_cerrada = LineaOrm(
            nro_linea="5566778899",
            cobranza_id=solo_cerrada.id,
            condicion=CondicionEnum.SM.value,
        )
        db_session.add(linea_cerrada)
        db_session.flush()
        equipo_cerrado = EquipoOrm(
            linea_id=linea_cerrada.id, aniomes_primera_cuota=202601
        )
        db_session.add(equipo_cerrado)
        db_session.flush()

        db_session.add_all(
            [
                _cuota(equipo_mixta, mixta, cerrado, 1),
                _cuota(equipo_mixta, mixta, abierto, 2),
                _cuota(equipo_cerrado, solo_cerrada, cerrado, 1),
            ]
        )
        db_session.commit()

        repo = SqlAlchemyCobranzaRepository(db_session)

        # Solo se cuentan las cuotas cuyo ciclo no está cerrado y solo las
        # cobranzas con al menos una cuota pendiente.
        assert repo.contar_cuotas_pendientes_por_cobranza(
            ["COB001", "COB002"], [cerrado.id]
        ) == {"COB001": 1}
        # Sin ciclos cerrados toda cuota cuenta como pendiente.
        assert repo.contar_cuotas_pendientes_por_cobranza(["COB001", "COB002"], []) == {
            "COB001": 2,
            "COB002": 1,
        }
        assert repo.contar_cuotas_pendientes_por_cobranza([], [cerrado.id]) == {}


class TestConsumoLineaRepository:
    """Tests de consumo_linea: add, update, get con relaciones."""

    def test_add_crea_consumo_con_relaciones(self, db_session):
        # Arrange: crear ciclo, factura, línea, concepto, plan
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        db_session.add(ciclo_orm)
        db_session.flush()

        factura_orm = FacturaOrm(
            ciclo_id=ciclo_orm.id,
            nro_factura="F001",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        db_session.add(factura_orm)
        db_session.flush()

        cobranza_orm = CobranzaOrm(cod_cobranza="COB001", descripcion="Test")
        db_session.add(cobranza_orm)
        db_session.flush()

        linea_orm = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza_orm.id,
            condicion=CondicionEnum.SM.value,
        )
        db_session.add(linea_orm)
        db_session.flush()

        concepto_orm = ConceptoOrm(id_concepto="DAT001", descripcion="Datos")
        db_session.add(concepto_orm)
        db_session.flush()

        plan_orm = PlanOrm(
            id_plan="PLAN001",
            descripcion="Plan test",
            tipo_plan=TipoPlanEnum.MOVILES.value,
        )
        db_session.add(plan_orm)
        db_session.commit()

        repo = SqlAlchemyConsumoLineaRepository(db_session)

        # Act
        consumo = repo.add(
            ConsumoLineaCreate(
                factura_id=factura_orm.id,
                linea_id=linea_orm.id,
                concepto_id=concepto_orm.id,
                plan_id=plan_orm.id,
                cantidad=Decimal("10.00"),
                monto_neto=Decimal("100.00"),
                monto_impuestos=Decimal("21.00"),
                monto_bruto=Decimal("121.00"),
            )
        )

        # Assert: el consumo tiene todas sus relaciones resueltas
        assert consumo.id is not None
        assert consumo.factura.nro_factura == "F001"
        assert consumo.linea.nro_linea == "1122334455"
        assert consumo.concepto.id_concepto == "DAT001"
        assert consumo.factura.ciclo.anio == 2026

    def test_contar_y_paginar_consumos(self, db_session):
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        cobranza_orm = CobranzaOrm(cod_cobranza="COB001", descripcion="Test")
        db_session.add_all([ciclo_orm, cobranza_orm])
        db_session.flush()

        factura_orm = FacturaOrm(
            ciclo_id=ciclo_orm.id,
            nro_factura="F001",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        linea_orm = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza_orm.id,
            condicion=CondicionEnum.SM.value,
        )
        concepto_orm = ConceptoOrm(id_concepto="DAT001", descripcion="Datos")
        plan_orm = PlanOrm(
            id_plan="PLAN001",
            descripcion="Plan test",
            tipo_plan=TipoPlanEnum.MOVILES.value,
        )
        db_session.add_all([factura_orm, linea_orm, concepto_orm, plan_orm])
        db_session.flush()
        equipo_orm = EquipoOrm(linea_id=linea_orm.id, aniomes_primera_cuota=202601)
        db_session.add(equipo_orm)
        db_session.commit()

        repo = SqlAlchemyConsumoLineaRepository(db_session)
        for _ in range(5):
            repo.add(
                ConsumoLineaCreate(
                    factura_id=factura_orm.id,
                    linea_id=linea_orm.id,
                    concepto_id=concepto_orm.id,
                    plan_id=plan_orm.id,
                    monto_bruto=Decimal("100.00"),
                )
            )
        repo.add(
            ConsumoLineaCreate(
                factura_id=factura_orm.id,
                linea_id=linea_orm.id,
                concepto_id=concepto_orm.id,
                plan_id=plan_orm.id,
                equipo_id=equipo_orm.id,
                monto_bruto=Decimal("200.00"),
            )
        )
        db_session.commit()

        # contar: el asociado queda fuera con sin_equipo
        assert repo.contar_consumos() == 6
        assert repo.contar_consumos(sin_equipo=True) == 5
        assert repo.contar_consumos(nro_linea_like="11223", sin_equipo=True) == 5
        assert repo.contar_consumos(nro_linea_like="99999", sin_equipo=True) == 0

        # paginación determinística por id
        pagina_1 = repo.get_consumos(sin_equipo=True, limit=2, offset=0)
        pagina_2 = repo.get_consumos(sin_equipo=True, limit=2, offset=2)
        ids_1 = [c.id for c in pagina_1]
        ids_2 = [c.id for c in pagina_2]
        assert len(ids_1) == 2
        assert len(ids_2) == 2
        assert ids_1 == sorted(ids_1)
        assert set(ids_1) & set(ids_2) == set()

    def test_update_modifica_consumo_existente(self, db_session):
        # Setup: crear consumo
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        cobranza_orm = CobranzaOrm(cod_cobranza="COB001", descripcion="Test")

        db_session.add_all([ciclo_orm, cobranza_orm])
        db_session.flush()

        # Crear factura y línea con referencias ya resueltas
        factura_orm = FacturaOrm(
            ciclo_id=ciclo_orm.id,
            nro_factura="F001",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        linea_orm = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza_orm.id,
            condicion=CondicionEnum.SM.value,
        )
        concepto_orm = ConceptoOrm(id_concepto="DAT001", descripcion="Datos")
        plan_orm = PlanOrm(
            id_plan="PLAN001",
            descripcion="Plan test",
            tipo_plan=TipoPlanEnum.MOVILES.value,
        )

        db_session.add_all([factura_orm, linea_orm, concepto_orm, plan_orm])
        db_session.commit()

        repo = SqlAlchemyConsumoLineaRepository(db_session)
        consumo = repo.add(
            ConsumoLineaCreate(
                factura_id=factura_orm.id,
                linea_id=linea_orm.id,
                concepto_id=concepto_orm.id,
                plan_id=plan_orm.id,
                cantidad=Decimal("10.00"),
                monto_neto=Decimal("100.00"),
                monto_impuestos=Decimal("21.00"),
                monto_bruto=Decimal("121.00"),
            )
        )
        consumo_id = consumo.id

        # Act: actualizar
        consumo_actualizado = repo.update(
            ConsumoLineaEdit(
                id=consumo_id,
                cantidad=Decimal("20.00"),
                monto_neto=Decimal("200.00"),
                monto_impuestos=Decimal("42.00"),
                monto_bruto=Decimal("242.00"),
            )
        )

        # Assert
        assert consumo_actualizado.cantidad == 20.0
        assert consumo_actualizado.monto_neto == 200.0
        assert consumo_actualizado.monto_bruto == 242.0

    def test_update_asocia_consumo_a_equipo(self, db_session):
        # Setup: ciclo, cobranza, línea, equipo
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        db_session.add(ciclo_orm)
        db_session.flush()

        cobranza_orm = CobranzaOrm(cod_cobranza="COB001", descripcion="Test")
        db_session.add(cobranza_orm)
        db_session.flush()

        linea_orm = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza_orm.id,
            condicion=CondicionEnum.SM.value,
        )
        db_session.add(linea_orm)
        db_session.flush()

        equipo_orm = EquipoOrm(
            linea_id=linea_orm.id,
            descripcion="iPhone 15",
            aniomes_primera_cuota=202601,
        )
        factura_orm = FacturaOrm(
            ciclo_id=ciclo_orm.id,
            nro_factura="F001",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        concepto_orm = ConceptoOrm(id_concepto="DAT001", descripcion="Datos")
        plan_orm = PlanOrm(
            id_plan="PLAN001",
            descripcion="Plan test",
            tipo_plan=TipoPlanEnum.MOVILES.value,
        )

        db_session.add_all([equipo_orm, factura_orm, concepto_orm, plan_orm])
        db_session.commit()

        repo = SqlAlchemyConsumoLineaRepository(db_session)
        consumo = repo.add(
            ConsumoLineaCreate(
                factura_id=factura_orm.id,
                linea_id=linea_orm.id,
                concepto_id=concepto_orm.id,
                plan_id=plan_orm.id,
                cantidad=Decimal("10.00"),
                monto_neto=Decimal("100.00"),
                monto_impuestos=Decimal("21.00"),
                monto_bruto=Decimal("121.00"),
            )
        )

        # Assert: un consumo creado sin equipo_id queda en None
        assert consumo.equipo_id is None

        # Act: asociar a equipo
        consumo_actualizado = repo.update(
            ConsumoLineaEdit(id=consumo.id, equipo_id=equipo_orm.id)
        )

        # Assert
        assert consumo_actualizado.equipo_id == equipo_orm.id

    @staticmethod
    def _seed_consumos_agregables(db_session):
        """Dos ciclos, dos líneas (una con cobranza) y consumos con plan NULL."""
        ciclo = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        otro_ciclo = CicloOrm(
            anio=2026,
            mes=2,
            anio_mes=202602,
            nombre_corto="202602",
            nombre_largo="Febrero 2026",
        )
        cobranza = CobranzaOrm(cod_cobranza="COB001", descripcion="Cobranza Uno")
        db_session.add_all([ciclo, otro_ciclo, cobranza])
        db_session.flush()

        linea = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza.id,
            condicion=CondicionEnum.SM.value,
            propietario="Acme SA",
            usuario="Juan Perez",
        )
        otra_linea = LineaOrm(nro_linea="9988776655")
        concepto_datos = ConceptoOrm(id_concepto="DAT001", descripcion="Datos")
        concepto_voz = ConceptoOrm(id_concepto="VOZ001", descripcion="Voz")
        plan_a = PlanOrm(
            id_plan="PLAN001",
            descripcion="Plan A",
            tipo_plan=TipoPlanEnum.MOVILES.value,
        )
        db_session.add_all([linea, otra_linea, concepto_datos, concepto_voz, plan_a])
        db_session.flush()

        factura = FacturaOrm(
            ciclo_id=ciclo.id,
            nro_factura="F001",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        otra_factura = FacturaOrm(
            ciclo_id=otro_ciclo.id,
            nro_factura="F002",
            tipo_factura=TipoFacturaEnum.CONSUMOS.value,
        )
        db_session.add_all([factura, otra_factura])
        db_session.commit()

        repo = SqlAlchemyConsumoLineaRepository(db_session)
        filas = [
            (factura, linea, concepto_datos, plan_a, "100.00", "21.00", "121.00"),
            (factura, linea, concepto_datos, plan_a, "10.50", "2.20", "12.70"),
            (factura, linea, concepto_voz, plan_a, "5.00", "1.05", "6.05"),
            (factura, linea, concepto_datos, None, "2.00", "0.42", "2.42"),
            (factura, otra_linea, concepto_datos, plan_a, "3.00", "0.63", "3.63"),
            (
                otra_factura,
                linea,
                concepto_datos,
                plan_a,
                "1000.00",
                "210.00",
                "1210.00",
            ),
            (otra_factura, otra_linea, concepto_datos, plan_a, "1.00", "0.21", "1.21"),
        ]
        for factura_orm, linea_orm, concepto_orm, plan_orm, neto, imp, bruto in filas:
            repo.add(
                ConsumoLineaCreate(
                    factura_id=factura_orm.id,
                    linea_id=linea_orm.id,
                    concepto_id=concepto_orm.id,
                    plan_id=plan_orm.id if plan_orm is not None else None,
                    monto_neto=Decimal(neto),
                    monto_impuestos=Decimal(imp),
                    monto_bruto=Decimal(bruto),
                )
            )
        db_session.commit()
        return ciclo, linea, otra_linea

    def test_agrega_consumos_por_ciclo_y_plan_en_sql(self, db_session):
        self._seed_consumos_agregables(db_session)
        repo = SqlAlchemyConsumoLineaRepository(db_session)

        filas = repo.get_consumos_agrupados_por_ciclo_plan("1122334455")

        por_clave = {(f.ciclo, f.id_plan): f for f in filas}
        assert set(por_clave) == {
            (202601, "PLAN001"),
            (202601, None),
            (202602, "PLAN001"),
        }
        enero = por_clave[(202601, "PLAN001")]
        assert enero.plan == "Plan A"
        assert (enero.neto, enero.impuestos, enero.bruto) == (115.50, 24.25, 139.75)
        sin_plan = por_clave[(202601, None)]
        assert sin_plan.plan is None
        assert (sin_plan.neto, sin_plan.impuestos, sin_plan.bruto) == (
            2.00,
            0.42,
            2.42,
        )
        febrero = por_clave[(202602, "PLAN001")]
        assert (febrero.neto, febrero.impuestos, febrero.bruto) == (
            1000.00,
            210.00,
            1210.00,
        )

    def test_agrega_consumos_por_ciclo_plan_y_concepto_en_sql(self, db_session):
        ciclo, _, _ = self._seed_consumos_agregables(db_session)
        repo = SqlAlchemyConsumoLineaRepository(db_session)

        filas = repo.get_consumos_agrupados_por_ciclo_plan_concepto("1122334455")

        por_clave = {(f.ciclo, f.id_plan, f.id_concepto): f for f in filas}
        assert set(por_clave) == {
            (202601, "PLAN001", "DAT001"),
            (202601, "PLAN001", "VOZ001"),
            (202601, None, "DAT001"),
            (202602, "PLAN001", "DAT001"),
        }
        datos = por_clave[(202601, "PLAN001", "DAT001")]
        assert (datos.plan, datos.concepto) == ("Plan A", "Datos")
        assert (datos.neto, datos.impuestos, datos.bruto) == (110.50, 23.20, 133.70)
        voz = por_clave[(202601, "PLAN001", "VOZ001")]
        assert voz.concepto == "Voz"
        assert (voz.neto, voz.impuestos, voz.bruto) == (5.00, 1.05, 6.05)

        solo_enero = repo.get_consumos_agrupados_por_ciclo_plan_concepto(
            "1122334455", ciclo_id=ciclo.id
        )
        assert {f.ciclo for f in solo_enero} == {202601}
        assert len(solo_enero) == 3

    def test_agrega_consumos_por_linea_en_sql(self, db_session):
        ciclo, _, _ = self._seed_consumos_agregables(db_session)
        repo = SqlAlchemyConsumoLineaRepository(db_session)

        filas = repo.get_consumos_agrupados_por_linea(ciclo.anio, ciclo.mes)

        por_linea = {f.nro_linea: f for f in filas}
        assert set(por_linea) == {"1122334455", "9988776655"}
        con_datos = por_linea["1122334455"]
        assert con_datos.cod_cobranza == "COB001"
        assert con_datos.cobranza == "Cobranza Uno"
        assert con_datos.condicion == "SM"
        assert con_datos.propietario == "Acme SA"
        assert con_datos.usuario == "Juan Perez"
        assert (con_datos.neto, con_datos.impuestos, con_datos.bruto) == (
            117.50,
            24.67,
            142.17,
        )
        sin_datos = por_linea["9988776655"]
        assert sin_datos.condicion is None
        assert sin_datos.cod_cobranza is None
        assert (sin_datos.neto, sin_datos.impuestos, sin_datos.bruto) == (
            3.00,
            0.63,
            3.63,
        )

    def test_agrega_consumos_por_linea_plan_y_concepto_en_sql(self, db_session):
        ciclo, _, _ = self._seed_consumos_agregables(db_session)
        repo = SqlAlchemyConsumoLineaRepository(db_session)

        filas = repo.get_consumos_agrupados_por_linea_plan_concepto(
            ciclo.anio, ciclo.mes
        )

        por_clave = {(f.nro_linea, f.id_plan, f.id_concepto): f for f in filas}
        assert set(por_clave) == {
            ("1122334455", None, "DAT001"),
            ("1122334455", "PLAN001", "DAT001"),
            ("1122334455", "PLAN001", "VOZ001"),
            ("9988776655", "PLAN001", "DAT001"),
        }
        datos = por_clave[("1122334455", "PLAN001", "DAT001")]
        assert (datos.plan, datos.concepto) == ("Plan A", "Datos")
        assert (datos.neto, datos.impuestos, datos.bruto) == (110.50, 23.20, 133.70)
        sin_plan = por_clave[("1122334455", None, "DAT001")]
        assert sin_plan.plan is None
        assert (sin_plan.neto, sin_plan.impuestos, sin_plan.bruto) == (
            2.00,
            0.42,
            2.42,
        )


class TestCuotaEquipoRepository:
    """Tests de cuota_equipo: add con clave compuesta, exists, get con selectinload."""

    def test_add_cuota_equipo_y_retrieve(self, db_session):
        # Arrange: ciclo, cobranza, línea, equipo
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        db_session.add(ciclo_orm)
        db_session.flush()

        cobranza_orm = CobranzaOrm(cod_cobranza="COB001", descripcion="Test")
        db_session.add(cobranza_orm)
        db_session.flush()

        linea_orm = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza_orm.id,
            condicion=CondicionEnum.SM.value,
        )
        db_session.add(linea_orm)
        db_session.flush()

        equipo_orm = EquipoOrm(
            linea_id=linea_orm.id,
            descripcion="iPhone 15",
            aniomes_primera_cuota=202601,
        )
        db_session.add(equipo_orm)
        db_session.commit()

        repo = SqlAlchemyCuotaEquipoRepository(db_session)

        # Act
        cuota = repo.add(
            CuotaEquipoCreate(
                equipo_id=equipo_orm.id,
                ciclo_id=ciclo_orm.id,
                cobranza_id=cobranza_orm.id,
                condicion=CondicionEnum.SM,
                nro_cuota=1,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )
        )

        # Assert
        assert cuota.nro_cuota == 1
        assert cuota.equipo.descripcion == "iPhone 15"
        assert cuota.ciclo.anio == 2026

    def test_exists_retorna_true_para_cuota_existente(self, db_session):
        # Setup: crear cuota
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        cobranza_orm = CobranzaOrm(cod_cobranza="COB001", descripcion="Test")
        linea_orm = LineaOrm(
            nro_linea="1122334455",
            cobranza_id=cobranza_orm.id,
            condicion=CondicionEnum.SM.value,
        )

        db_session.add_all([ciclo_orm, cobranza_orm, linea_orm])
        db_session.flush()

        # Crear equipo con linea_id ya asignada
        equipo_orm = EquipoOrm(
            linea_id=linea_orm.id,
            descripcion="iPhone 15",
            aniomes_primera_cuota=202601,
        )
        db_session.add(equipo_orm)
        db_session.commit()

        repo = SqlAlchemyCuotaEquipoRepository(db_session)
        repo.add(
            CuotaEquipoCreate(
                equipo_id=equipo_orm.id,
                ciclo_id=ciclo_orm.id,
                cobranza_id=cobranza_orm.id,
                condicion=CondicionEnum.SM,
                nro_cuota=1,
                monto_cuota_neto=Decimal("100.00"),
                monto_cuota_impuestos=Decimal("21.00"),
                monto_cuota_bruto=Decimal("121.00"),
            )
        )

        # Act
        exists = repo.exists(equipo_id=equipo_orm.id, ciclo_id=ciclo_orm.id)

        # Assert
        assert exists is True


class TestDocumentoRepository:
    """Tests de documento: add idempotente por hash, get_x_ciclo."""

    def test_get_x_hash_retorna_documento_existente(self, db_session):
        # Arrange: ciclo
        ciclo_orm = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        db_session.add(ciclo_orm)
        db_session.commit()

        repo = SqlAlchemyDocumentoRepository(db_session)
        # Hash único para este test
        hash_valido = "1" + "a" * 63

        # Act: agregar documento
        doc1 = repo.add(
            DocumentoCreate(
                document_hash=hash_valido,
                ciclo_id=ciclo_orm.id,
                tipo="pdf",
                nombre="factura.pdf",
                contenido=b"PDF content",
            )
        )

        # Buscar por hash
        doc_encontrado = repo.get_x_hash(hash_valido)

        # Assert
        assert doc_encontrado is not None
        assert doc_encontrado.document_hash == hash_valido
        assert doc_encontrado.document_hash == doc1.document_hash

    def test_get_x_ciclo_retorna_docs_del_ciclo(self, db_session):
        # Arrange: dos ciclos inactivos, docs en cada uno con hashes únicos
        ciclo1 = CicloOrm(
            anio=2026,
            mes=1,
            anio_mes=202601,
            nombre_corto="202601",
            nombre_largo="Enero 2026",
        )
        ciclo2 = CicloOrm(
            anio=2026,
            mes=2,
            anio_mes=202602,
            nombre_corto="202602",
            nombre_largo="Febrero 2026",
        )
        db_session.add_all([ciclo1, ciclo2])
        db_session.commit()

        repo = SqlAlchemyDocumentoRepository(db_session)

        for i, ciclo in enumerate([ciclo1, ciclo2]):
            for j in range(2):
                # Hash único: usa i y j para evitar colisiones entre tests
                hash_doc = f"2{i}{j}" + "b" * 61
                repo.add(
                    DocumentoCreate(
                        document_hash=hash_doc,
                        ciclo_id=ciclo.id,
                        tipo="pdf",
                        nombre=f"doc_{i}_{j}.pdf",
                    )
                )

        # Act
        docs_ciclo1 = repo.get_x_ciclo(ciclo_id=ciclo1.id)

        # Assert
        assert len(docs_ciclo1) == 2
        assert all(d.ciclo_id == ciclo1.id for d in docs_ciclo1)

    def test_get_x_cierre_retorna_docs_del_cierre(self, db_session):
        # Arrange: ciclo con cierre, docs en ese cierre con hashes únicos
        ciclo1 = CicloOrm(
            anio=2026,
            mes=3,
            anio_mes=202603,
            nombre_corto="202603",
            nombre_largo="Marzo 2026",
        )
        db_session.add(ciclo1)
        db_session.flush()
        cierre1 = CierreOrm(ciclo_id=ciclo1.id, vigente=True)
        db_session.add(cierre1)
        db_session.commit()

        repo = SqlAlchemyDocumentoRepository(db_session)

        for j in range(2):
            hash_doc = f"3{j}" + "c" * 62
            repo.add(
                DocumentoCreate(
                    document_hash=hash_doc,
                    ciclo_id=ciclo1.id,
                    cierre_id=cierre1.id,
                    tipo="pdf",
                    nombre=f"doc_cierre_{j}.pdf",
                )
            )

        # Act
        docs_cierre = repo.get_x_cierre(cierre_id=cierre1.id)

        # Assert
        assert len(docs_cierre) == 2
        assert all(d.cierre_id == cierre1.id for d in docs_cierre)

    def test_contar_documentos_por_cierre_agrupa_y_omite_cierres_vacios(
        self, db_session
    ):
        # Arrange: dos cierres con documentos y uno vacío.
        ciclo = CicloOrm(
            anio=2026,
            mes=5,
            anio_mes=202605,
            nombre_corto="202605",
            nombre_largo="Mayo 2026",
        )
        db_session.add(ciclo)
        db_session.flush()
        con_dos, con_una, vacio = (
            CierreOrm(ciclo_id=ciclo.id, vigente=False),
            CierreOrm(ciclo_id=ciclo.id, vigente=False),
            CierreOrm(ciclo_id=ciclo.id, vigente=True),
        )
        db_session.add_all([con_dos, con_una, vacio])
        db_session.commit()

        repo = SqlAlchemyDocumentoRepository(db_session)
        for i, cierre in enumerate([con_dos, con_dos, con_una]):
            repo.add(
                DocumentoCreate(
                    document_hash=f"5{i}" + "e" * 62,
                    ciclo_id=ciclo.id,
                    cierre_id=cierre.id,
                    tipo="pdf",
                    nombre=f"doc_cierre_{i}.pdf",
                )
            )
        db_session.commit()

        # Act
        conteo = repo.contar_documentos_por_cierre([con_dos.id, con_una.id, vacio.id])

        # Assert
        assert conteo == {con_dos.id: 2, con_una.id: 1}
        assert vacio.id not in conteo
        assert repo.contar_documentos_por_cierre([]) == {}

    def test_add_documento_sin_cierre_queda_null(self, db_session):
        ciclo1 = CicloOrm(
            anio=2026,
            mes=4,
            anio_mes=202604,
            nombre_corto="202604",
            nombre_largo="Abril 2026",
        )
        db_session.add(ciclo1)
        db_session.commit()

        repo = SqlAlchemyDocumentoRepository(db_session)
        doc = repo.add(
            DocumentoCreate(
                document_hash="4" + "d" * 63,
                ciclo_id=ciclo1.id,
                tipo="pdf",
                nombre="doc_sin_cierre.pdf",
            )
        )

        assert doc.cierre_id is None


class TestConceptoRepository:
    """Tests de concepto: get_all, contar_sin_descripcion y update."""

    def test_get_all_retorna_todos_los_conceptos(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)
        for i in range(3):
            db_session.add(
                ConceptoOrm(id_concepto=f"CON{i:03d}", descripcion=f"Concepto {i}")
            )
        db_session.commit()

        conceptos = repo.get_all()

        assert len(conceptos) == 3
        assert all(isinstance(c, ConceptoEntity) for c in conceptos)
        assert {c.id_concepto for c in conceptos} == {"CON000", "CON001", "CON002"}

    def test_contar_sin_descripcion_cuenta_nulls_y_vacios(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)
        db_session.add_all(
            [
                ConceptoOrm(id_concepto="CON001", descripcion="Con descripción"),
                ConceptoOrm(id_concepto="CON002", descripcion=""),
                ConceptoOrm(id_concepto="CON003"),
            ]
        )
        db_session.commit()

        assert repo.contar_sin_descripcion() == 2

    def test_contar_sin_tipo_cuenta_solo_nulls(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)
        db_session.add_all(
            [
                ConceptoOrm(
                    id_concepto="CON001", tipo_concepto=TipoConceptoEnum.CONSUMO
                ),
                ConceptoOrm(id_concepto="CON002"),
            ]
        )
        db_session.commit()

        assert repo.contar_sin_tipo() == 1
        assert repo.listar_sin_tipo() == ["CON002"]

    def test_update_modifica_concepto_existente(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)
        concepto = ConceptoOrm(id_concepto="CON001", descripcion="Original")
        db_session.add(concepto)
        db_session.commit()

        actualizado = repo.update(ConceptoEdit(id=concepto.id, descripcion="Nuevo"))

        assert actualizado is not None
        assert actualizado.concepto == "Nuevo"

    def test_update_retorna_none_si_no_existe(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)

        assert repo.update(ConceptoEdit(id=999, descripcion="Nada")) is None

    def test_add_round_trip_conserva_extra_factura(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)

        repo.add(ConceptoCreate(id_concepto="CON010", extra_factura=True))
        db_session.commit()

        concepto = repo.get_x_keys(id_concepto="CON010")

        assert concepto is not None
        assert concepto.extra_factura is True

    def test_add_round_trip_extra_factura_none_por_defecto(self, db_session):
        repo = SqlAlchemyConceptoRepository(db_session)

        repo.add(ConceptoCreate(id_concepto="CON011"))
        db_session.commit()

        concepto = repo.get_x_keys(id_concepto="CON011")

        assert concepto is not None
        assert concepto.extra_factura is None


class TestPlanRepository:
    """Tests de plan: contar_sin_descripcion y update."""

    def test_contar_sin_descripcion_cuenta_nulls_y_vacios(self, db_session):
        repo = SqlAlchemyPlanRepository(db_session)
        db_session.add_all(
            [
                PlanOrm(id_plan="PLAN001", descripcion="Con descripción"),
                PlanOrm(id_plan="PLAN002", descripcion=""),
                PlanOrm(id_plan="PLAN003"),
            ]
        )
        db_session.commit()

        assert repo.contar_sin_descripcion() == 2

    def test_update_modifica_plan_existente(self, db_session):
        repo = SqlAlchemyPlanRepository(db_session)
        plan = PlanOrm(id_plan="PLAN001", descripcion="Original")
        db_session.add(plan)
        db_session.commit()

        actualizado = repo.update(
            PlanEdit(
                id=plan.id, descripcion="Actualizado", tipo_plan=TipoPlanEnum.MOVILES
            )
        )

        assert actualizado is not None
        assert actualizado.descripcion == "Actualizado"
        assert actualizado.tipo_plan == TipoPlanEnum.MOVILES

    def test_add_crea_plan_activo_por_defecto(self, db_session):
        repo = SqlAlchemyPlanRepository(db_session)

        creado = repo.add(PlanCreate(id_plan="PLAN001", descripcion="Plan nuevo"))

        assert creado.active is True
        recuperado = db_session.get(PlanOrm, creado.id)
        assert recuperado.active is True


class TestLineaRepository:
    """Tests de linea: get_all con relaciones y update."""

    def test_get_all_retorna_lineas_con_cobranza_resuelta(self, db_session):
        repo = SqlAlchemyLineaRepository(db_session)
        cobranza = CobranzaOrm(cod_cobranza="COB001", descripcion="Cobranza principal")
        db_session.add(cobranza)
        db_session.flush()
        db_session.add_all(
            [
                LineaOrm(
                    nro_linea="1122334455",
                    cobranza_id=cobranza.id,
                    condicion=CondicionEnum.SM.value,
                ),
                LineaOrm(nro_linea="9988776655", active=True),
            ]
        )
        db_session.commit()

        lineas = repo.get_all()

        assert len(lineas) == 2
        assert all(isinstance(linea, LineaEntity) for linea in lineas)
        con_cobranza = next(
            linea for linea in lineas if linea.nro_linea == "1122334455"
        )
        assert con_cobranza.cobranza is not None
        assert con_cobranza.cobranza.cod_cobranza == "COB001"

    def test_update_modifica_linea_existente(self, db_session):
        repo = SqlAlchemyLineaRepository(db_session)
        linea = LineaOrm(nro_linea="1122334455", propietario="Anterior")
        db_session.add(linea)
        db_session.commit()

        actualizada = repo.update(LineaEdit(id=linea.id, propietario="Nuevo"))

        assert actualizada is not None
        assert actualizada.nro_linea == "1122334455"
        assert actualizada.propietario == "Nuevo"


class TestUsuarioRepository:
    """Tests de usuario: add y get_x_username."""

    def test_add_usuario_y_get_x_username(self, db_session):
        repo = SqlAlchemyUsuarioRepository(db_session)
        hash_prueba = "hash_de_prueba_0000000000000000"

        creado = repo.add(UsuarioCreate(username="admin", password_hash=hash_prueba))
        db_session.commit()

        recuperado = repo.get_x_username("admin")

        assert recuperado is not None
        assert recuperado.id == creado.id
        assert recuperado.username == "admin"
        assert recuperado.password_hash == hash_prueba
        assert recuperado.active is True
        assert recuperado.creado is not None

    def test_get_x_username_none_si_no_existe(self, db_session):
        repo = SqlAlchemyUsuarioRepository(db_session)

        assert repo.get_x_username("no_existe") is None
