# Cuotas uniformes en el alta de Equipo

Formulario de Equipo: "Primera cuota" como combo de ciclos, auto-sugerencia de
montos (bruto = neto × 1.375) y generación de cuotas uniformes en el alta.

## Specs

- **S1** — El campo "Primera cuota (AAAAMM)" debe ser el combo de ciclos (alta
  y edición), reemplazando el input de texto libre actual.
- **S2** — "Cuando se ingresa un valor en 'Valor bruto' o en 'Valor neto' se
  debe sugerir 'Impuestos' y el otro (considerando que bruto = neto * 1.375)".
  Los tres campos quedan editables; al tipear cualquiera se recalculan los
  otros dos.
- **S3** — "Se necesita crear las cuotas uniformes, para los siguientes periodos
  con sus importes, y se deben poder editar in situ". Alta: campo nuevo
  "Cantidad de cuotas"; al guardar se crean N cuotas de monto igual para los
  periodos consecutivos desde la primera cuota.
- **S4** — Si el total no divide exacto entre la cantidad de cuotas, "No se
  deja guardar y se da advertencia".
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

## Contrato entre backend y frontend

`POST /equipos` agrega un campo opcional `cant_cuotas: int | null` (`>= 1`
cuando viene). Comportamiento:

- `cant_cuotas` ausente/null → igual que hoy (no se generan cuotas).
- `cant_cuotas = N >= 1` → se crean N cuotas uniformes, cada una con
  `monto_cuota_neto = valor_equipo_neto / N`, `monto_cuota_impuestos =
  valor_equipo_impuestos / N`, `monto_cuota_bruto = valor_equipo_bruto / N`
  (Decimal, 2 decimales), en ciclos consecutivos desde `aniomes_primera_cuota`.
  Se setean `cant_cuotas` y `aniomes_ultima_cuota` del equipo.
- Validación S4: si alguno de `valor_equipo_neto/impuestos/bruto` (en centavos)
  no divide exacto por N → 422 con mensaje claro ("no se deja guardar").
- Si falta un ciclo para algún periodo consecutivo → error claro (no 500).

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
