"""Tests de infraestructura de importar-ciclo: repos nuevos y E2E completo
contra Postgres real y descartable (testcontainers).

Cubren:
- FacturaRepo.get_x_keys(nro_factura, ciclo_id): encontrada / None
- constraint (nro_factura, ciclo_id): mismo nro en distintos ciclos OK,
  duplicado en el mismo ciclo -> IntegrityError
- CicloRepo.update(model: CicloEdit): persiste fechas
- CargoCicloRepo.add() sin fin_bonificacion (el ORM no tiene la columna)
- E2E con el archivo real data/files/2026 10/868586_det_fact.csv.gz
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from fact_claro_api.application.use_cases.importar_ciclo import ImportarCicloUseCase
from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.dto.create import CargoCicloCreate
from fact_claro_api.domain.dto.edit import CicloEdit
from fact_claro_api.domain.exceptions import CicloTieneDatosError
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CargoCicloOrm,
    CicloOrm,
    ConceptoOrm,
    ConsumoLineaOrm,
    FacturaOrm,
    LineaOrm,
    PlanOrm,
)
from fact_claro_api.infrastructure.adapters.repos.sql_cargo_ciclo_repo import (
    SqlAlchemyCargoCicloRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_ciclo_repo import (
    SqlAlchemyCicloRepository,
)
from fact_claro_api.infrastructure.adapters.repos.sql_factura_repo import (
    SqlAlchemyFacturaRepository,
)
from fact_claro_api.infrastructure.adapters.uow import SqlAlchemyUnitOfWork
from tests.infrastructure.conftest import TABLAS_EN_ORDEN_DE_CREACION

DATA_GZ = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "files"
    / "2026 10"
    / "868586_det_fact.csv.gz"
)


def _ciclo_orm(session, anio: int, mes: int) -> CicloOrm:
    """Crea un ciclo base para tests de repos."""
    ciclo = CicloOrm(
        anio=anio,
        mes=mes,
        anio_mes=anio * 100 + mes,
        nombre_corto=f"{anio}{mes:02d}",
        nombre_largo=f"Mes {anio}-{mes:02d}",
    )
    session.add(ciclo)
    session.flush()
    return ciclo


class TestFacturaRepoGetXKeys:
    def test_encuentra_por_nro_factura_y_ciclo(self, db_session):
        c1 = _ciclo_orm(db_session, 2024, 1)
        c2 = _ciclo_orm(db_session, 2024, 2)
        db_session.add(
            FacturaOrm(
                ciclo_id=c1.id,
                nro_factura="376246",
                tipo_factura=TipoFacturaEnum.CONSUMOS.value,
            )
        )
        db_session.add(
            FacturaOrm(
                ciclo_id=c2.id,
                nro_factura="376246",
                tipo_factura=TipoFacturaEnum.CONSUMOS.value,
            )
        )
        db_session.commit()
        repo = SqlAlchemyFacturaRepository(db_session)

        encontrada = repo.get_x_keys(nro_factura="376246", ciclo_id=c1.id)

        assert encontrada is not None
        assert encontrada.nro_factura == "376246"
        assert encontrada.ciclo.anio == 2024
        assert encontrada.ciclo.mes == 1

    def test_devuelve_none_si_no_existe(self, db_session):
        repo = SqlAlchemyFacturaRepository(db_session)

        assert repo.get_x_keys(nro_factura="376246", ciclo_id=999) is None


class TestConstraintFactura:
    def test_mismo_nro_factura_en_distintos_ciclos_ok(self, db_session):
        c1 = _ciclo_orm(db_session, 2024, 1)
        c2 = _ciclo_orm(db_session, 2024, 2)
        db_session.add(
            FacturaOrm(
                ciclo_id=c1.id,
                nro_factura="376246",
                tipo_factura=TipoFacturaEnum.CONSUMOS.value,
            )
        )
        db_session.add(
            FacturaOrm(
                ciclo_id=c2.id,
                nro_factura="376246",
                tipo_factura=TipoFacturaEnum.CONSUMOS.value,
            )
        )

        db_session.commit()  # no debe violar unicidad

    def test_duplicado_nro_factura_mismo_ciclo_levanta_integrity_error(
        self, db_session
    ):
        c1 = _ciclo_orm(db_session, 2024, 1)
        db_session.add(
            FacturaOrm(
                ciclo_id=c1.id,
                nro_factura="376246",
                tipo_factura=TipoFacturaEnum.CONSUMOS.value,
            )
        )
        db_session.commit()
        db_session.add(
            FacturaOrm(
                ciclo_id=c1.id,
                nro_factura="376246",
                tipo_factura=TipoFacturaEnum.CONSUMOS.value,
            )
        )

        with pytest.raises(IntegrityError):
            db_session.commit()


class TestCicloRepoUpdate:
    def test_update_persiste_fechas(self, db_session):
        ciclo = _ciclo_orm(db_session, 2024, 1)
        db_session.commit()
        repo = SqlAlchemyCicloRepository(db_session)

        actualizado = repo.update(
            CicloEdit(
                id=ciclo.id, fecha_inicio=date(2024, 1, 2), fecha_fin=date(2024, 2, 1)
            )
        )

        assert actualizado.fecha_inicio == date(2024, 1, 2)
        assert actualizado.fecha_fin == date(2024, 2, 1)
        # persiste en la base, no solo en memoria
        db_session.expire_all()
        fresco = repo.get_x_keys(2024, 1)
        assert fresco is not None
        assert fresco.fecha_inicio == date(2024, 1, 2)
        assert fresco.fecha_fin == date(2024, 2, 1)


class TestCargoCicloAdd:
    def test_add_acepta_create_con_fin_bonificacion_date(self, db_session):
        ciclo = _ciclo_orm(db_session, 2024, 1)
        factura = FacturaOrm(
            ciclo_id=ciclo.id,
            nro_factura="5980",
            tipo_factura=TipoFacturaEnum.EQUIPOS.value,
        )
        concepto = ConceptoOrm(id_concepto="CADM", descripcion="Cargos Administrativos")
        db_session.add_all([factura, concepto])
        db_session.commit()
        repo = SqlAlchemyCargoCicloRepository(db_session)

        cargo = repo.add(
            CargoCicloCreate(
                factura_id=factura.id,
                concepto_id=concepto.id,
                fin_bonificacion=date(2024, 6, 1),
                cantidad=Decimal("1"),
                monto_neto=Decimal("100"),
                monto_impuestos=Decimal("21"),
                monto_bruto=Decimal("121"),
            )
        )

        assert cargo.id is not None
        assert cargo.factura.nro_factura == "5980"


@pytest.fixture
def limpiar_db(postgres_engine):
    """Limpia las tablas al terminar: el E2E usa sesiones propias y no
    participa del truncate del fixture db_session."""
    yield
    with postgres_engine.begin() as conn:
        conn.execute(
            text(
                f"TRUNCATE TABLE {', '.join(TABLAS_EN_ORDEN_DE_CREACION)} "
                "RESTART IDENTITY CASCADE"
            )
        )


class TestImportarCicloE2E:
    """E2E completo con el archivo real y Postgres real (testcontainers)."""

    def test_importa_archivo_real(self, postgres_engine, limpiar_db):
        session_factory = sessionmaker(bind=postgres_engine)

        use_case = ImportarCicloUseCase(SqlAlchemyUnitOfWork(session_factory))
        resultado = use_case.execute(DATA_GZ.read_bytes())

        assert resultado.ciclo_id is not None
        assert resultado.facturas == 2
        assert resultado.conceptos == 128
        assert resultado.planes == 23
        assert resultado.lineas == 558
        assert resultado.consumos == 8154
        assert resultado.cargos == 4

        # verificación en la base, fuera de la sesión del use case
        with session_factory() as session:
            facturas = session.execute(select(FacturaOrm)).scalars().all()
            assert {f.nro_factura for f in facturas} == {"868586", "18414"}
            assert {f.tipo_factura for f in facturas} == {
                TipoFacturaEnum.CONSUMOS.value,
                TipoFacturaEnum.EQUIPOS.value,
            }
            assert (
                session.scalar(select(func.count()).select_from(ConsumoLineaOrm))
                == 8154
            )
            assert session.scalar(select(func.count()).select_from(CargoCicloOrm)) == 4
            assert session.scalar(select(func.count()).select_from(ConceptoOrm)) == 128
            assert session.scalar(select(func.count()).select_from(PlanOrm)) == 23
            assert session.scalar(select(func.count()).select_from(LineaOrm)) == 558

            # el ciclo se creó / actualizó con las fechas del archivo
            ciclo = session.execute(
                select(CicloOrm).where(CicloOrm.anio == 2026, CicloOrm.mes == 10)
            ).scalar_one()
            assert ciclo.fecha_inicio == date(2026, 10, 2)
            assert ciclo.fecha_fin == date(2026, 11, 1)

    @pytest.mark.skip(
        reason="No hay archivo de un segundo ciclo (solo 2026-10 disponible)"
    )
    def test_importa_segundo_ciclo_y_reutiliza_catalogos(
        self, postgres_engine, limpiar_db
    ):
        # importar otro ciclo (2024-02) cae en su propio ciclo por las fechas
        # del CSV; mismo nro_factura en otro ciclo es válido
        # (uq_nro_factura_ciclo); catálogos (concepto/plan/línea) se
        # reutilizan globalmente.
        data_gz2 = (
            Path(__file__).resolve().parents[2]
            / "data"
            / "files"
            / "2024 02"
            / "518812_det_fact.gz"
        )
        session_factory = sessionmaker(bind=postgres_engine)
        with session_factory() as session:
            session.add(
                CicloOrm(
                    anio=2024,
                    mes=1,
                    anio_mes=202401,
                    nombre_corto="202401",
                    nombre_largo="Enero 2024",
                )
            )
            session.add(
                CicloOrm(
                    anio=2024,
                    mes=2,
                    anio_mes=202402,
                    nombre_corto="202402",
                    nombre_largo="Febrero 2024",
                )
            )
            session.commit()

        use_case = ImportarCicloUseCase(SqlAlchemyUnitOfWork(session_factory))
        r1 = use_case.execute(DATA_GZ.read_bytes())
        r2 = use_case.execute(data_gz2.read_bytes())

        # cada import cayó en el ciclo que dicen las fechas de su CSV
        with session_factory() as session:
            ids = dict(
                session.execute(
                    select(CicloOrm.anio_mes, CicloOrm.id).where(
                        CicloOrm.anio_mes.in_([202401, 202402])
                    )
                ).all()
            )
        assert r1.ciclo_id == ids[202401]
        assert r2.ciclo_id == ids[202402]
        # catálogos compartidos se reutilizan; solo entran los nuevos
        assert r2.conceptos == 15
        assert r2.planes == 0
        assert r2.lineas == 2
        with session_factory() as session:
            # cada ciclo tiene sus propias facturas
            assert session.scalar(select(func.count()).select_from(FacturaOrm)) == 3
            # catálogos globales: primer ciclo 104 conceptos/18 planes/522
            # lineas; segundo ciclo agrega solo sus conceptos y líneas nuevos
            assert session.scalar(select(func.count()).select_from(ConceptoOrm)) == 119
            assert session.scalar(select(func.count()).select_from(PlanOrm)) == 18
            assert session.scalar(select(func.count()).select_from(LineaOrm)) == 524

    def test_reimportar_ciclo_con_datos_levanta_error(
        self, postgres_engine, limpiar_db
    ):
        session_factory = sessionmaker(bind=postgres_engine)
        # un único ciclo seedeado
        with session_factory() as session:
            session.add(
                CicloOrm(
                    anio=2026,
                    mes=10,
                    anio_mes=202610,
                    nombre_corto="202610",
                    nombre_largo="Octubre 2026",
                )
            )
            session.commit()

        use_case = ImportarCicloUseCase(SqlAlchemyUnitOfWork(session_factory))
        use_case.execute(DATA_GZ.read_bytes())

        # el ciclo sigue identificado por las fechas del CSV y ya tiene
        # facturas -> reimporte bloqueado para usuarios comunes
        with pytest.raises(CicloTieneDatosError):
            use_case.execute(DATA_GZ.read_bytes())

        # el rollback del UoW deja la base intacta: nada se duplica
        with session_factory() as session:
            assert session.scalar(select(func.count()).select_from(FacturaOrm)) == 2
            assert (
                session.scalar(select(func.count()).select_from(ConsumoLineaOrm))
                == 8154
            )
            assert session.scalar(select(func.count()).select_from(CargoCicloOrm)) == 4

    def test_admin_puede_forzar_reemplazo_de_ciclo(self, postgres_engine, limpiar_db):
        session_factory = sessionmaker(bind=postgres_engine)
        use_case = ImportarCicloUseCase(SqlAlchemyUnitOfWork(session_factory))

        primero = use_case.execute(DATA_GZ.read_bytes())
        assert primero.facturas == 2

        segundo = use_case.execute(DATA_GZ.read_bytes(), forzar_reemplazo=True)
        assert segundo.ciclo_id == primero.ciclo_id
        assert segundo.facturas == 2

        with session_factory() as session:
            # la cantidad total sigue siendo la misma (reemplazo, no duplicado)
            assert session.scalar(select(func.count()).select_from(FacturaOrm)) == 2
            assert (
                session.scalar(select(func.count()).select_from(ConsumoLineaOrm))
                == 8154
            )
            assert session.scalar(select(func.count()).select_from(CargoCicloOrm)) == 4
