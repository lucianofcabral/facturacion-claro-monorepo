# Imagen de producción del frontend Reflex (fact-claro-frontend).
#
# En producción `reflex run --env prod` sirve el frontend compilado Y el
# backend de estado (websocket /_event, /ping, /_upload) desde un único server.
# El puerto lo fija `backend_port=8001` en rxconfig.py (8001, para no chocar
# con la API FastAPI en el 8000), así que Caddy proxy a `frontend:8001`.
#
# El frontend se compila en el BUILD (reflex export) para que el arranque sea
# rápido y el contenedor no necesite red para hacer `bun install` al levantar.

FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

# Reflex usa bun (si está en PATH) para compilar el frontend, en vez de bajar
# el suyo propio.
COPY --from=oven/bun:1 /usr/local/bin/bun /usr/local/bin/bun

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# 1) Dependencias Python (reflex + openpyxl).
COPY requirements.txt .
RUN uv venv && uv pip install -r requirements.txt

# 2) Código de la app Reflex + assets + lock de frontend (bun).
COPY rxconfig.py ./
COPY reflex.lock ./reflex.lock
COPY assets ./assets
COPY fact_claro_frontend ./fact_claro_frontend

# 3) Pre-compila el frontend (bun install + react-router build) dentro de la
#    imagen para que el arranque no baje dependencias ni compile.
RUN reflex export --no-zip

EXPOSE 8001

# Producción: sirve frontend + backend de estado en un único puerto (8001).
CMD ["reflex", "run", "--env", "prod"]
