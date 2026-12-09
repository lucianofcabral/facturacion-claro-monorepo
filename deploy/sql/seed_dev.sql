-- =============================================================================
-- Seed de desarrollo: data falsa para levantar la app y ejercitar los endpoints.
--
-- Asume el esquema ya creado (sql/create_tables.sql). Idempotente: usa ids
-- explícitos y ON CONFLICT DO NOTHING, así se puede re-correr sin duplicar.
--
-- Fase A: catálogos + entidades operativas (ciclos, facturas, líneas, equipos,
-- cuotas, consumos, cierres, documentos).
-- Fase B: snapshot planilla/dataset por cierre (lo que lee el resumen por línea).
--
-- Credenciales de login:
--   admin / Admin123!   (rol admin)
--   user  / User1234!   (rol user)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Usuarios (bcrypt)
-- -----------------------------------------------------------------------------
INSERT INTO usuario (id, username, password_hash, role, active) VALUES
    (1, 'admin', '$2b$12$Rd3FzPQPzHkohkeTb5L7L.I34g7yWkYrqo/CF5oD3eVRjz4xg7/Jq', 'admin', TRUE),
    (2, 'user',  '$2b$12$bZz0nddC1c7Mss55t2mNt.DF6KYWBILQ7a0rSV4I8n6kbDUbuckCW', 'user',  TRUE)
ON CONFLICT (username) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Ciclos (solo uno puede estar active=true; índice parcial único)
-- -----------------------------------------------------------------------------
INSERT INTO ciclo (id, anio, mes, anio_mes, nombre_corto, nombre_largo, fecha_inicio, fecha_fin, active) VALUES
    (1, 2025, 8,  202508, '2025-08', 'Agosto 2025',     '2025-08-01', '2025-08-31', FALSE),
    (2, 2025, 9,  202509, '2025-09', 'Septiembre 2025', '2025-09-01', '2025-09-30', FALSE),
    (3, 2025, 10, 202510, '2025-10', 'Octubre 2025',    '2025-10-01', '2025-10-31', FALSE),
    (4, 2025, 11, 202511, '2025-11', 'Noviembre 2025',  '2025-11-01', '2025-11-30', TRUE)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Catálogos: conceptos y planes
-- -----------------------------------------------------------------------------
INSERT INTO concepto (id, id_concepto, descripcion, tipo_concepto, extra_factura) VALUES
    (1, 'ABO_MENS', 'Abono Mensual',        'Abonos y Servicios Mensuales'::enum_tipo_concepto, FALSE),
    (2, 'EXC_DAT',  'Excedente Datos',      'Excedentes'::enum_tipo_concepto,                  FALSE),
    (3, 'IVA',      'IVA',                  'A nivel de Cuenta'::enum_tipo_concepto,           TRUE),
    (4, 'CUO_EQ',   'Cuota Equipo',         'Excedentes'::enum_tipo_concepto,                  FALSE),
    (5, '00883',    'IIBB',                 'A nivel de Cuenta'::enum_tipo_concepto,           TRUE),
    (6, 'IMINT',    'Impuesto Interno',     'A nivel de Cuenta'::enum_tipo_concepto,           TRUE),
    (7, 'IINTP',    'Impuesto Int. Equipos','A nivel de Cuenta'::enum_tipo_concepto,           TRUE),
    (8, 'EXC_VOZ',  'Excedente Voz',        'Excedentes'::enum_tipo_concepto,                  FALSE)
ON CONFLICT (id_concepto) DO NOTHING;

INSERT INTO plan (id, id_plan, descripcion, tipo_plan, active) VALUES
    (1, 'PLAN_MOVIL',    'Plan Móvil 10GB',  'Servicios Móviles'::enum_tipo_plan, TRUE),
    (2, 'PLAN_FIJO',     'Plan Fijo 50MB',   'Servicios Fijos'::enum_tipo_plan,   TRUE),
    (3, 'PLAN_MOV20',  'Plan Móvil 20GB',  'Servicios Móviles'::enum_tipo_plan, TRUE),
    (4, 'PLAN_F100',   'Plan Fijo 100MB',  'Servicios Fijos'::enum_tipo_plan,   FALSE)
