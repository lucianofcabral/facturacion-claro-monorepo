# Frontend Reflex — Fase 3a (esqueleto + login + layout)

Crear el frontend como un proyecto Reflex separado (`frontend/`) que consume la
API FastAPI por HTTP. Esta fase entrega el esqueleto: instalación, scaffold,
login funcional (JWT) y layout con navegación. Las pantallas de catálogos,
ciclos y resumen (3b/3c) van después.

## Specs

- **S1** — "3a" — esqueleto Reflex + login + layout/navegación.
- **S2** — `frontend/` es un proyecto Reflex propio (pyproject + venv aparte),
  alineado al modelo de deploy de 4 contenedores (frontend ≠ app).
- **S3** — Login contra `POST /auth/login`: guardar el JWT en el navegador
  (LocalStorage de Reflex) y adjuntar `Authorization: Bearer <token>` en las
  llamadas autenticadas. Base URL de la API configurable por env.
- **S4** — Layout con navegación (sidebar/navbar) y páginas placeholder para
  catálogos, ciclos y resumen por línea.

## Tasks

- **T1** — Instalar Reflex + scaffold del proyecto `frontend/` (S1, S2) ✅
- **T2** — Cliente HTTP a la API + estado de auth (token en LocalStorage) (S3) ✅
- **T3** — Página de login + redirect a home al autenticar (S3) ✅
- **T4** — Layout con navegación + páginas placeholder (S4) ✅
- **T5** — Verificación: login real contra el backend local + suite backend intacta + commit (S1–S4) ✅

## Log

- **L1** — Usuario: "3a"
- **L2** — Decisión: proyecto Reflex separado en `frontend/` (venv propio),
  no mezclado con el pyproject del backend. El `deploy/frontend/index.html`
  actual es placeholder y será reemplazado por el build de Reflex.
- **L3** — Verificado: Python 3.14.8 + Node 26 disponibles; Reflex 0.11
  soporta Python 3.14.
- **L4** — `uv` creó un workspace automáticamente: `frontend/` quedó como
  miembro y se agregó `[tool.uv.workspace]` al `pyproject.toml` raíz. El
  backend (`[project].dependencies`) no se tocó; comparte lockfile y venv.
- **L5** — Desvíos del scaffold (documentados por el worker, aceptados):
  `TailwindV4Plugin` fuera (el lock no trae `@tailwindcss/postcss` y rompía el
  build de producción); tema vía `RadixThemesPlugin`; `frontend/pyproject.toml`
  con `package = false` (es una app, no librería); ruta `/catalogos/lineas`
  (ASCII); páginas placeholder con card "en construcción"; `require_guest` en
  `/login`.
- **L6** — Verificación: `reflex export --no-zip` EXIT=0 (8 rutas compiladas);
  checks ad-hoc con `httpx.MockTransport` (10 AuthState + 4 api) OK; backend
  `tests/presentation` 41 passed; login REAL contra el stack: `POST /auth/login`
  200 con `access_token`+`user`, `GET /auth/me` Bearer 200, sin token 401.
