# Seguridad de la API (JWT, login, CORS, credenciales, upload)

Auditoría read-only → plan aprobado. Alcance elegido por el usuario: «Todo menos revocación (T1–T5)». Cada fix con test-first, un commit por unidad (tocan auth/seguridad → riesgo alto, commit aislado para revisión).

## Specs

- **S1** — «Tengo problemas de seguridad?» (auditoría de la API)
- **S2** — «Prepara un plan» (plan de corrección)
- **S3** — Alcance: «Todo menos revocación (T1–T5)» → JWT fail-fast, rate limiter conectado, CORS restringido, credenciales DB sin default, límite de upload. T6 (revocación) queda fuera.
- **S4** — Test-first por cada cambio; un commit por unidad (Conventional Commits); commit local, nunca pushear (sigue el criterio de la rama).

## Tasks

- **T1** JWT_SECRET fail-fast en producción (Settings + compose). Test RED en test_config.py. `6cfdcce` ✅
- **T2** Conectar `LimitadorIntentosLogin` a `/auth/login` (429 tras 5 fallos). Test RED en test_api.py. `23a3255` ✅
- **T3** CORS restringido por `CORS_ORIGINS` (default acotado, requerido en prod). Test RED en test_api.py + test_config.py. `822927c` ✅
- **T4** Quitar defaults `claro` de credenciales DB en deploy compose (`:?` requerido). Verificación `docker compose config`. `e9753f9` ✅
- **T5** Límite de tamaño en `/ciclos/importar` (`IMPORT_MAX_BYTES`, 413). Test RED en test_importar.py. `a6191fb` ✅

## Log

- **L1** — 2026-11-28: «Tengo problemas de seguridad?»
- **L2** — 2026-11-28: «Prepara un plan»
- **L3** — 2026-11-28: alcance elegido «Todo menos revocación (T1–T5)».
- **L4** — T1 hecho: Settings centraliza JWT y valida fail-fast en prod; compose usa `:?`. 386 unit passed.
- **L5** — T2 hecho: limitador conectado a /auth/login (singleton + Depends). 523 unit passed.
- **L6** — T3 hecho: CORS por CORS_ORIGINS (requerido en prod, default localhost:3000). 527 unit passed.
- **L7** — T4 hecho: credenciales DB `:?` (sin default `claro`); compose config falla sin vars y valida con ellas.
- **L8** — T5 hecho: upload con límite IMPORT_MAX_BYTES (default 20 MiB), 413 por exceso. 528 unit passed.
- **L9** — Cierre: suite completa (units + integración Postgres) **585 passed, 1 skipped** (1 warning preexistente de starlette). 5 tareas, 6 commits en `refactor-deuda-tecnica`. Pendiente de push/merge (decisión del usuario).