ON CONFLICT (id_plan) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Cobranzas
-- -----------------------------------------------------------------------------
INSERT INTO cobranza (id, cod_cobranza, descripcion) VALUES
    (1, 'COB_01', 'Cobranza Principal'),
    (2, 'COB_02', 'Cobranza Empresas'),
    (3, 'COB_03', 'Cobranza Empleados'),
    (4, 'COB_04', 'Cobranza Concejo')
ON CONFLICT (cod_cobranza) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Líneas (condiciones variadas, algunas suspendidas/inactivas)
-- -----------------------------------------------------------------------------
INSERT INTO linea (id, nro_linea, cobranza_id, condicion, propietario, usuario, obs, suspendida, active) VALUES
    (1,  '3511234567', 1, 'SM'::enum_condiciones,                        'Juan Pérez',       'juan.perez',       NULL,               FALSE, TRUE),
    (2,  '3517654321', 1, 'Empleados'::enum_condiciones,                 'María López',      'maria.lopez',      NULL,               FALSE, TRUE),
    (3,  '3511112222', 2, 'Productores'::enum_condiciones,               'Carlos Gómez',     'carlos.gomez',     NULL,               FALSE, TRUE),
    (4,  '3513334444', 2, 'SM'::enum_condiciones,                        'Ana Torres',       'ana.torres',       NULL,               FALSE, TRUE),
    (5,  '3515556666', 3, 'Empleados'::enum_condiciones,                 'Luis Díaz',        'luis.diaz',        NULL,               TRUE,  TRUE),
    (6,  '3517778888', 3, 'Empleados Solo Excedentes'::enum_condiciones, 'Marta Ruiz',       'marta.ruiz',       NULL,               FALSE, TRUE),
    (7,  '3519990000', 4, 'Concejo'::enum_condiciones,                   'Pedro Suárez',     'pedro.suarez',     NULL,               FALSE, TRUE),
    (8,  '3511212121', 4, 'Concejo'::enum_condiciones,                   'Laura Núñez',      'laura.nunez',      NULL,               FALSE, TRUE),
    (9,  '3512323232', 1, 'Otros'::enum_condiciones,                     'Diego Vega',       'diego.vega',       NULL,               FALSE, FALSE),
    (10, '3513434343', 1, 'SM'::enum_condiciones,                        'Sofía Molina',     'sofia.molina',     NULL,               FALSE, TRUE),
    (11, '3514545454', 2, 'No Existe'::enum_condiciones,                 'Tomás Castro',     'tomas.castro',     NULL,               FALSE, TRUE),
    (12, '3515656565', 2, 'Empleados'::enum_condiciones,                 'Camila Romero',    'camila.romero',    NULL,               TRUE,  TRUE),
    (13, '3516767676', 3, 'Productores'::enum_condiciones,               'Bruno Acosta',     'bruno.acosta',     NULL,               FALSE, TRUE),
    (14, '3517878787', 4, 'SM'::enum_condiciones,                        'Valentina Ríos',   'valentina.rios',   NULL,               FALSE, TRUE),
    (15, '3518989898', 1, 'Empleados Solo Excedentes'::enum_condiciones, 'Julián Pereyra',   'julian.pereyra',   NULL,               FALSE, TRUE),
    (16, '3519090909', 3, 'Concejo'::enum_condiciones,                   'Florencia Aguirre','flor.aguirre',     NULL,               FALSE, TRUE)
