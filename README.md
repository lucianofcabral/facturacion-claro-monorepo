# fact-claro-api

Backend HTTP (FastAPI) del sistema de facturación Claro, con arquitectura
limpia (hexagonal / ports & adapters). Reusa las capas de dominio, aplicación
e infraestructura del proyecto de referencia `fact-claro-nicegui`.

## Arquitectura

```
src/fact_claro_api/
├── domain/          # Entities (Pydantic frozen), Ports (Protocol), DTOs, Enums, Exceptions
├── application/     # Use cases (commit explícito, rollback en __exit__)
├── infrastructure/  # Adapters SQLAlchemy (sufijo Orm), Repos, UoW, config
└── presentation/    # FastAPI: app factory, DI, seguridad JWT, routers, schemas
```

Regla de dependencia: `domain` no importa capas externas; `application` e
`infrastructure` dependen solo de `domain`; `presentation` depende de las tres.
El core no conoce HTTP.

## Stack

- Python 3.14 · FastAPI · SQLAlchemy 2 · PostgreSQL (psycopg)
- Auth JWT (HS256) + bcrypt
- Gestión de dependencias y entorno: uv

## Setup

```bash
uv sync
```

Variables de entorno requeridas (creá un `.env` en la raíz):

| Variable | Descripción |
| --- | --- |
| `APP_ENV` | `dev` / `prod` / `test` |
| `DATABASE_USER` / `DATABASE_PASSWORD` | credenciales de PostgreSQL |
| `DATABASE_HOST` / `DATABASE_PORT` / `DATABASE_SCHEMA` | conexión |
| `JWT_SECRET` | secreto para firmar tokens (obligatorio en producción) |
| `JWT_ALGORITHM` | `HS256` por defecto |
| `JWT_EXPIRE_MINUTES` | vencimiento del token (`480` por defecto) |

## Ejecutar

```bash
uv run uvicorn fact_claro_api.presentation.main:create_app --factory --reload
```

o bien:

```bash
uv run fact-claro-api
```

## Endpoints

- `GET /health` — healthcheck público
- `POST /auth/login` — login (JSON `{username, password}`) → JWT
- `GET /auth/me` — usuario autenticado (Bearer)
- `GET /ciclos` — ciclos paginados con totales (Bearer)
- `GET /ciclos/activos` — ciclos con cierre vigente (Bearer)
- `POST /ciclos/{ciclo_id}/factura` — genera y devuelve la factura PDF (Bearer)

## Tests

```bash
uv run pytest tests/domain tests/application tests/presentation   # sin DB
uv run pytest tests/infrastructure                                 # requiere Docker (testcontainers)
```

Los tests E2E de importación (`tests/infrastructure/test_import_ciclo.py`)
requieren datos reales locales en `data/files/` que no están en git.
