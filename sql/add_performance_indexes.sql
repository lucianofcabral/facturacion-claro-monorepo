-- Índices de performance para las consultas calientes.
--
-- Aplicar contra una base ya existente (idempotente):
--
--   docker exec -i fact-claro-db psql -U claro -d fact_claro < sql/add_performance_indexes.sql
--
-- Agrupa:
--   1. índices nuevos (faltantes en el esquema anterior);
--   2. índices FK que ya estaban en create_tables.sql pero NO declarados en
--      los modelos ORM (create_all no los creaba en bases levantadas con
--      init_db / backup restaurado). Se incluyen acá con IF NOT EXISTS para
--      que un solo script garantice el estado completo.

-- ---------------------------------------------------------------------------
-- Índices nuevos
-- ---------------------------------------------------------------------------

-- consumo_linea.linea_id: los filtros de la UI (nro_linea, cod_cobranza,
-- condicion) y los resúmenes por tipo hacen join por linea_id sin índice;
-- hoy barren las 235k filas de consumo_linea.
CREATE INDEX IF NOT EXISTS idx_consumo_linea_linea
    ON consumo_linea (linea_id);

-- cuota_equipo.ciclo_id: FACTURA_VALORES_QUERY suma por ciclo_id en tres
-- subconsultas; la PK (equipo_id, ciclo_id, nro_cuota) no sirve para filtrar
-- solo por ciclo_id.
CREATE INDEX IF NOT EXISTS idx_cuota_equipo_ciclo
    ON cuota_equipo (ciclo_id);

-- documento.ciclo_id: contar_documentos agrupa por ciclo_id en el listado de
-- ciclos; solo existía idx_documento_cierre (cierre_id).
CREATE INDEX IF NOT EXISTS idx_documento_ciclo
    ON documento (ciclo_id);

-- ---------------------------------------------------------------------------
-- Índices FK que ya estaban en create_tables.sql pero no en los modelos ORM
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_factura_ciclo
    ON factura (ciclo_id);

CREATE INDEX IF NOT EXISTS idx_consumo_linea_factura
    ON consumo_linea (factura_id);

CREATE INDEX IF NOT EXISTS idx_consumo_linea_concepto
    ON consumo_linea (concepto_id);

CREATE INDEX IF NOT EXISTS idx_consumo_linea_plan
    ON consumo_linea (plan_id);

CREATE INDEX IF NOT EXISTS idx_cargo_ciclo_factura
    ON cargo_ciclo (factura_id);

CREATE INDEX IF NOT EXISTS idx_cargo_ciclo_concepto
    ON cargo_ciclo (concepto_id);
