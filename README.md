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

## Dev rápido (Docker + data falsa)

Levanta PostgreSQL con esquema y data de ejemplo en un comando:

```bash
docker compose up -d db
```

La primera vez se crea el volumen y corren en orden
`sql/create_tables.sql` (esquema) y `sql/seed_dev.sql` (data falsa: ciclos,
facturas, líneas, cuotas, un usuario admin y uno user). Luego copiá
`env.example` a `.env` (o crealo a mano) y arrancá la app:

```bash
uv sync
uv run uvicorn fact_claro_api.presentation.main:create_app --factory --reload
```

Credenciales del seed:

| Usuario | Password | Rol |
| --- | --- | --- |
| `admin` | `Admin123!` | `admin` |
| `user` | `User1234!` | `user` |

Para reiniciar la base desde cero:
`docker compose down -v && docker compose up -d db`.

## Setup

```bash
uv sync
```

Variables de entorno requeridas (creá un `.env` en la raíz):

| Variable | Descripción |
| --- | --- |
| `APP_ENV` | `dev` / `prod` / `test` |
| `DATABASE_USER` / `DATABASE_PASSWORD` | credenciales de PostgreSQL |
| `DATABASE_HOST` / `DATABASE_PORT` / `DATABASE_SCHEMA` | conexión (ojo: `DATABASE_SCHEMA` es el **nombre de la base**, no el schema de Postgres) |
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
- `GET /ciclos/{ciclo_id}/resumen` — resumen por línea del cierre vigente (Bearer; `?cod_cobranzas=` repetible o separado por comas)
- `GET /ciclos/{ciclo_id}/resumen/cobranzas` — cobranzas del snapshot para el selector (Bearer)

## Tests

```bash
uv run pytest tests/domain tests/application tests/presentation   # sin DB
uv run pytest tests/infrastructure                                 # requiere Docker (testcontainers)
```

Los tests E2E de importación (`tests/infrastructure/test_import_ciclo.py`)
requieren datos reales locales en `data/files/` que no están en git.
