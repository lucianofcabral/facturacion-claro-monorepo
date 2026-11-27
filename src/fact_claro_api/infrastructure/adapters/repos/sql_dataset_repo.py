from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session, selectinload

from fact_claro_api.domain.dto.create import DatasetCreate
from fact_claro_api.domain.dto.edit import DatasetEdit
from fact_claro_api.domain.entities import DatasetEntity
from fact_claro_api.infrastructure.adapters.modelos_orm import (
    CicloOrm,
    CierreOrm,
    DatasetOrm,
)
from fact_claro_api.infrastructure.adapters.repos.helpers import to_dataset_entity

DATASET_GENERAL_QUERY = text(
    """
    WITH con AS (
        SELECT cl.linea_id,
               l.cobranza_id,
               l.condicion,
               SUM(cl.monto_neto)      AS neto,
               SUM(cl.monto_impuestos) AS imp,
               SUM(cl.monto_bruto)     AS bruto
        FROM consumo_linea cl
        JOIN factura f ON f.id = cl.factura_id
        JOIN linea l   ON l.id = cl.linea_id
        WHERE f.ciclo_id = :ciclo_id
          AND cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
        GROUP BY cl.linea_id, l.cobranza_id, l.condicion
    ),
    cuo AS (
        SELECT eq.linea_id,
               cq.cobranza_id,
               cq.condicion,
               COUNT(DISTINCT eq.id)         AS equipos,
               SUM(cq.monto_cuota_neto)      AS cuota_neto,
               SUM(cq.monto_cuota_impuestos) AS cuota_imp,
               SUM(cq.monto_cuota_bruto)     AS cuota_bruto
        FROM cuota_equipo cq
        JOIN equipo eq ON eq.id = cq.equipo_id
        WHERE cq.ciclo_id = :ciclo_id
        GROUP BY eq.linea_id, cq.cobranza_id, cq.condicion
    ),
    filas AS (
        SELECT linea_id, cobranza_id, condicion FROM con
        UNION
        SELECT linea_id, cobranza_id, condicion FROM cuo
    )
    SELECT
        l.nro_linea                           AS "Nro Linea",
        c.cod_cobranza                        AS "Cod Cobranza",
        c.descripcion                         AS "Cobranza",
        COALESCE(con.condicion, cuo.condicion) AS "Condicion",
        l.propietario                         AS "Propietario",
        l.usuario                             AS "Usuario",
        COALESCE(con.neto, 0)                 AS "Monto Neto",
        COALESCE(con.imp, 0)                  AS "Monto Impuestos",
        COALESCE(con.bruto, 0)                AS "Monto Total",
        COALESCE(cuo.equipos, 0)              AS "Equipos",
        COALESCE(cuo.cuota_neto, 0)           AS "Monto Cuota Neto",
        COALESCE(cuo.cuota_imp, 0)            AS "Monto Cuota Impuestos",
        COALESCE(cuo.cuota_bruto, 0)          AS "Monto Cuota Total"
    FROM filas k
    JOIN linea l ON l.id = k.linea_id
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.linea_id    = k.linea_id
                 AND con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.linea_id    = k.linea_id
                  AND cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                  AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    WHERE l.active
    ORDER BY l.nro_linea, c.cod_cobranza;
    """
)


DATASET_COBRANZA_QUERY = text(
    """
    WITH con AS (
        SELECT l.cobranza_id,
               l.condicion,
               COUNT(DISTINCT cl.linea_id) AS lineas,
               SUM(cl.monto_neto)          AS neto,
               SUM(cl.monto_impuestos)     AS imp,
               SUM(cl.monto_bruto)         AS bruto
        FROM consumo_linea cl
        JOIN factura f ON f.id = cl.factura_id
        JOIN linea l   ON l.id = cl.linea_id
        WHERE f.ciclo_id = :ciclo_id
          AND cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
        GROUP BY l.cobranza_id, l.condicion
    ),
    cuo AS (
        SELECT cq.cobranza_id,
               cq.condicion,
               COUNT(DISTINCT cq.equipo_id) AS equipos,
               SUM(cq.monto_cuota_neto)      AS cuota_neto,
               SUM(cq.monto_cuota_impuestos) AS cuota_imp,
               SUM(cq.monto_cuota_bruto)     AS cuota_bruto
        FROM cuota_equipo cq
        JOIN equipo eq ON eq.id = cq.equipo_id
        WHERE cq.ciclo_id = :ciclo_id
        GROUP BY cq.cobranza_id, cq.condicion
    ),
    lineas AS (
        SELECT lineas_cte.cobranza_id,
               lineas_cte.condicion,
               COUNT(*)                 AS total
        FROM (
            SELECT l.cobranza_id, l.condicion, cl.linea_id
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = :ciclo_id
              AND cl.equipo_id IS NULL
            UNION
            SELECT cq.cobranza_id, cq.condicion, eq.linea_id
            FROM cuota_equipo cq
            JOIN equipo eq ON eq.id = cq.equipo_id
            WHERE cq.ciclo_id = :ciclo_id
        ) lineas_cte
        GROUP BY lineas_cte.cobranza_id, lineas_cte.condicion
    ),
    filas AS (
        SELECT cobranza_id, condicion FROM con
        UNION
        SELECT cobranza_id, condicion FROM cuo
    )
    SELECT
        c.cod_cobranza                        AS "C\u00f3d. Cobranza",
        c.descripcion                         AS "Cobranza",
        COALESCE(con.condicion, cuo.condicion) AS "Condici\u00f3n",
        COALESCE(lineas.total, 0)             AS "Lineas",
        COALESCE(con.neto, 0)                 AS "Consumos Neto",
        COALESCE(con.imp, 0)                  AS "Consumos Imp",
        COALESCE(con.bruto, 0)                AS "Consumos Total",
        COALESCE(cuo.equipos, 0)              AS "Equipos",
        COALESCE(cuo.cuota_neto, 0)           AS "Cuota Neto",
        COALESCE(cuo.cuota_imp, 0)            AS "Cuota Imp.",
        COALESCE(cuo.cuota_bruto, 0)          AS "Cuota Total"
    FROM filas k
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                  AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN lineas ON lineas.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                     AND lineas.condicion   IS NOT DISTINCT FROM k.condicion
    ORDER BY c.cod_cobranza, k.condicion;
    """
)


