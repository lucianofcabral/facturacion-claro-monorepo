CREATE EXTENSION IF NOT EXISTS citext;

CREATE TYPE enum_tipo_factura AS ENUM (
	'Factura',
	'Factura Cargos',
	'Otros'
);

CREATE TYPE enum_tipo_plan AS ENUM (
	'Servicios Móviles',
	'Servicios Fijos'
);

CREATE TYPE enum_condiciones AS ENUM (
	'No Existe',
	'SM' ,
	'Productores' ,
	'Empleados' ,
	'Concejo' ,
	'Empleados Solo Excedentes' ,
	'Otros' 
);

CREATE TYPE enum_tipo_concepto AS ENUM (
	'Abonos y Servicios Mensuales',
	'Excedentes',
	'A nivel de Cuenta'
);

CREATE TABLE ciclo (
    id SERIAL,
    anio INTEGER NOT NULL,
    mes INTEGER NOT NULL,
    anio_mes INTEGER NOT NULL,
    nombre_corto VARCHAR(10) NOT NULL,
    nombre_largo VARCHAR(50) NOT NULL,
    fecha_inicio date NULL,
    fecha_fin date NULL,
    active bool DEFAULT FALSE,
    CONSTRAINT ciclo_pkey PRIMARY KEY (id),
    CONSTRAINT uq_anop_mes UNIQUE (anio, mes)
);

CREATE INDEX idx_ciclo_anio ON ciclo (anio);

CREATE INDEX idx_ciclo_fecha_inicio ON ciclo (fecha_inicio);

CREATE INDEX idx_ciclo_fecha_fin ON ciclo (fecha_fin);

-- Un índice parcial para garantizar que solo haya UN ciclo active a la vez
CREATE UNIQUE INDEX idx_un_solo_ciclo_active ON ciclo (active)
WHERE
    active = TRUE;