ON CONFLICT (nro_linea) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Facturas (dos por ciclo: una normal y una de cargos)
-- -----------------------------------------------------------------------------
INSERT INTO factura (id, ciclo_id, nro_factura, fecha_emision, fecha_vencimiento, tipo_factura) VALUES
    (1, 1, 'FAC-2025-08-0001', '2025-08-28', '2025-09-10', 'Factura'::enum_tipo_factura),
    (2, 1, 'FAC-2025-08-0002', '2025-08-28', '2025-09-10', 'Factura Cargos'::enum_tipo_factura),
    (3, 2, 'FAC-2025-09-0001', '2025-09-28', '2025-10-10', 'Factura'::enum_tipo_factura),
    (4, 2, 'FAC-2025-09-0002', '2025-09-28', '2025-10-10', 'Factura Cargos'::enum_tipo_factura),
    (5, 3, 'FAC-2025-10-0001', '2025-10-28', '2025-11-10', 'Factura'::enum_tipo_factura),
    (6, 3, 'FAC-2025-10-0002', '2025-10-28', '2025-11-10', 'Factura Cargos'::enum_tipo_factura),
    (7, 4, 'FAC-2025-11-0001', '2025-11-28', '2025-12-10', 'Factura'::enum_tipo_factura),
    (8, 4, 'FAC-2025-11-0002', '2025-11-28', '2025-12-10', 'Factura Cargos'::enum_tipo_factura)