DATASET_PRODUCTORES_OTROS_QUERY = text(
    """
    WITH con AS (
        SELECT l.cobranza_id,
               l.condicion,
               COUNT(DISTINCT cl.linea_id) AS lineas,
               SUM(cl.monto_neto)          AS neto,
               SUM(cl.monto_impuestos)     AS imp,
               SUM(cl.monto_bruto)         AS bruto
        FROM consumo_linea cl
        JOIN factura f ON f.id = cl.factura_id
        JOIN linea l   ON l.id = cl.linea_id
        WHERE f.ciclo_id = :ciclo_id
          AND cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
          AND l.condicion IN ('Productores', 'Otros', 'Concejo')
        GROUP BY l.cobranza_id, l.condicion
    ),
    cuo AS (
        SELECT cq.cobranza_id,
               l.condicion,
               COUNT(DISTINCT cq.equipo_id) AS equipos,
               SUM(cq.monto_cuota_neto)      AS cuota_neto,
               SUM(cq.monto_cuota_impuestos) AS cuota_imp,
               SUM(cq.monto_cuota_bruto)     AS cuota_bruto
        FROM cuota_equipo cq
        JOIN equipo eq ON eq.id = cq.equipo_id
        JOIN linea l   ON l.id = eq.linea_id
        WHERE cq.ciclo_id = :ciclo_id
          AND l.condicion IN ('Productores', 'Otros', 'Concejo')
        GROUP BY cq.cobranza_id, l.condicion
    ),
    lineas AS (
        SELECT lineas_cte.cobranza_id,
               lineas_cte.condicion,
               COUNT(*)                 AS total
        FROM (
            SELECT l.cobranza_id, l.condicion, cl.linea_id
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = :ciclo_id
              AND cl.equipo_id IS NULL
              AND l.condicion IN ('Productores', 'Otros', 'Concejo')
            UNION
            SELECT cq.cobranza_id, l.condicion, eq.linea_id
            FROM cuota_equipo cq
            JOIN equipo eq ON eq.id = cq.equipo_id
            JOIN linea l   ON l.id = eq.linea_id
            WHERE cq.ciclo_id = :ciclo_id
              AND l.condicion IN ('Productores', 'Otros', 'Concejo')
        ) lineas_cte
        GROUP BY lineas_cte.cobranza_id, lineas_cte.condicion
    ),
    filas AS (
        SELECT cobranza_id, condicion FROM con
        UNION
        SELECT cobranza_id, condicion FROM cuo
    )
    SELECT
        c.cod_cobranza                        AS "C\u00f3d. Cobranza",
        c.descripcion                         AS "Cobranza",
        COALESCE(con.condicion, cuo.condicion) AS "Condici\u00f3n",
        COALESCE(lineas.total, 0)             AS "Lineas",
        COALESCE(con.neto, 0)                 AS "Consumos Neto",
        COALESCE(con.imp, 0)                  AS "Consumos Imp",
        COALESCE(con.bruto, 0)                AS "Consumos Total",
        COALESCE(cuo.equipos, 0)              AS "Equipos",
        COALESCE(cuo.cuota_neto, 0)           AS "Cuota Neto",
        COALESCE(cuo.cuota_imp, 0)            AS "Cuota Imp.",
        COALESCE(cuo.cuota_bruto, 0)          AS "Cuota Total"
    FROM filas k
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                  AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN lineas ON lineas.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                     AND lineas.condicion   IS NOT DISTINCT FROM k.condicion
    ORDER BY c.cod_cobranza, k.condicion;
    """
)