CREATE TABLE factura (
    id SERIAL PRIMARY KEY,
    ciclo_id INTEGER NOT NULL,
    nro_factura VARCHAR(35) NOT NULL,
    fecha_emision date NULL,
    fecha_vencimiento date NULL,
    tipo_factura enum_tipo_factura NOT NULL,
    CONSTRAINT uq_nro_factura_ciclo UNIQUE (nro_factura, ciclo_id),
    CONSTRAINT fk_ciclo FOREIGN KEY (ciclo_id) REFERENCES ciclo (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_nro_factura_longitud CHECK (
        LENGTH(nro_factura) BETWEEN 3 AND 35
    )
);

CREATE TABLE concepto (
    id serial PRIMARY KEY,
    id_concepto CITEXT NOT NULL,
    descripcion CITEXT NULL,
    tipo_concepto enum_tipo_concepto NULL,
    extra_factura BOOLEAN NULL,
    CONSTRAINT uq_id_concepto UNIQUE (id_concepto),
    CONSTRAINT chk_id_concepto_longitud CHECK (
        LENGTH(id_concepto) BETWEEN 3 AND 10
    )
);

CREATE INDEX idx_tipo_concepto ON concepto (tipo_concepto);

CREATE TABLE plan (
    id serial PRIMARY KEY,
    id_plan CITEXT NOT NULL,
    descripcion CITEXT,
    tipo_plan enum_tipo_plan NULL,
    active bool DEFAULT TRUE,
    CONSTRAINT uq_id_plan UNIQUE (id_plan),
    CONSTRAINT chk_id_plan_longitud CHECK (
        LENGTH(id_plan) BETWEEN 3 AND 10
    )
);

CREATE INDEX idx_tipo_plan ON plan (tipo_plan);

CREATE TABLE cobranza (
    id serial PRIMARY KEY,
    cod_cobranza CITEXT NOT NULL,
    descripcion CITEXT NOT NULL,
    CONSTRAINT uq_cod_cobranza UNIQUE (cod_cobranza),
    CONSTRAINT chk_cod_cobranza_longitud CHECK (
        LENGTH(cod_cobranza) BETWEEN 3 AND 12
    ),
    CONSTRAINT chk_descripcion_longitud CHECK (
        LENGTH(descripcion) BETWEEN 3 AND 120
    )
);

CREATE TABLE linea (
    id serial PRIMARY KEY,
    nro_linea CITEXT NOT NULL,
    cobranza_id INTEGER NULL,
    condicion enum_condiciones NULL,
    propietario CITEXT NULL,
    usuario CITEXT NULL,
    obs citext NULL,
    suspendida bool DEFAULT FALSE,
    active bool DEFAULT TRUE,
    CONSTRAINT uq_nro_linea UNIQUE (nro_linea),
    CONSTRAINT fk_cobranza FOREIGN KEY (cobranza_id) REFERENCES cobranza (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE INDEX idx_condicion ON linea (condicion);

CREATE INDEX idx_condicion_cobranza ON linea (condicion, cobranza_id);

CREATE TABLE equipo (
    id serial PRIMARY KEY,
    linea_id INTEGER NOT NULL,
    descripcion CITEXT NULL,
    nro_serie CITEXT NULL,
    cobranza_id INTEGER NULL,
    condicion enum_condiciones NULL,
    aniomes_primera_cuota INTEGER NOT NULL,
    aniomes_ultima_cuota INTEGER NULL,
    cant_cuotas INTEGER NULL,
    valor_equipo_neto decimal(18, 2) NULL,
    valor_equipo_impuestos decimal(18, 2) NULL,
    valor_equipo_bruto decimal(18, 2) NULL,
    CONSTRAINT fk_linea FOREIGN KEY (linea_id) REFERENCES linea (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_cobranza FOREIGN KEY (cobranza_id) REFERENCES cobranza (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE INDEX idx_am_pri_cuota ON equipo (aniomes_primera_cuota);

CREATE INDEX idx_am_ult_cuo ON equipo (aniomes_ultima_cuota);

CREATE INDEX idx_ams ON equipo (
    aniomes_primera_cuota,
    aniomes_ultima_cuota
);

CREATE TABLE cuota_equipo (
    equipo_id INTEGER NOT NULL,
    cobranza_id INTEGER NOT NULL,
    condicion enum_condiciones NOT NULL,
    ciclo_id INTEGER NOT NULL,
    nro_cuota INTEGER NOT NULL,
    monto_cuota_neto decimal(18, 2) NOT NULL,
    monto_cuota_impuestos decimal(18, 2) NOT NULL,
    monto_cuota_bruto decimal(18, 2) NOT NULL,
    CONSTRAINT uq_cuota_equipo PRIMARY KEY (
        equipo_id,
        ciclo_id,
        nro_cuota
    ),
    CONSTRAINT fk_equipo FOREIGN KEY (equipo_id) REFERENCES equipo (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_cobranza FOREIGN KEY (cobranza_id) REFERENCES cobranza (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_ciclo FOREIGN KEY (ciclo_id) REFERENCES ciclo (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE cargo_ciclo (
    id serial PRIMARY KEY,
    concepto_id INTEGER NOT NULL,
    factura_id INTEGER NOT NULL,
    cantidad REAL DEFAULT 0,
    monto_neto DECIMAL(18, 2) DEFAULT 0,
    monto_impuestos DECIMAL(18, 2) DEFAULT 0,
    monto_bruto DECIMAL(18, 2) DEFAULT 0,
    CONSTRAINT fk_concepto FOREIGN KEY (concepto_id) REFERENCES concepto (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_factura FOREIGN KEY (factura_id) REFERENCES factura (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE consumo_linea (
    id serial PRIMARY KEY,
    factura_id INTEGER NOT NULL,
    plan_id INTEGER,
    linea_id INTEGER NOT NULL,
    concepto_id INTEGER NOT NULL,
    equipo_id INTEGER NULL,
    cantidad REAL DEFAULT 0,
    monto_neto DECIMAL(18, 2) DEFAULT 0,
    monto_impuestos DECIMAL(18, 2) DEFAULT 0,
    monto_bruto DECIMAL(18, 2) DEFAULT 0,
    CONSTRAINT fk_concepto FOREIGN KEY (concepto_id) REFERENCES concepto (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_factura FOREIGN KEY (factura_id) REFERENCES factura (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_linea FOREIGN KEY (linea_id) REFERENCES linea (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_plan FOREIGN KEY (plan_id) REFERENCES plan (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_equipo FOREIGN KEY (equipo_id) REFERENCES equipo (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE INDEX idx_consumo_linea_equipo ON consumo_linea (equipo_id);

-- El ciclo/evento de cierre
CREATE TABLE cierre (
    id SERIAL PRIMARY KEY,
    ciclo_id INTEGER NOT NULL,
    fecha_cierre TIMESTAMP DEFAULT now(),
    vigente BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_ciclo FOREIGN KEY (ciclo_id) REFERENCES ciclo (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Un índice parcial para garantizar que solo haya UN cierre vigente por ciclo
CREATE UNIQUE INDEX idx_un_solo_cierre_vigente ON cierre (ciclo_id)
WHERE
    vigente = TRUE;

CREATE TABLE documento (
    document_hash CHAR(64) NOT NULL,
    tipo VARCHAR(100) NOT NULL,
    nombre VARCHAR(255) NOT NULL,
    contenido BYTEA NULL,
    tamanio INTEGER NOT NULL DEFAULT 0,
    mime VARCHAR(100) NOT NULL DEFAULT '',
    descripcion VARCHAR(500) NOT NULL DEFAULT '',
    ciclo_id INTEGER NOT NULL,
    cierre_id INTEGER NULL,
    creado TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT documento_pkey PRIMARY KEY (document_hash),
    CONSTRAINT documento_document_hash_len CHECK (
        char_length(document_hash) = 64
    ),
    CONSTRAINT fk_ciclo FOREIGN KEY (ciclo_id) REFERENCES ciclo (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_documento_cierre FOREIGN KEY (cierre_id) REFERENCES cierre (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT documento_type_len CHECK (char_length(tipo) >= 1),
    CONSTRAINT documento_name_len CHECK (char_length(nombre) >= 1),
    CONSTRAINT documento_size_nonneg CHECK (tamanio >= 0)
);

CREATE INDEX idx_documento_cierre ON documento (cierre_id);

CREATE TABLE planilla (
    id serial PRIMARY KEY,
    nombre VARCHAR(45) NOT NULL,
    descripcion VARCHAR(255) NULL,
    CONSTRAINT uq_nombre_planilla UNIQUE (nombre)
);

-- Cada "excel" generado en ese cierre, uno por fila
CREATE TABLE dataset (
    cierre_id INTEGER NOT NULL,
    planilla_id INTEGER NOT NULL,
    datos JSONB NOT NULL,
    CONSTRAINT pk_dataset PRIMARY KEY (cierre_id, planilla_id),
    CONSTRAINT fk_cierre FOREIGN KEY (cierre_id) REFERENCES cierre (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_planilla FOREIGN KEY (planilla_id) REFERENCES planilla (id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE usuario (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    active BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Índices FK para la query de totales de factura (FACTURA_VALORES_QUERY).
-- Sin estos índices, cada subconsulta SUM de la query barre tablas enteras
-- y el listado de ciclos se degrada a segundos (N+1 amplificado).
CREATE INDEX idx_factura_ciclo ON factura (ciclo_id);
CREATE INDEX idx_consumo_linea_factura ON consumo_linea (factura_id);
CREATE INDEX idx_consumo_linea_concepto ON consumo_linea (concepto_id);
CREATE INDEX idx_consumo_linea_plan ON consumo_linea (plan_id);
CREATE INDEX idx_cargo_ciclo_factura ON cargo_ciclo (factura_id);
CREATE INDEX idx_cargo_ciclo_concepto ON cargo_ciclo (concepto_id);

-- Índices de performance adicionales (ver add_performance_indexes.sql).
CREATE INDEX idx_consumo_linea_linea ON consumo_linea (linea_id);
CREATE INDEX idx_cuota_equipo_ciclo ON cuota_equipo (ciclo_id);
CREATE INDEX idx_documento_ciclo ON documento (ciclo_id);