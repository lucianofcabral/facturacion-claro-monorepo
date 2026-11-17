# Pantalla de Equipos + componentes reutilizables (backend + frontend)

Exponer por HTTP los use cases de equipos (ya existían en
`application/use_cases/equipos.py` pero no estaban cableados) y construir la
pantalla de Equipos en el frontend Reflex, extrayendo componentes reutilizables
de filtro (combo de cobranza/condición) que se repiten con la pantalla de
Líneas.

## Specs

- **S1** — Usuario: "Vamos por Equipo, una sugerencia, usemos componentes
  reutilizables, por ejemplo el combo de cobranza que usamos en línea se debe
  repetir para equipos".
- **S2** — Backend: router `/equipos` con GET (listar), POST (alta) y PUT
  (edición). POST recibe `EquipoCreate`; PUT recibe `EquipoUpdateRequest` (sin
  `id`, la ruta lo toma del path). La condición prohibida
  `Empleados Solo Excedentes` se rechaza con 422.
- **S3** — Frontend: pantalla `/equipos` con listado (búsqueda por texto,
  combo de condición, multi-selección de cobranza) + paginación, y alta/edición
  de los campos base del equipo (las cuotas se gestionan aparte).
- **S4** — Componentes reutilizables: extraer el combo de cobranza usado en
  Líneas a `components/filtros.py` (select de enum, select de opciones y
  multi-select con buscador) para reusar en Equipos.

## Tasks

- **T1** — Backend: router + schema + tests de equipos (S2) — 4eq-1 ✅ `58a0872`
- **T2** — Frontend: componentes reutilizables `filtros.py` + refactor de
  catálogos para usarlos (S4) — 4eq-2 ✅ `71ee6c3`
- **T3** — Frontend: pantalla `/equipos` + cableado (api, nav, ruta, state) (S1, S3) — 4eq-3 ✅ `8b65a14`
- **T4** — Cierre: verificación integral + commits (S1–S4)

## Log

- **L1** — Usuario: "Vamos por Equipo, una sugerencia, usemos componentes
  reutilizables, por ejemplo el combo de cobranza que usamos en línea se debe
  repetir para equipos"
- **L2** — Cierre: `pytest tests/presentation/test_equipos.py` → 4 passed.
  Suite completa → 340 passed, 4 failed preexistentes
  (`tests/infrastructure/test_import_ciclo.py` E2E que necesitan
  `data/files/2024 01/376246_det_fact.gz`, ausente del repo; no relacionados
  con equipos). `reflex export` compila limpio (37/36 páginas). Commits en 3
  slices: `58a0872` (backend), `71ee6c3` (componentes), `8b65a14` (pantalla).