DATASET_EMPLEADOS_QUERY = text(
    """
    WITH con AS (
        SELECT l.cobranza_id,
               l.condicion,
               COUNT(DISTINCT cl.linea_id) AS lineas,
               SUM(cl.monto_neto)          AS neto,
               SUM(cl.monto_impuestos)     AS imp,
               SUM(cl.monto_bruto)         AS bruto
        FROM consumo_linea cl
        JOIN factura f ON f.id = cl.factura_id
        JOIN linea l   ON l.id = cl.linea_id
        JOIN concepto c ON c.id = cl.concepto_id
        WHERE f.ciclo_id = :ciclo_id
          AND cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
          AND (l.condicion = 'Empleados'
               OR (l.condicion = 'Empleados Solo Excedentes' AND c.tipo_concepto = 'Excedentes'))
        GROUP BY l.cobranza_id, l.condicion
    ),
    cuo AS (
        SELECT cq.cobranza_id,
               cq.condicion,
               COUNT(DISTINCT cq.equipo_id) AS equipos,
               SUM(cq.monto_cuota_neto)      AS cuota_neto,
               SUM(cq.monto_cuota_impuestos) AS cuota_imp,
               SUM(cq.monto_cuota_bruto)     AS cuota_bruto
        FROM cuota_equipo cq
        JOIN equipo eq ON eq.id = cq.equipo_id
        WHERE cq.ciclo_id = :ciclo_id
          AND cq.condicion = 'Empleados'
        GROUP BY cq.cobranza_id, cq.condicion
    ),
    lineas AS (
        SELECT lineas_cte.cobranza_id,
               lineas_cte.condicion,
               COUNT(*)                 AS total
        FROM (
            SELECT l.cobranza_id, l.condicion, cl.linea_id
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN linea l   ON l.id = cl.linea_id
            JOIN concepto c ON c.id = cl.concepto_id
            WHERE f.ciclo_id = :ciclo_id
              AND cl.equipo_id IS NULL
              AND (l.condicion = 'Empleados'
                   OR (l.condicion = 'Empleados Solo Excedentes' AND c.tipo_concepto = 'Excedentes'))
            UNION
            SELECT cq.cobranza_id, cq.condicion, eq.linea_id
            FROM cuota_equipo cq
            JOIN equipo eq ON eq.id = cq.equipo_id
            WHERE cq.ciclo_id = :ciclo_id
              AND cq.condicion = 'Empleados'
        ) lineas_cte
        GROUP BY lineas_cte.cobranza_id, lineas_cte.condicion
    ),
    filas AS (
        SELECT cobranza_id, condicion FROM con
        UNION
        SELECT cobranza_id, condicion FROM cuo
    )
    SELECT
        c.cod_cobranza                        AS "C\u00f3d. Cobranza",
        c.descripcion                         AS "Cobranza",
        COALESCE(con.condicion, cuo.condicion) AS "Condici\u00f3n",
        COALESCE(lineas.total, 0)             AS "Lineas",
        COALESCE(con.neto, 0)                 AS "Consumos Neto",
        COALESCE(con.imp, 0)                  AS "Consumos Imp",
        COALESCE(con.bruto, 0)                AS "Consumos Total",
        COALESCE(cuo.equipos, 0)              AS "Equipos",
        COALESCE(cuo.cuota_neto, 0)           AS "Cuota Neto",
        COALESCE(cuo.cuota_imp, 0)            AS "Cuota Imp.",
        COALESCE(cuo.cuota_bruto, 0)          AS "Cuota Total"
    FROM filas k
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                  AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN lineas ON lineas.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                     AND lineas.condicion   IS NOT DISTINCT FROM k.condicion
    ORDER BY c.cod_cobranza, k.condicion;
    """
)


DATASET_SEGUROMETAL_QUERY = text(
    """
    WITH con AS (
        SELECT
            cl.linea_id,
            l.cobranza_id,
            l.condicion,
            COUNT(DISTINCT cl.linea_id) AS lineas,
            SUM(cl.monto_neto)          AS neto,
            SUM(cl.monto_impuestos)     AS imp,
            SUM(cl.monto_bruto)         AS bruto
        FROM consumo_linea cl
        JOIN factura f ON f.id = cl.factura_id
        JOIN linea l   ON l.id = cl.linea_id
        JOIN concepto c ON c.id = cl.concepto_id
        WHERE f.ciclo_id = :ciclo_id
          AND cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
          AND (
              l.condicion = 'SM'
              OR (l.condicion = 'Empleados Solo Excedentes'
                  AND c.tipo_concepto <> 'Excedentes')
          )
        GROUP BY cl.linea_id, l.cobranza_id, l.condicion
    ),
    cuo AS (
        SELECT eq.linea_id,
               cq.cobranza_id,
               cq.condicion,
               COUNT(DISTINCT eq.id)         AS equipos,
               SUM(cq.monto_cuota_neto)      AS cuota_neto,
               SUM(cq.monto_cuota_impuestos) AS cuota_imp,
               SUM(cq.monto_cuota_bruto)     AS cuota_bruto
        FROM cuota_equipo cq
        JOIN equipo eq ON eq.id = cq.equipo_id
        JOIN linea l   ON l.id = eq.linea_id
        WHERE cq.ciclo_id = :ciclo_id
          AND l.condicion = 'SM'
        GROUP BY eq.linea_id, cq.cobranza_id, cq.condicion
    ),
    filas AS (
        SELECT linea_id, cobranza_id, condicion FROM con
        UNION
        SELECT linea_id, cobranza_id, condicion FROM cuo
    )
    SELECT
        l.nro_linea                           AS "Nro Linea",
        c.cod_cobranza                        AS "Cod Cobranza",
        c.descripcion                         AS "Cobranza",
        COALESCE(con.condicion, cuo.condicion) AS "Condicion",
        l.propietario                         AS "Propietario",
        l.usuario                             AS "Usuario",
        COALESCE(con.neto, 0)                 AS "Monto Neto",
        COALESCE(con.imp, 0)                  AS "Monto Impuestos",
        COALESCE(con.bruto, 0)                AS "Monto Total",
        COALESCE(cuo.equipos, 0)              AS "Equipos",
        COALESCE(cuo.cuota_neto, 0)           AS "Monto Cuota Neto",
        COALESCE(cuo.cuota_imp, 0)            AS "Monto Cuota Impuestos",
        COALESCE(cuo.cuota_bruto, 0)          AS "Monto Cuota Total"
    FROM filas k
    JOIN linea l ON l.id = k.linea_id
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.linea_id    = k.linea_id
                 AND con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.linea_id    = k.linea_id
                  AND cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                  AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    WHERE l.active
    ORDER BY l.nro_linea, c.cod_cobranza;
    """
)


