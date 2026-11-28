# Refactor deuda técnica (dedupe / código muerto / optimizable)

Refactor read-only → plan aprobado por el usuario. Constraint duro: "sin romper nada", test de regresión antes de cada cambio, commit local (nunca pushear).

## Specs

- **S1** — «quiero que me digas si hay código reutilizable o, muerto u optimizable, sin romper nada. Pero sólo dime.»
- **S2** — «sin romper nada» (constraint duro)
- **S3** — «Planeá, porque voy a empezar» (plan 4 fases)
- **S4** — «Dale» → F1 + F2(4/6/7); «dale cpn la fase 2» → F2 resto; «Levantá todo primero»; «dale nomas» → F3; «dale» → F4
- **S5** — «nunca pushear» (solo commit local)

## Tasks

- **T1** `exportar_excel.py` dedupe. `c4224b2` ✅
- **T2** `frontend/api.py` `_request()`. `3e19195` ✅
- **T3** `helpers.py` kwarg `ciclo=` muerto. `e7e6ec6` ✅
- **T4** `sql_documento_repo` `defer(contenido)`. `27f8d15` ✅
- **T5** consumos GROUP BY SQL. `d634602` ✅
- **T6** equipos N+1 batch. `7308093` ✅
- **T7** F2.1 `selectinload(equipo)`. `3b5c952` ✅
- **T8+T9** F2.2/F2.3 ciclos+cierres batch. `dbd3bf8` ✅
- **T10** F2.5 cobranzas 2N→2. `4fa0246` ✅
- **F3.1** backend código muerto. `39240cd` ✅
- **F3.2** frontend código muerto (state.py −54). `ba7d68c` ✅
- **F4.1** `pdf_comun.py` (helpers PDF). `4c713d6` ✅
- **F4.2** frontend mixins + factory catálogos. `cdb918e` ✅

## Log

- **L1** — 2026-11-26: «Ahora, quiero que me digas si hay cófigo reutilizable o, muerto u optimizable, sin romper nada. Pero sólo dime.»
- **L2** — 2026-11-26: «Planeá, porque voy a empezar» → plan 4 fases.
- **L3** — 2026-11-27: «Dale» → F1 + F2(4/6/7).
- **L4** — T3: kwarg `ciclo=` ignorado por Pydantic (no crashea).
- **L5–L10** — F1 + F2(4/6/7) hechos; suite 553 passed.
- **L11–L16** — F2 resto; suite 566 passed.
- **L17** — «Levantá todo primero» → stack arriba.
- **L18–L20** — F3; suite 563 passed (566 − 3 tests de APIs muertas).
- **L21** — F4: F4.1 PDF (`pdf_comun.py`, huellas sha256, byte-idéntico); el CTE SQL del dataset repo se DESCARTÓ (los 6 `WITH con AS` no son idénticos: columnas/JOINs/filtros distintos). F4.2 frontend (mixins `PaginableState`+`BuscadorCobranzaState`, factory `pagina_catalogo`), render diff idéntico + `reflex export` EXIT=0.
- **L22** — Cierre: 14 tareas, 13 commits en `refactor-deuda-tecnica` (~6000 líneas). Suite completo: **574 passed, 1 skipped** (1 warning preexistente de starlette). Stack arriba y sano. Pendiente de push/merge (S5).

## Follow-ups (fuera de alcance de este refactor)

- Ruta de resumen "viva sin render" en `cerrar_ciclo` (frontend) + `api.get_resumen`/`list_resumen_cobranzas` huérfanos.
- `get_plantilla_x_id` conservado en el fake (`FakeDatasetRepo.add` lo usa).
- `CobranzaDetalleUseCase.lineas` y `por_cobranza` siguen agregando en Python.
- `pages/equipos.py` con bloques repetidos (patrón ya en `catalogos.py`).
- Prólogo SQL de 4 líneas común a los 6 DATASET_*_QUERY (valor marginal, requiere aprobación).
