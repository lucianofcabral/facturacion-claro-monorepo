# Cuotas uniformes en el alta de Equipo

Formulario de Equipo: "Primera cuota" como combo de ciclos, auto-sugerencia de
montos (bruto = neto × 1.375) y generación de cuotas uniformes en el alta.

## Specs

- **S1** — El campo "Primera cuota (AAAAMM)" debe ser el combo de ciclos (alta
  y edición), reemplazando el input de texto libre actual.
- **S2** — Montos de edición libre + "Impuestos %" editable (default 37.5%) y
  botón "Calcular". Al tipear neto/impuestos/bruto NO se recalculan los otros;
  "Calcular" deriva los otros dos desde el ancla (neto → bruto → impuestos)
  usando el % (impuestos = neto × pct/100, bruto = neto + impuestos).
- **S7** — "al seleccionar la linea que se carguen condicion (la de la linea) y
  cobranza (la de la linea) y que permanezcan editables": en el alta, al elegir
  la línea se autocompletan condición y cobranza desde la línea, ambas editables.
- **S8** — "para edición, debemos poder recalcular las cuotas, pero sólo
  aquellas que no están pagadas": ver arriba (definición completa en la lista).
- **S9** — "si yo le doy cancelar al formulario, por qué se guardan los cambios
  de las cuotas?" → las cuotas se stagean: agregar/editar/eliminar/recalcular
  solo modifican una copia local; "Guardar" persiste equipo + cuotas juntas
  (nuevo `PUT /equipos/{id}/cuotas` que reemplaza las no-pagadas atómicamente,
  pagadas intactas); "Cancelar" descarta todo.
- **S3** — "Se necesita crear las cuotas uniformes, para los siguientes periodos
  con sus importes, y se deben poder editar in situ". Alta: campo nuevo
  "Cantidad de cuotas"; al guardar se crean N cuotas de monto igual para los
  periodos consecutivos desde la primera cuota.
- **S4** — "deja guardar igual": se borra la regla de "no se deja guardar".
  Si el total no divide exacto, "el resto se ajuste a la primera cuota": la
  cuota 1 absorbe la diferencia (la suma cuadra exacto con el total) y la
  advertencia muestra esa diferencia (el ajuste de la cuota 1), sin bloquear.
- **S6** — "no veo que se puedan editar las cuotas": las cuotas de la
  previsualización del alta se pueden editar in situ (montos de cada cuota)
  antes de guardar, y esos montos editados se envían al backend.