DATASET_CONCEJO_QUERY = text(
    """
    WITH con AS (
        SELECT l.cobranza_id,
               l.condicion,
               COUNT(DISTINCT cl.linea_id) AS lineas,
               SUM(cl.monto_neto)          AS neto,
               SUM(cl.monto_impuestos)     AS imp,
               SUM(cl.monto_bruto)         AS bruto
        FROM consumo_linea cl
        JOIN factura f ON f.id = cl.factura_id
        JOIN linea l   ON l.id = cl.linea_id
        WHERE f.ciclo_id = :ciclo_id
          AND cl.equipo_id IS NULL          -- consumos de equipo NO van al cobrador
          AND l.condicion = 'Concejo'
        GROUP BY l.cobranza_id, l.condicion
    ),
    cuo AS (
        SELECT cq.cobranza_id,
               cq.condicion,
               COUNT(DISTINCT cq.equipo_id) AS equipos,
               SUM(cq.monto_cuota_neto)      AS cuota_neto,
               SUM(cq.monto_cuota_impuestos) AS cuota_imp,
               SUM(cq.monto_cuota_bruto)     AS cuota_bruto
        FROM cuota_equipo cq
        JOIN equipo eq ON eq.id = cq.equipo_id
        WHERE cq.ciclo_id = :ciclo_id
          AND cq.condicion = 'Concejo'
        GROUP BY cq.cobranza_id, cq.condicion
    ),
    lineas AS (
        SELECT lineas_cte.cobranza_id,
               lineas_cte.condicion,
               COUNT(*)                 AS total
        FROM (
            SELECT l.cobranza_id, l.condicion, cl.linea_id
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = :ciclo_id
              AND cl.equipo_id IS NULL
              AND l.condicion = 'Concejo'
            UNION
            SELECT cq.cobranza_id, cq.condicion, eq.linea_id
            FROM cuota_equipo cq
            JOIN equipo eq ON eq.id = cq.equipo_id
            WHERE cq.ciclo_id = :ciclo_id
              AND cq.condicion = 'Concejo'
        ) lineas_cte
        GROUP BY lineas_cte.cobranza_id, lineas_cte.condicion
    ),
    filas AS (
        SELECT cobranza_id, condicion FROM con
        UNION
        SELECT cobranza_id, condicion FROM cuo
    )
    SELECT
        c.cod_cobranza                        AS "C\u00f3d. Cobranza",
        c.descripcion                         AS "Cobranza",
        COALESCE(con.condicion, cuo.condicion) AS "Condici\u00f3n",
        COALESCE(lineas.total, 0)             AS "Lineas",
        COALESCE(con.neto, 0)                 AS "Consumos Neto",
        COALESCE(con.imp, 0)                  AS "Consumos Imp",
        COALESCE(con.bruto, 0)                AS "Consumos Total",
        COALESCE(cuo.equipos, 0)              AS "Equipos",
        COALESCE(cuo.cuota_neto, 0)           AS "Cuota Neto",
        COALESCE(cuo.cuota_imp, 0)            AS "Cuota Imp.",
        COALESCE(cuo.cuota_bruto, 0)          AS "Cuota Total"
    FROM filas k
    LEFT JOIN cobranza c ON c.id = k.cobranza_id
    LEFT JOIN con ON con.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                 AND con.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN cuo ON cuo.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                  AND cuo.condicion   IS NOT DISTINCT FROM k.condicion
    LEFT JOIN lineas ON lineas.cobranza_id IS NOT DISTINCT FROM k.cobranza_id
                     AND lineas.condicion   IS NOT DISTINCT FROM k.condicion
    ORDER BY c.cod_cobranza, k.condicion;
    """
)


