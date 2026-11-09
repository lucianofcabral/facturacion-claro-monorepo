"""Tests de los DTOs de creación (validación de dominio, sin infraestructura)."""

import pytest
from pydantic import ValidationError

from fact_claro_api.domain.domain_enums import TipoFacturaEnum
from fact_claro_api.domain.dto.create import FacturaCreate


class TestFacturaCreate:
    def test_nro_factura_no_numerico_rechazado(self):
        with pytest.raises(ValidationError) as excinfo:
            FacturaCreate(
                ciclo_id=1,
                nro_factura="ABC123",
                fecha_emision=None,
                fecha_vencimiento=None,
                tipo_factura=TipoFacturaEnum.CONSUMOS,
            )

        errores = excinfo.value.errors()
        assert errores[0]["loc"] == ("nro_factura",)
        assert "solo dígitos" in errores[0]["msg"]

    def test_nro_factura_numerico_ok(self):
        factura = FacturaCreate(
            ciclo_id=1,
            nro_factura="  123456  ",
            fecha_emision=None,
            fecha_vencimiento=None,
            tipo_factura=TipoFacturaEnum.CONSUMOS,
        )

        assert factura.nro_factura == "123456"

    def test_nro_factura_demasiado_corto_rechazado(self):
        with pytest.raises(ValidationError):
            FacturaCreate(
                ciclo_id=1,
                nro_factura="12",
                fecha_emision=None,
                fecha_vencimiento=None,
                tipo_factura=TipoFacturaEnum.CONSUMOS,
            )
