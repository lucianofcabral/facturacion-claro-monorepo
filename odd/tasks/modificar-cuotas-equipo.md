# Modificar cuotas desde el formulario de equipo (backend + frontend)

Permitir editar, agregar y eliminar cuotas de un equipo desde el formulario de
edición, con la regla de negocio: solo se tocan cuotas sin cierre oficial; para
corregir una cuota ya pagada hay que reabrir el ciclo al que pertenece.

## Specs

- **S1** — Usuario: "Poder modificar cuotas y hacerlo desde este formulario"
  (el formulario de edición de equipo). Incluye editar montos, agregar y
  eliminar cuotas.
- **S2** — Usuario: "sólo se puede modificar cuotas que no se han pagado, es
  decir que no tienen cierre oficial". Cuota pagada = su ciclo tiene un
  cierre vigente. Editar/agregar/eliminar se rechaza si el ciclo de la cuota
  tiene cierre vigente.
- **S3** — Usuario: "En caso de tener que corregir cuotas ya pagadas, se
  deberá reabrir el ciclo adonde pertenece". Reabrir = marcar el cierre
  vigente del ciclo con `vigente=false`; tras corregir, se vuelve a cerrar
  (POST /cierre ya existente).

## Tasks

- **T1** — Backend: guarda "sin cierre vigente" en Editar/Agregar/Eliminar
  cuota + tests (S2) — ✅ `bb4d1ec`
- **T2** — Backend: endpoints CRUD de cuotas (PUT/DELETE/POST bajo
  `/equipos/{id}/cuotas`) + schemas + tests (S1) — ✅ `bb4d1ec`
- **T3** — Backend: use case + endpoint "reabrir ciclo" (cierre vigente → false)
  + tests (S3) — ✅ `bb4d1ec`
- **T4** — Frontend: form de equipo — editar/agregar/eliminar cuotas; cuotas
  pagadas en solo-lectura (S1, S2) — ✅ `cf0c049`
- **T5** — Frontend: hub de ciclo — acción "reabrir ciclo" (S3) — ✅ `cf0c049`
- **T6** — Cierre: verificación integral + commits (S1–S3) — ✅ `f181339`/`bb4d1ec`/`cf0c049`

## Log

- **L1** — Usuario: "Poder modificar cuotas y hacerlo desde este formulario. Planeá"
- **L2** — Usuario (condición): "sólo se puede modificar cuotas que no se han
  pagado, es decir que no tienen cierre oficial. En caso de tener que corregir
  cuotas ya pagadas, se deberá reabrir el ciclo adonde pertenece."
- **L3** — Confirmación de viabilidad: el modelo ya lo soporta. `cierre.vigente`
  con índice único parcial `UNIQUE(ciclo_id) WHERE vigente=true`; `CerrarCicloUseCase`
  ya desmarca el previo y crea uno nuevo. Falta la guarda de cuota, el endpoint
  "reabrir" y el cableado HTTP de los use cases CE-1/2/3 (ya testeados).
- **L4** — Cierre: `pytest tests/` → 432 passed, 1 skipped. `ruff check src/ tests/`
  limpio. `GET /equipos/6/cuotas` contra data real devuelve `ciclo_id`/`neto`/
  `impuestos`/`bruto`/`pagada` (cuota 3 del equipo 6 → `pagada: true`). Frontend
  compila 100% sin warnings (icono `lock_open`). Commits: `f181339` (chore dev),
  `bb4d1ec` (api), `cf0c049` (frontend).