ASIENTO_VALORES_QUERY = text(
    """
    SELECT
        COALESCE((
            SELECT SUM(cl.monto_neto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN plan p ON p.id = cl.plan_id
            WHERE f.ciclo_id = :ciclo_id
              AND cl.equipo_id IS NULL
              AND f.tipo_factura = 'Factura'
              AND con.extra_factura IS NULL
        ), 0) AS neto_consumos,
        COALESCE((
            SELECT SUM(cc.monto_bruto)
            FROM cargo_ciclo cc
            JOIN concepto con ON con.id = cc.concepto_id
            JOIN factura f ON f.id = cc.factura_id
            WHERE f.ciclo_id = :ciclo_id
              AND con.id_concepto = 'IMINT'
        ), 0) AS imint,
        COALESCE((
            SELECT SUM(neto)
            FROM (
                SELECT SUM(cc.monto_neto) AS neto
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = :ciclo_id
                  AND cc.monto_neto <> 0
                  AND round((cc.monto_impuestos / cc.monto_neto) * 100, 0) = 21
                UNION ALL
                SELECT SUM(cl.monto_neto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = :ciclo_id
                  AND cl.monto_neto <> 0
                  AND round((cl.monto_impuestos / cl.monto_neto) * 100, 0) = 21
                  AND cl.equipo_id IS NULL
                  AND f.tipo_factura = 'Factura'
            ) iva21
        ), 0) AS iva21_neto,
        COALESCE((
            SELECT SUM(neto)
            FROM (
                SELECT SUM(cc.monto_neto) AS neto
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = :ciclo_id
                  AND cc.monto_neto <> 0
                  AND round((cc.monto_impuestos / cc.monto_neto) * 100, 0) = 27
                UNION ALL
                SELECT SUM(cl.monto_neto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = :ciclo_id
                  AND cl.monto_neto <> 0
                  AND round((cl.monto_impuestos / cl.monto_neto) * 100, 0) = 27
                  AND cl.equipo_id IS NULL
                  AND f.tipo_factura = 'Factura'
            ) iva27
        ), 0) AS iva27_neto,
        COALESCE((
            SELECT SUM(neto)
            FROM (
                SELECT SUM(cc.monto_neto) AS neto
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = :ciclo_id
                  AND cc.monto_neto <> 0
                  AND round((cc.monto_impuestos / cc.monto_neto) * 1000, 0) / 10 = 10.5
                UNION ALL
                SELECT SUM(cl.monto_neto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = :ciclo_id
                  AND cl.monto_neto <> 0
                  AND round((cl.monto_impuestos / cl.monto_neto) * 1000, 0) / 10 = 10.5
                  AND cl.equipo_id IS NULL
                  AND f.tipo_factura = 'Factura'
            ) iva10_5
        ), 0) AS iva10_5_neto,
        COALESCE((
            SELECT SUM(cc.monto_bruto)
            FROM cargo_ciclo cc
            JOIN concepto con ON con.id = cc.concepto_id
            JOIN factura f ON f.id = cc.factura_id
            WHERE f.ciclo_id = :ciclo_id
              AND con.id_concepto = '00883'
        ), 0) AS iibb,
        COALESCE((
            SELECT SUM(ce.monto_cuota_impuestos)
            FROM cuota_equipo ce
            WHERE ce.ciclo_id = :ciclo_id
              AND ce.condicion = 'SM'
        ), 0) AS sm_cuotas_imp,
        COALESCE((
            SELECT SUM(cl.monto_impuestos)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l ON l.id = cl.linea_id
            WHERE f.ciclo_id = :ciclo_id
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS sm_lineas_imp
    """
)


