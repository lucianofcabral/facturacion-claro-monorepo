"""Tests unitarios de domain/entities.py.

No se cubre cada entity: se eligen casos representativos de cada
comportamiento no trivial (inmutabilidad, validaciones de Field,
igualdad/hash custom), que es donde vive el riesgo real.
"""

import pytest
from pydantic import ValidationError

from fact_claro_api.domain.entities import (
    CicloEntity,
    ConceptoEntity,
    DocumentoEntity,
    LineaEntity,
    PlanEntity,
)


class TestInmutabilidad:
    """Las entities son frozen=True: no deben poder mutarse tras crearse."""

    def test_no_permite_modificar_atributo(self):
        ciclo = CicloEntity(id=1, anio=2026, mes=1)

        with pytest.raises(ValidationError):
            ciclo.anio = 2027


class TestValidacionesDeCampo:
    """Field(min_length/max_length/pattern) debe rechazar valores inválidos."""

    @pytest.mark.parametrize("nro_linea", ["a", "abc"])
    def test_linea_rechaza_nro_linea_corto(self, nro_linea):
        with pytest.raises(ValidationError):
            LineaEntity(id=1, nro_linea=nro_linea)

    def test_linea_acepta_nro_linea_valido(self):
        linea = LineaEntity(id=1, nro_linea="1122334455")
        assert linea.nro_linea == "1122334455"

    def test_documento_rechaza_hash_con_formato_invalido(self):
        with pytest.raises(ValidationError):
            DocumentoEntity(
                document_hash="no-es-un-hash-valido",
                tipo="pdf",
                nombre="factura.pdf",
            )

    def test_documento_acepta_hash_sha256_valido(self):
        hash_valido = "a" * 64
        documento = DocumentoEntity(
            document_hash=hash_valido,
            ciclo_id=1,
            tipo="pdf",
            nombre="factura.pdf",
        )
        assert documento.document_hash == hash_valido


class TestIgualdadYHashCustom:
    """Algunas entities sobreescriben __eq__/__hash__ por clave de negocio,
    no por igualdad estructural default de Pydantic."""

    def test_concepto_entity_compara_solo_por_id_concepto(self):
        a = ConceptoEntity(id=1, id_concepto="DAT001", concepto="Datos")
        b = ConceptoEntity(id=2, id_concepto="DAT001", concepto="Otro texto")

        assert a == b

    def test_concepto_entity_distingue_id_concepto_distinto(self):
        a = ConceptoEntity(id=1, id_concepto="DAT001", concepto="Datos")
        b = ConceptoEntity(id=2, id_concepto="DAT002", concepto="Datos")

        assert a != b

    def test_plan_entity_compara_solo_por_id_plan(self):
        a = PlanEntity(id=1, id_plan="PLAN001", descripcion="Plan A")
        b = PlanEntity(id=2, id_plan="PLAN001", descripcion="Plan B")

        assert a == b

    def test_ciclo_entity_hash_depende_de_anio_y_mes(self):
        a = CicloEntity(id=1, anio=2026, mes=1)
        b = CicloEntity(id=2, anio=2026, mes=1, nombre_largo="distinto")

        assert hash(a) == hash(b)
