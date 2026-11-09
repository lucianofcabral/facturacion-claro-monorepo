# Port backend FastAPI (arquitectura limpia)

Reusar las capas `domain`, `application` e `infrastructure` del repo de referencia
`fact-claro-nicegui` (arquitectura hexagonal) y agregar una capa `presentation`
con FastAPI. Repo nuevo, no clonar el repo nicegui dentro del proyecto.

## Specs

- **S1** — "QUIERO CREAR EL BACKEND CON FASTAPI" — Backend HTTP con FastAPI.
- **S2** — "CON ARQUITECTURA LIMPIA" — Arquitectura limpia/hexagonal (domain /
  application / infrastructure / presentation), el core no conoce HTTP.
- **S3** — Reusar `domain`, `application` e `infrastructure` (y sus tests) del
  repo de referencia, ajustando imports `src.` → `src.fact_claro_api.`.
- **S4** — Auth con JWT (access token). bcrypt queda para verificar credenciales.
- **S5** — DB sync SQLAlchemy + psycopg (PostgreSQL); reuso directo de repos.
- **S6** — Repo nuevo (no clonar `fact-claro-nicegui` dentro del proyecto).

## Tasks

- **T1** — Portar capa `domain` (S1, S2, S3, S6) — commit `a66eee6` ✅
- **T2** — Portar capa `application` (S3) — commit `564feb1` ✅
- **T3** — Portar capa `infrastructure` (S3, S5) — commit `5a2f087` ✅
- **T4** — Portar tests + tooling + `sql/create_tables.sql` (S3) — commit `d127c07` ✅
- **T5** — Capa `presentation` FastAPI: app factory, DI, JWT (S1, S2, S4) — commit `dba0f33` ✅
- **T6** — Verificar imports, pytest, ruff; cerrar feature (S1–S6) — commit de cierre.

## Log

- **L1** — Usuario: "MIRA EL REPOSITORIO DE REFERENCIA, QUIERO CREAR EL BACKEND
  CON FASTAPI. CON ARQUITECTURA LIMPIA, QUÉ RECOMENDAS?"
- **L2** — Usuario: "dale" (aprueba repo nuevo + port de 3 capas + tests, defaults
  JWT y sync SQLAlchemy + psycopg).
- **L3** — Port ejecutado; 235 tests verdes (domain+application+presentation),
  49/53 infrastructure (4 E2E requieren datos reales locales en `data/files/`).