# Columnas de los valores de la factura: una única fuente de verdad para la
# consulta de un ciclo y para la de un lote de ciclos. `{ciclo_ref}` es la
# referencia al ciclo contra la que se correlacionan todas las subconsultas
# (`:ciclo_id` en el caso de un ciclo, `ids.ciclo_id` en el del lote).
_FACTURA_VALORES_COLUMNAS = """
        COALESCE((
            SELECT f.nro_factura
            FROM factura f
            WHERE f.ciclo_id = {ciclo_ref}
              AND f.tipo_factura = 'Factura'
            ORDER BY f.id
            LIMIT 1
        ), '') AS nro_factura,
        COALESCE((
            SELECT SUM(cl.monto_neto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN plan p ON p.id = cl.plan_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND f.tipo_factura = 'Factura'
              AND con.extra_factura IS NULL
              AND p.tipo_plan = 'Servicios Móviles'
        ), 0) AS consumo_movil,
        COALESCE((
            SELECT SUM(cl.monto_neto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN plan p ON p.id = cl.plan_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND f.tipo_factura = 'Factura'
              AND con.extra_factura IS NULL
              AND p.tipo_plan = 'Servicios Fijos'
        ), 0) AS consumo_fijo,
        COALESCE((
            SELECT SUM(cc.monto_neto)
            FROM cargo_ciclo cc
            JOIN concepto con ON con.id = cc.concepto_id
            JOIN factura f ON f.id = cc.factura_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND con.id_concepto <> 'IMINT'
        ), 0) AS cargo_neto,
        COALESCE((
            SELECT SUM(cc.monto_impuestos)
            FROM cargo_ciclo cc
            JOIN concepto con ON con.id = cc.concepto_id
            JOIN factura f ON f.id = cc.factura_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND con.id_concepto <> 'IMINT'
        ), 0) AS cargo_imp,
        COALESCE((
            SELECT SUM(cc.monto_bruto)
            FROM cargo_ciclo cc
            JOIN concepto con ON con.id = cc.concepto_id
            JOIN factura f ON f.id = cc.factura_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND con.id_concepto <> 'IMINT'
        ), 0) AS cargo_bruto,
        COALESCE((
            SELECT SUM(neto)
            FROM (
                SELECT SUM(cc.monto_neto) AS neto
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cc.monto_neto <> 0
                  AND round((cc.monto_impuestos / cc.monto_neto) * 100, 0) = 21
                UNION ALL
                SELECT SUM(cl.monto_neto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cl.monto_neto <> 0
                  AND round((cl.monto_impuestos / cl.monto_neto) * 100, 0) = 21
                  AND cl.equipo_id IS NULL
                  AND f.tipo_factura = 'Factura'
            ) iva21
        ), 0) AS iva21_neto,
        COALESCE((
            SELECT SUM(neto)
            FROM (
                SELECT SUM(cc.monto_neto) AS neto
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cc.monto_neto <> 0
                  AND round((cc.monto_impuestos / cc.monto_neto) * 100, 0) = 27
                UNION ALL
                SELECT SUM(cl.monto_neto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cl.monto_neto <> 0
                  AND round((cl.monto_impuestos / cl.monto_neto) * 100, 0) = 27
                  AND cl.equipo_id IS NULL
                  AND f.tipo_factura = 'Factura'
            ) iva27
        ), 0) AS iva27_neto,
        COALESCE((
            SELECT SUM(neto)
            FROM (
                SELECT SUM(cc.monto_neto) AS neto
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cc.monto_neto <> 0
                  AND round((cc.monto_impuestos / cc.monto_neto) * 1000, 0) / 10 = 10.5
                UNION ALL
                SELECT SUM(cl.monto_neto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cl.monto_neto <> 0
                  AND round((cl.monto_impuestos / cl.monto_neto) * 1000, 0) / 10 = 10.5
                  AND cl.equipo_id IS NULL
                  AND f.tipo_factura = 'Factura'
            ) iva10_5
        ), 0) AS iva10_5_neto,
        COALESCE((
            SELECT SUM(cc.monto_bruto)
            FROM cargo_ciclo cc
            JOIN concepto con ON con.id = cc.concepto_id
            JOIN factura f ON f.id = cc.factura_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND con.id_concepto = 'IMINT'
        ), 0) AS imint,
        COALESCE((
            SELECT SUM(ce.monto_cuota_bruto)
            FROM cuota_equipo ce
            WHERE ce.ciclo_id = {ciclo_ref}
        ), 0) AS cuota_equipos_bruto,
        COALESCE((
            SELECT SUM(ce.monto_cuota_neto)
            FROM cuota_equipo ce
            WHERE ce.ciclo_id = {ciclo_ref}
        ), 0) AS cuota_equipos_neto,
        COALESCE((
            SELECT SUM(ce.monto_cuota_impuestos)
            FROM cuota_equipo ce
            WHERE ce.ciclo_id = {ciclo_ref}
        ), 0) AS cuota_equipos_imp,
        COALESCE((
            SELECT SUM(cl.monto_neto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS consumo_sm_neto,
        COALESCE((
            SELECT SUM(cl.monto_impuestos)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS consumo_sm_imp,
        COALESCE((
            SELECT SUM(cl.monto_bruto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS consumo_sm_bruto,
        COALESCE((
            SELECT SUM(cl.monto_neto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND NOT (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS consumo_otro_neto,
        COALESCE((
            SELECT SUM(cl.monto_impuestos)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND NOT (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS consumo_otro_imp,
        COALESCE((
            SELECT SUM(cl.monto_bruto)
            FROM consumo_linea cl
            JOIN factura f ON f.id = cl.factura_id
            JOIN concepto con ON con.id = cl.concepto_id
            JOIN linea l   ON l.id = cl.linea_id
            WHERE f.ciclo_id = {ciclo_ref}
              AND cl.equipo_id IS NULL
              AND con.extra_factura IS NULL
              AND NOT (
                  l.condicion = 'SM'
                  OR (
                      l.condicion = 'Empleados Solo Excedentes'
                      AND con.tipo_concepto <> 'Excedentes'
                  )
              )
        ), 0) AS consumo_otro_bruto,
        COALESCE((
            SELECT SUM(ce.monto_cuota_bruto)
            FROM cuota_equipo ce
            JOIN cobranza cob ON cob.id = ce.cobranza_id
            WHERE ce.ciclo_id = {ciclo_ref}
              AND cob.cod_cobranza = 'SMM'
        ), 0) AS cuota_smm_bruto,
        COALESCE((
            SELECT SUM(ce.monto_cuota_neto)
            FROM cuota_equipo ce
            JOIN cobranza cob ON cob.id = ce.cobranza_id
            WHERE ce.ciclo_id = {ciclo_ref}
              AND cob.cod_cobranza = 'SMM'
        ), 0) AS cuota_smm_neto,
        COALESCE((
            SELECT SUM(ce.monto_cuota_impuestos)
            FROM cuota_equipo ce
            JOIN cobranza cob ON cob.id = ce.cobranza_id
            WHERE ce.ciclo_id = {ciclo_ref}
              AND cob.cod_cobranza = 'SMM'
        ), 0) AS cuota_smm_imp,
        (
            COALESCE((
                SELECT SUM(cl.monto_bruto)
                FROM consumo_linea cl
                JOIN factura f ON f.id = cl.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
                  AND cl.equipo_id IS NULL
            ), 0)
            + COALESCE((
                SELECT SUM(cc.monto_bruto)
                FROM cargo_ciclo cc
                JOIN factura f ON f.id = cc.factura_id
                WHERE f.ciclo_id = {ciclo_ref}
            ), 0)
            + COALESCE((
                SELECT SUM(ce.monto_cuota_bruto)
                FROM cuota_equipo ce
                WHERE ce.ciclo_id = {ciclo_ref}
            ), 0)
        ) AS total_s_factura
"""

