# Asociar consumos a equipos — página de relación manual

Nueva página para relacionar consumos específicos con equipos de forma manual
(port de la feature que existía en la app anterior). Dos tablas: consumos
candidatos y equipos; asociar = setear `consumo_linea.equipo_id`; desasociar =
ponerlo en `NULL`. El grueso del backend ya existe (use cases + DTOs + repos +
tests), falta cablearlo a endpoints y construir la pantalla.

## Specs
- S1: **Página** — una "page" donde se relacionan consumos específicos con
  equipos manualmente, con dos tablas.
- S2: **Tabla de consumos** — campos: nro de línea, id_concepto, descripción e
  importe (monto bruto).
- S3: **Tabla de equipos** — se ve el número (nro de línea), el ciclo de la
  primera cuota y los valores (valor bruto + valor de la cuota del primer
  ciclo).
- S4: **Asociar** — darle `equipo_id` al consumo. Validar que el equipo sea de
  la misma línea que el consumo (regla ya implementada).
- S5: **Desasociar** — quitar la relación (`equipo_id = NULL`), incluido.
- S6: **Performance** — no debe tardar como en la app anterior: paginación
  server-side en consumos y listado de equipos sin N+1.
- S7: **Cross-filter** — filtro de ciclo en consumos y de primera cuota en
  equipos (ambos combos de ciclos); tocar un consumo traslada nro de línea +
  ciclo a los filtros de equipos; tocar un equipo traslada nro de línea +
  primera cuota a los filtros de consumos (y pasa a "Sin equipo").

## Tasks
- T1: DTO/entidad — `ConsumoCandidato` (+`id_concepto`, +`equipo_descripcion`);
  `ConsumoLineaEntity.equipo_descripcion`; mapper. (S2, S5)
- T2: Repo filtro `solo_equipo` (port + SQL + fake) + `_a_candidato` +
  `ListarConsumosParaAsociar` con `solo_equipo`. (S2, S5)
- T3: Use cases `DesasociarConsumos` y `ListarEquiposResumenUseCase`. (S3, S5)
- T4: Router `asociacion` + schemas + registro en main. (S1, S4, S5)
- T5: Tests backend (application + presentation). (S1-S5)
- T6: Frontend `api.py` (4 métodos). (S1)
- T7: Frontend `AsociarState`. (S1, S2, S3)
- T8: Frontend página `/asociar` + ruta + nav. (S1, S6)
- T9: Verificación (pytest, ruff, reflex export, smoke real). (S6)

## Log
- L1: «Quiero una "page" donde se pueden relacionar consumos específicos con
  equipos manualmente. Anteriormente la tenía, debería tener dos tablas  una
  de los consumos con los campos de nro de linea, id_concepto, descripción e
  importe, y una tabla de equipos donde se vea el número el ciclo de la primera
  cuota y los valores. Cómo se puede hacer? Planea»
- L2: Aclaraciones del usuario: 1) "el número" = nro de línea; 2) "importe" =
  monto bruto; 3) incluye desasociar. Y confirmó el mecanismo: «La forma de
  asociar es darle equipo_id a consumo».
- L3: «Me gustaría que haya filtro de ciclo para consumos y primera cuota para
  equipos (ambos combos de ciclos). Si toco un consumo, que se trasladen los
  valores de numero de linea y ciclo a la otra tabla y se filtre»
- L4: Bug reportado: «los filtros de ciclo de las dos tablas me muestran sólo
  "Todos". Al seleccionar un equipo no me pasan los valores a los filtros de la
  otra tabla.» Causas: (1) por_pagina=200 superaba el límite 100 de GET /ciclos
  → combos vacíos; (2) faltaba el cross-filter equipo→consumo.
- Commits: bfd0f4e (form→form cuota→equipo), 93d19ad (backend asociación),
  y el commit de frontend (página /asociar + S7 cross-filter + fix de L4).