ON CONFLICT (nro_factura, ciclo_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Cargos de ciclo (impuestos y cargos a nivel de cuenta)
-- -----------------------------------------------------------------------------
INSERT INTO cargo_ciclo (id, concepto_id, factura_id, cantidad, monto_neto, monto_impuestos, monto_bruto) VALUES
    (1, 5, 2, 1, 100.00, 21.00,  121.00),
    (2, 6, 2, 1,  50.00, 10.50,   60.50),
    (3, 5, 4, 1, 110.00, 23.10,  133.10),
    (4, 6, 4, 1,  55.00, 11.55,   66.55),
    (5, 5, 6, 1, 120.00, 25.20,  145.20),
    (6, 6, 6, 1,  60.00, 12.60,   72.60),
    (7, 7, 6, 1,  80.00, 16.80,   96.80),
    (8, 5, 8, 1, 130.00, 27.30,  157.30),
    (9, 6, 8, 1,  65.00, 13.65,   78.65)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Equipos (cuotas de equipos vendidos con las líneas)
-- -----------------------------------------------------------------------------
INSERT INTO equipo (id, linea_id, cobranza_id, condicion, aniomes_primera_cuota, aniomes_ultima_cuota, cant_cuotas, descripcion, nro_serie, valor_equipo_neto, valor_equipo_impuestos, valor_equipo_bruto) VALUES
    (1, 1, 1, 'SM'::enum_condiciones,          202508, 202511, 4, 'iPhone 15',   'SERIE-0001', 8000.00, 1680.00, 9680.00),
    (2, 3, 2, 'Productores'::enum_condiciones, 202509, 202511, 3, 'Samsung S24', 'SERIE-0002', 6000.00, 1260.00, 7260.00),
    (3, 5, 3, 'Empleados'::enum_condiciones,   202510, 202511, 2, 'Motorola G84','SERIE-0003', 2000.00,  420.00, 2420.00),
    (4, 8, 4, 'Concejo'::enum_condiciones,     202509, 202511, 3, 'iPhone 13',   'SERIE-0004', 6000.00, 1260.00, 7260.00),
    (5, 2, 1, 'Empleados'::enum_condiciones,   202510, 202511, 2, 'Xiaomi 12',   'SERIE-0005', 3000.00,  630.00, 3630.00)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Cuotas de equipos (una fila por equipo + ciclo + número de cuota)
-- -----------------------------------------------------------------------------
INSERT INTO cuota_equipo (equipo_id, cobranza_id, condicion, ciclo_id, nro_cuota, monto_cuota_neto, monto_cuota_impuestos, monto_cuota_bruto) VALUES
    -- iPhone 15 (4 cuotas)
    (1, 1, 'SM'::enum_condiciones,          1, 1, 2000.00, 420.00, 2420.00),
    (1, 1, 'SM'::enum_condiciones,          2, 2, 2000.00, 420.00, 2420.00),
    (1, 1, 'SM'::enum_condiciones,          3, 3, 2000.00, 420.00, 2420.00),
    (1, 1, 'SM'::enum_condiciones,          4, 4, 2000.00, 420.00, 2420.00),
    -- Samsung S24 (3 cuotas)
    (2, 2, 'Productores'::enum_condiciones, 2, 1, 2000.00, 420.00, 2420.00),
    (2, 2, 'Productores'::enum_condiciones, 3, 2, 2000.00, 420.00, 2420.00),
    (2, 2, 'Productores'::enum_condiciones, 4, 3, 2000.00, 420.00, 2420.00),
    -- Motorola G84 (2 cuotas)
    (3, 3, 'Empleados'::enum_condiciones,   3, 1, 1000.00, 210.00, 1210.00),
    (3, 3, 'Empleados'::enum_condiciones,   4, 2, 1000.00, 210.00, 1210.00),
    -- iPhone 13 (3 cuotas)
    (4, 4, 'Concejo'::enum_condiciones,     2, 1, 2000.00, 420.00, 2420.00),
    (4, 4, 'Concejo'::enum_condiciones,     3, 2, 2000.00, 420.00, 2420.00),
    (4, 4, 'Concejo'::enum_condiciones,     4, 3, 2000.00, 420.00, 2420.00),
    -- Xiaomi 12 (2 cuotas)
    (5, 1, 'Empleados'::enum_condiciones,   3, 1, 1500.00, 315.00, 1815.00),
    (5, 1, 'Empleados'::enum_condiciones,   4, 2, 1500.00, 315.00, 1815.00)
ON CONFLICT (equipo_id, ciclo_id, nro_cuota) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Consumos de línea (abonos y excedentes por factura)
-- -----------------------------------------------------------------------------
INSERT INTO consumo_linea (id, factura_id, plan_id, linea_id, concepto_id, equipo_id, cantidad, monto_neto, monto_impuestos, monto_bruto) VALUES
    (1,  1, 1, 1,  1, NULL, 1,   800.00, 168.00,  968.00),
    (2,  1, 2, 2,  1, NULL, 1,   650.00, 136.50,  786.50),
    (3,  1, 1, 3,  1, NULL, 1,   750.00, 157.50,  907.50),
    (4,  1, 1, 10, 8, NULL, 1.5, 120.00,  25.20,  145.20),
    (5,  3, 1, 1,  1, NULL, 1,   820.00, 172.20,  992.20),
    (6,  3, 2, 2,  1, NULL, 1,   700.00, 147.00,  847.00),
    (7,  3, 3, 4,  1, NULL, 1,   900.00, 189.00, 1089.00),
    (8,  3, 2, 6,  2, NULL, 2,   200.00,  42.00,  242.00),
    (9,  5, 1, 1,  1, NULL, 1,   850.00, 178.50, 1028.50),
    (10, 5, 3, 3,  1, NULL, 1,   780.00, 163.80,  943.80),
    (11, 5, 2, 7,  1, NULL, 1,   620.00, 130.20,  750.20),
    (12, 5, 1, 11, 2, NULL, 1.5, 150.00,  31.50,  181.50),
    (13, 7, 1, 1,  1, NULL, 1,   800.00, 168.00,  968.00),
    (14, 7, 2, 2,  1, NULL, 1,   700.00, 147.00,  847.00),
    (15, 7, 1, 10, 1, NULL, 1,   820.00, 172.20,  992.20),
    -- IVA 27% (para que las cards muestren iva27 > 0)
    (16, 1, 1, 4,  1, NULL, 1,  1000.00, 270.00, 1270.00),
    (17, 3, 1, 1,  1, NULL, 1,   900.00, 243.00, 1143.00),
    (18, 5, 2, 6,  2, NULL, 2,   300.00,  81.00,  381.00),
    (19, 7, 2, 8,  1, NULL, 1,  1100.00, 297.00, 1397.00)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Cierres (uno vigente por ciclo)
-- -----------------------------------------------------------------------------
INSERT INTO cierre (id, ciclo_id, fecha_cierre, vigente) VALUES
    (1, 1, '2025-09-05 12:00:00', TRUE),
    (2, 2, '2025-10-05 12:00:00', TRUE),
    (3, 3, '2025-11-05 12:00:00', TRUE),
    (4, 4, '2025-12-05 12:00:00', TRUE)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Documentos (para que /ciclos muestre cant_documentos > 0)
-- -----------------------------------------------------------------------------
INSERT INTO documento (document_hash, tipo, nombre, contenido, tamanio, mime, descripcion, ciclo_id, cierre_id) VALUES
    ('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'factura_pdf', 'factura-2025-08.pdf',  NULL, 0, 'application/pdf', '', 1, 1),
    ('bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb', 'factura_pdf', 'factura-2025-09.pdf',  NULL, 0, 'application/pdf', '', 2, 2),
    ('cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc', 'factura_pdf', 'factura-2025-10.pdf',  NULL, 0, 'application/pdf', '', 3, 3),
    ('dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd', 'factura_pdf', 'factura-2025-11.pdf',  NULL, 0, 'application/pdf', '', 4, 4),
    ('eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee', 'resumen',     'resumen-2025-10.xlsx', NULL, 0, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '', 3, 3),
    ('ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff', 'resumen',     'resumen-2025-11.xlsx', NULL, 0, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '', 4, 4)
ON CONFLICT (document_hash) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Planillas (una fila por tipo de "excel" que genera el cierre)
--
-- El resumen por línea (ResumenLineasCierreUseCase) lee SOLO el snapshot
-- persistido de la planilla cuyo nombre contiene 'general'. CerrarCicloUseCase
-- la crea con get-or-create por nombre, con esta misma descripción.
-- -----------------------------------------------------------------------------
INSERT INTO planilla (id, nombre, descripcion) VALUES
    (1, 'general', 'Dataset general por linea')
ON CONFLICT (nombre) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Datasets (snapshot JSONB del cierre vigente, uno por cierre + planilla)
--
-- Shape exacto que persiste CerrarCicloUseCase:
--   {"columnas": [<COLUMNAS_DATASET_GENERAL>],
--    "filas":    [{"Nro Linea": ..., "Cod Cobranza": ..., ...}, ...]}
--
-- `filas` se arma acá con la MISMA agregación que DATASET_GENERAL_QUERY
-- (src/.../repos/sql_dataset_repo.py) sobre los datos ya seedeados: consumos
-- por línea con equipo_id NULL, cuotas de equipo del ciclo y solo líneas
-- activas. Así el snapshot queda consistente con las tablas vivas sin
-- duplicar valores a mano.
-- -----------------------------------------------------------------------------
WITH con AS (
    SELECT f.ciclo_id,
           cl.linea_id,
           l.cobranza_id,
           l.condicion,
           SUM(cl.monto_neto)      AS neto,
           SUM(cl.monto_impuestos) AS imp,
           SUM(cl.monto_bruto)     AS bruto
    FROM consumo_linea cl
    JOIN factura f ON f.id = cl.factura_id
    JOIN linea l   ON l.id = cl.linea_id
    WHERE cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
    GROUP BY f.ciclo_id, cl.linea_id, l.cobranza_id, l.condicion
),
cuo AS (
    SELECT cq.ciclo_id,
           eq.linea_id,
           cq.cobranza_id,
           cq.condicion,
           COUNT(DISTINCT eq.id)         AS equipos,
           SUM(cq.monto_cuota_neto)      AS cuota_neto,
           SUM(cq.monto_cuota_impuestos) AS cuota_imp,
           SUM(cq.monto_cuota_bruto)     AS cuota_bruto
    FROM cuota_equipo cq
    JOIN equipo eq ON eq.id = cq.equipo_id
    GROUP BY cq.ciclo_id, eq.linea_id, cq.cobranza_id, cq.condicion
),
claves AS (
    SELECT ciclo_id, linea_id, cobranza_id, condicion FROM con
    UNION
    SELECT ciclo_id, linea_id, cobranza_id, condicion FROM cuo
),
filas AS (
    SELECT
        k.ciclo_id,
        l.nro_linea,
        c.cod_cobranza,
        c.descripcion                          AS cobranza,
        COALESCE(con.condicion, cuo.condicion) AS condicion,
        l.propietario,
        l.usuario,
        COALESCE(con.neto, 0)                  AS monto_neto,
        COALESCE(con.imp, 0)                   AS monto_impuestos,
        COALESCE(con.bruto, 0)                 AS monto_total,
        COALESCE(cuo.equipos, 0)               AS equipos,
        COALESCE(cuo.cuota_neto, 0)            AS monto_cuota_neto,
        COALESCE(cuo.cuota_imp, 0)             AS monto_cuota_impuestos,
        COALESCE(cuo.cuota_bruto, 0)           AS monto_cuota_total
    FROM claves k
    JOIN linea l ON l.id = k.linea_id
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.ciclo_id    = k.ciclo_id
                 AND con.linea_id    = k.linea_id
                 AND con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.ciclo_id    = k.ciclo_id
                 AND cuo.linea_id    = k.linea_id
                 AND cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    WHERE l.active
),
snapshots AS (
    SELECT
        f.ciclo_id,
        jsonb_agg(
            jsonb_build_object(
                'Nro Linea',             f.nro_linea,
                'Cod Cobranza',          f.cod_cobranza,
                'Cobranza',              f.cobranza,
                'Condicion',             f.condicion,
                'Propietario',           f.propietario,
                'Usuario',               f.usuario,
                'Monto Neto',            f.monto_neto,
                'Monto Impuestos',       f.monto_impuestos,
                'Monto Total',           f.monto_total,
                'Equipos',               f.equipos,
                'Monto Cuota Neto',      f.monto_cuota_neto,
                'Monto Cuota Impuestos', f.monto_cuota_impuestos,
                'Monto Cuota Total',     f.monto_cuota_total
            )
            ORDER BY f.nro_linea, f.cod_cobranza
        ) AS filas
    FROM filas f
    GROUP BY f.ciclo_id
)
INSERT INTO dataset (cierre_id, planilla_id, datos)
SELECT
    ci.id,
    p.id,
    jsonb_build_object(
        'columnas', jsonb_build_array(
            'Nro Linea',
            'Cod Cobranza',
            'Cobranza',
            'Condicion',
            'Propietario',
            'Usuario',
            'Monto Neto',
            'Monto Impuestos',
            'Monto Total',
            'Equipos',
            'Monto Cuota Neto',
            'Monto Cuota Impuestos',
            'Monto Cuota Total'
        ),
        'filas', COALESCE(s.filas, '[]'::jsonb)
    )
FROM cierre ci
CROSS JOIN (SELECT id FROM planilla WHERE nombre = 'general') p
LEFT JOIN snapshots s ON s.ciclo_id = ci.ciclo_id
ON CONFLICT (cierre_id, planilla_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- Alinear las secuencias SERIAL con los ids explícitos (evita colisiones al
-- insertar después desde la app).
-- -----------------------------------------------------------------------------
SELECT setval(pg_get_serial_sequence('usuario', 'id'),        (SELECT COALESCE(MAX(id), 1) FROM usuario));
SELECT setval(pg_get_serial_sequence('ciclo', 'id'),          (SELECT COALESCE(MAX(id), 1) FROM ciclo));
SELECT setval(pg_get_serial_sequence('concepto', 'id'),       (SELECT COALESCE(MAX(id), 1) FROM concepto));
SELECT setval(pg_get_serial_sequence('plan', 'id'),           (SELECT COALESCE(MAX(id), 1) FROM plan));
SELECT setval(pg_get_serial_sequence('cobranza', 'id'),       (SELECT COALESCE(MAX(id), 1) FROM cobranza));
SELECT setval(pg_get_serial_sequence('linea', 'id'),          (SELECT COALESCE(MAX(id), 1) FROM linea));
SELECT setval(pg_get_serial_sequence('factura', 'id'),        (SELECT COALESCE(MAX(id), 1) FROM factura));
SELECT setval(pg_get_serial_sequence('cargo_ciclo', 'id'),    (SELECT COALESCE(MAX(id), 1) FROM cargo_ciclo));
SELECT setval(pg_get_serial_sequence('consumo_linea', 'id'),  (SELECT COALESCE(MAX(id), 1) FROM consumo_linea));
SELECT setval(pg_get_serial_sequence('equipo', 'id'),         (SELECT COALESCE(MAX(id), 1) FROM equipo));
SELECT setval(pg_get_serial_sequence('cierre', 'id'),         (SELECT COALESCE(MAX(id), 1) FROM cierre));
SELECT setval(pg_get_serial_sequence('planilla', 'id'),       (SELECT COALESCE(MAX(id), 1) FROM planilla));