# Valores de la factura de un ciclo: una única fila con los alias de
# `_FACTURA_VALORES_COLUMNAS`.
FACTURA_VALORES_QUERY = text(
    "SELECT\n" + _FACTURA_VALORES_COLUMNAS.format(ciclo_ref=":ciclo_id")
)

# Valores de la factura de un lote de ciclos: una fila por ciclo de
# `:ciclo_ids` (array) con los mismos alias, en un solo round-trip. Los
# ciclos sin datos devuelven los importes en 0 y `nro_factura` vacío, igual
# que la consulta de un solo ciclo.
FACTURA_VALORES_BATCH_QUERY = text(
    "SELECT ids.ciclo_id AS ciclo_id,\n"
    + _FACTURA_VALORES_COLUMNAS.format(ciclo_ref="ids.ciclo_id")
    + """
    FROM (SELECT unnest(CAST(:ciclo_ids AS integer[])) AS ciclo_id) ids
    ORDER BY ids.ciclo_id
    """
)


class SqlAlchemyDatasetRepository:
    """Adapter: implementa DatasetRepoPort usando SQLAlchemy ORM."""

    def __init__(self, session: Session):
        self.session = session

    def get_dataset_x_id(
        self, cierre_id: int, planilla_id: int
    ) -> DatasetEntity | None:
        stmt = (
            select(DatasetOrm)
            .options(
                selectinload(DatasetOrm.cierre).selectinload(CierreOrm.ciclo),
                selectinload(DatasetOrm.planilla),
            )
            .where(
                DatasetOrm.cierre_id == cierre_id,
                DatasetOrm.planilla_id == planilla_id,
            )
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        if result is None:
            return None
        return to_dataset_entity(result)

    def get_datasets(
        self,
        anio: int | None = None,
        mes: int | None = None,
        cierre_id: int | None = None,
        planilla_id: int | None = None,
        vigente: bool | None = None,
    ) -> list[DatasetEntity]:
        stmt = select(DatasetOrm).options(
            selectinload(DatasetOrm.cierre).selectinload(CierreOrm.ciclo),
            selectinload(DatasetOrm.planilla),
        )
        if (anio is not None) or (mes is not None) or (vigente is not None):
            stmt = stmt.join(CierreOrm).join(CicloOrm)
            if anio is not None:
                stmt = stmt.where(CicloOrm.anio == anio)
            if mes is not None:
                stmt = stmt.where(CicloOrm.mes == mes)
            if vigente is not None:
                stmt = stmt.where(CierreOrm.vigente == vigente)
        if cierre_id is not None:
            stmt = stmt.where(DatasetOrm.cierre_id == cierre_id)
        if planilla_id is not None:
            stmt = stmt.where(DatasetOrm.planilla_id == planilla_id)

        results = self.session.execute(stmt).scalars().all()
        return [to_dataset_entity(dataset) for dataset in results]

    def get_dataset_general(self, ciclo_id: int) -> list[dict]:
        """Ejecuta la query del dataset general y devuelve las filas como
        dict con las claves de los alias de la query ("Nro Linea", ...)."""
        result = self.session.execute(DATASET_GENERAL_QUERY, {"ciclo_id": ciclo_id})
        return [dict(row._mapping) for row in result]

    def get_dataset_cobranza(self, ciclo_id: int) -> list[dict]:
        """Ejecuta la query del dataset por cobranza y devuelve las filas
        como dict con las claves de los alias ("Cód. Cobranza", ...)."""
        result = self.session.execute(DATASET_COBRANZA_QUERY, {"ciclo_id": ciclo_id})
        return [dict(row._mapping) for row in result]

    def get_dataset_productores_otros(self, ciclo_id: int) -> list[dict]:
        """Ejecuta la query del dataset productores y otros y devuelve las
        filas como dict con las claves de los alias ("Cód. Cobranza", ...)."""
        result = self.session.execute(
            DATASET_PRODUCTORES_OTROS_QUERY, {"ciclo_id": ciclo_id}
        )
        return [dict(row._mapping) for row in result]

    def get_dataset_concejo(self, ciclo_id: int) -> list[dict]:
        """Ejecuta la query del dataset por concejo y devuelve las filas
        como dict con las claves de los alias ("Cód. Cobranza", ...)."""
        result = self.session.execute(DATASET_CONCEJO_QUERY, {"ciclo_id": ciclo_id})
        return [dict(row._mapping) for row in result]

    def get_dataset_empleados(self, ciclo_id: int) -> list[dict]:
        """Ejecuta la query del dataset por empleados y devuelve las filas
        como dict con las claves de los alias ("Cód. Cobranza", ...)."""
        result = self.session.execute(DATASET_EMPLEADOS_QUERY, {"ciclo_id": ciclo_id})
        return [dict(row._mapping) for row in result]

    def get_dataset_segurometal(self, ciclo_id: int) -> list[dict]:
        """Ejecuta la query del dataset segurometal y devuelve las filas
        como dict con las claves de los alias ("Nro Linea", ...)."""
        result = self.session.execute(DATASET_SEGUROMETAL_QUERY, {"ciclo_id": ciclo_id})
        return [dict(row._mapping) for row in result]

    def get_asiento_valores(self, ciclo_id: int) -> dict:
        """Devuelve la única fila de ASIENTO_VALORES_QUERY como dict con los
        alias (neto_consumos, imint, iva21_neto, ..., sm_lineas_imp)."""
        result = self.session.execute(ASIENTO_VALORES_QUERY, {"ciclo_id": ciclo_id})
        fila = result.one()
        return dict(fila._mapping)

    def get_factura_valores(self, ciclo_id: int) -> dict:
        """Devuelve la única fila de FACTURA_VALORES_QUERY como dict con los
        alias (consumo_movil, cargo_neto, iva27_neto, ..., cuota_sm_imp)."""
        result = self.session.execute(FACTURA_VALORES_QUERY, {"ciclo_id": ciclo_id})
        fila = result.one()
        return dict(fila._mapping)

    def get_factura_valores_batch(self, ciclo_ids: list[int]) -> dict[int, dict]:
        """Devuelve los valores de la factura de cada ciclo en una sola query.

        Una fila por ciclo de `ciclo_ids` con los alias del singular (más
        `ciclo_id` como clave). Los ciclos sin datos traen los importes en 0
        y `nro_factura` vacío, igual que `get_factura_valores`.
        """
        if not ciclo_ids:
            return {}
        result = self.session.execute(
            FACTURA_VALORES_BATCH_QUERY, {"ciclo_ids": sorted(set(ciclo_ids))}
        )
        return {fila._mapping["ciclo_id"]: dict(fila._mapping) for fila in result}

    def contar_datasets_por_cierre(self, cierre_ids: list[int]) -> dict[int, int]:
        """Cantidad de planillas (snapshots) por cierre, en una sola query.

        Los cierres sin datasets se omiten (el use case los cuenta como 0).
        """
        if not cierre_ids:
            return {}
        stmt = (
            select(DatasetOrm.cierre_id, func.count())
            .where(DatasetOrm.cierre_id.in_(sorted(set(cierre_ids))))
            .group_by(DatasetOrm.cierre_id)
        )
        return {cierre_id: int(n) for cierre_id, n in self.session.execute(stmt).all()}

    # setters
    def delete_dataset(self, cierre_id: int, planilla_id: int) -> None:
        stmt = delete(DatasetOrm).where(
            DatasetOrm.cierre_id == cierre_id,
            DatasetOrm.planilla_id == planilla_id,
        )
        self.session.execute(stmt)
        self.session.flush()

    def add(self, model: DatasetCreate) -> DatasetEntity:
        dataset = DatasetOrm(
            cierre_id=model.cierre_id,
            planilla_id=model.planilla_id,
            datos=model.datos,
        )
        self.session.add(dataset)
        self.session.flush()
        self.session.refresh(dataset)
        return to_dataset_entity(dataset)

    def update(self, model: DatasetEdit) -> DatasetEntity | None:
        stmt = (
            select(DatasetOrm)
            .options(
                selectinload(DatasetOrm.cierre).selectinload(CierreOrm.ciclo),
                selectinload(DatasetOrm.planilla),
            )
            .where(
                DatasetOrm.cierre_id == model.cierre_id,
                DatasetOrm.planilla_id == model.planilla_id,
            )
        )
        dataset = self.session.execute(stmt).scalar_one_or_none()
        if dataset is None:
            return None

        for campo in model.model_fields_set:
            if campo in ("cierre_id", "planilla_id"):
                continue
            setattr(dataset, campo, getattr(model, campo))

        self.session.add(dataset)
        self.session.flush()
        self.session.refresh(dataset)
        return to_dataset_entity(dataset)
