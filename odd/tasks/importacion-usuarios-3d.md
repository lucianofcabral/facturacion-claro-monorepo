# Fase 3d — Importación de ciclo + gestión de usuarios (admin)

Exponer la importación de un ciclo desde un `.gz` (use case
`ImportarCicloUseCase` ya existe) y la gestión de usuarios para admin. Usa el
archivo real de octubre (`data/files/2026 10/868586_det_fact.csv.gz`).

## Specs

- **S1** — "dale, en old dejé el .gz" — 3d: importación de ciclo + gestión de
  usuarios (admin).
- **S2** — Importar ciclo: endpoint multipart que recibe un `.gz` y llama
  `ImportarCicloUseCase`. `forzar_reemplazo` solo para admin.
- **S3** — Usuarios: listar / crear / cambiar password (use cases ya existen),
  solo admin.
- **S4** — Frontend: pantalla de importación (subir `.gz`) y pantalla de
  usuarios (admin).

## Tasks

- **T1** — Backend: endpoint importar (POST multipart `.gz`) (S1, S2) — 3d-1
- **T2** — Frontend: UI de importación (subir archivo + resultado) (S4) — 3d-2
- **T3** — Backend: endpoints de usuarios (list/create/password, admin) (S3) — 3d-3 ✅ `169086f`
- **T4** — Frontend: UI de usuarios (admin) (S4) — 3d-4 ✅ `732aebd`
- **T5** — Cierre: verificación integral + commits (S1–S4) ✅

## Log

- **L1** — Usuario: "dale, en old dejé el .gz"
- **L2** — El `.gz` (`868586_det_fact.csv.gz`) parsea OK: 8158 registros,
  ciclo 2026-10-02 → 2026-11-01, 2 facturas (`868586`, `18414`). Copiado a
  `data/files/2026 10/`.
- **L3** — Import live exitoso: `POST /ciclos/importar` con el `.gz` →
  ciclo_id 34 (octubre 2026), 2 facturas, 27 conceptos, 10 planes, 12 líneas,
  8154 consumos, 4 cargos. Fix de dependencia: `python-multipart` (UploadFile).
- **L4** — Usuarios completa: `GET/POST /usuarios` + `PUT /usuarios/{id}/password`
  (admin-only vía `get_current_admin`), respuestas con `UserOut` (sin
  `password_hash`). Frontend `/usuarios` (tabla + alta + cambio de contraseña,
  link en nav solo admin). Verificación: 10 tests nuevos (guard 403, create
  201, duplicado 409, password inválida 422, cambio 200/404, sin token 401) +
  suite completa 335 passed + `reflex export` compila limpio.
- **L5** — Smoke test live OK (rebuild imagen app + `up -d`): login admin →
  `GET /usuarios` (1 usuario), `POST /usuarios` (201, sin password_hash),
  login usuario común, `GET /usuarios` con ese token → 403, `PUT
  /usuarios/{id}/password` → 200, re-login con password nueva → 200 (vieja →
  401). Usuario de prueba borrado. El servicio `frontend` del stack sigue
  siendo el placeholder nginx (deploy Reflex = Fase 3, aparte).