- **S5** — Generación de cuotas "por ahora alta" (solo en el alta; "para la
  edición tengo otras reglas" = pendiente). La edición sí recibe combo de
  ciclos + auto-sugerencia, pero NO genera/regenera cuotas.

## Tareas

- **T1** (backend) — `cant_cuotas` en el alta + generación de cuotas uniformes
  + validación de división exacta. Route: backend. Commit `c00cb08`.
- **T2** (frontend) — combo de ciclos para "Primera cuota" en alta y edición.
  Route: frontend. Commit `0c55849`.
- **T3** (frontend) — auto-sugerencia de montos con factor 1.375 en alta y
  edición. Route: frontend. Commit `0c55849`.
- **T4** (frontend) — campo "Cantidad de cuotas" en el alta + payload + manejo
  del error de división. Route: frontend. Commit `0c55849`.
- **T5** — Verificación integral (pytest + ruff + reflex export + smoke CDP).
  Route: verificación.
- **T6** (frontend) — autocompletar condición+cobranza desde la línea (S7) y
  campo "Impuestos %" editable (S2). Route: frontend. Commits `2d5f614`,
  `be549fc`, `c1fcfc2`.
- **T7** (backend+frontend) — recalcular cuotas no pagadas en edición (S8).
  Route: backend + frontend. Commits `8f096bb` (api), `550df63` (frontend).
- **T8** (backend+frontend) — stagear cuotas: Guardar/Cancelar consistentes
  (S9). Route: backend + frontend. Commits `d456a22` (api), `d501bfb`
  (frontend).

## Contrato entre backend y frontend

`POST /equipos` agrega un campo opcional `cant_cuotas: int | null` (`>= 1`
cuando viene). Comportamiento:

- `cant_cuotas` ausente/null → igual que hoy (no se generan cuotas).
- `cant_cuotas = N >= 1` → N cuotas uniformes; si el total no divide exacto,
  la cuota 1 absorbe la diferencia (`cuota_1 = total - (N-1)*base`, el resto
  `base = round(total/N, 2)`) para que la suma cuadre exacto.
- `cuotas` (nuevo, opcional) = lista de `{neto, impuestos, bruto}` por cuota
  (en orden nro 1..N): si viene, se usan ESOS montos exactos y N = len(cuotas).
- Sin validación de división exacta (S4 eliminada): siempre guarda.

Factor de auto-sugerencia (frontend, constante `FACTOR_BRUTO_NETO = 1.375`),
siempre derivando los otros dos para que `neto + impuestos == bruto` en
centavos:

- Desde neto `n`: `bruto = round(n * 1.375, 2)`; `impuestos = round(bruto - n, 2)`.
- Desde bruto `b`: `neto = round(b / 1.375, 2)`; `impuestos = round(b - neto, 2)`.
- Desde impuestos `i`: `neto = round(i / 0.375, 2)`; `bruto = round(neto + i, 2)`.

## Log

- **L1** — "Equipo
    - El campo "Primera cuota (AAAAMM)" debe ser el combo de ciclos
    - Cuando se ingresa un valor en "Valor bruto" o en "Valor bruto" se debe sugerir "Impuestos" y el otro (considerando qu bruto = neto * 1.375). En este momento están mal estos valores.
    - Se necesita crear las cuotas uniformes, para los siguientes periodos con sus importes, y se deben poder editar in situ"
- **L2** — Respuestas a las 4 preguntas de alcance:
  1. Cantidad de cuotas: "Campo nuevo en el formulario".
  2. Cuándo se generan: "Por ahora alta, para al edición tengo otras reglas".
  3. Impuestos: "Editable, con recálculo".
  4. Redondeo: "No se deja guardar y se da advertencia".
- **L3** — Verificación: pytest 443 passed (434 + 9 nuevos), ruff check 37
  RUF012 preexistentes (frontend), reflex export EXIT 0. Commits: `c00cb08`
  (backend), `0c55849` (frontend).
- **L4** — "Ok tenés razón, que el resto se ajuste a la primera cuota. Pero no veo que se puedan editar las cuotas, en la advertencia debe figurar la diferencia, además deja guardar igual, que se borre esa regla"
- **L5** — "al seleccionar la linea que se carguen condicion (la de la linea) y cobranza (la de la linea) y que permanezcan editables. Y no te olvides de que al cambiar un valor (buto, neto o impuestros) del equipo de alguna forma se debe poder editar el valor de los otros, por lo que tal vez el mecanismo deba ser otro. por ejenplo, aplicar porcentaje de impuestos y que esté el campo del porcentaje editable con 37.5% por defecto. Qué piensas?"
- **L6** — "Ok pro no tengo la opcion de ca,biar estos valores sin que cambien los otros, y ensancha un poco el formulario"
- **L7** — "Ahora para edición, debemos poder recalcular las cuotas, pero sólo aquellas que no están pagadas. Planea"
- **L8** — "dale" (confirma D1–D4 del plan).
- **L9** — "Hay una cosa, si yo le doy cancelar añ formuñarpo, por qué se guardan los cambios de las cuotas?" → decisión: "Guardar/Cancelar consistentes" (stage).
- **L10** — Verificación integral del ciclo S7→S9: pytest 472 passed (1
  skipped), ruff backend (`src` + `tests`) All checks passed, ruff frontend 37
  RUF012 preexistentes, reflex export EXIT 0. Commits: T6 `2d5f614` `be549fc`
  `c1fcfc2`, T7 `8f096bb` `550df63`, T8 `d456a22` `d501bfb`.
