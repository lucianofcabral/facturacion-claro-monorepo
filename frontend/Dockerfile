# Imagen de producción del frontend Reflex (fact-claro-frontend).
#
# En producción `reflex run --env prod` sirve el frontend compilado Y el
# backend de estado (websocket /_event, /ping, /_upload) desde un único server.
# El puerto lo fija `backend_port=8001` en rxconfig.py (8001, para no chocar
# con la API FastAPI en el 8000), así que Caddy proxy a `frontend:8001`.
#
# El frontend se compila en el BUILD (reflex export) para que el arranque sea
# rápido y el contenedor no necesite red para instalar dependencias al levantar.
#
# Node/npm en vez de Bun: Bun exige SSE4.2 en el CPU (el server es una VM KVM
# con CPU genérico kvm64 que no lo expone), así que el build de producción
# crasheaba al arrancar. Node corre en CPUs sin SSE4.2. REFLEX_USE_NPM hace
# que Reflex use npm en lugar de bun.

FROM node:22-bookworm-slim AS nodejs

FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

COPY --from=nodejs /usr/local/bin/node /usr/local/bin/node
COPY --from=nodejs /usr/local/lib/node_modules /usr/local/lib/node_modules

# En la imagen de node, `npm` y `npx` son symlinks a binarios dentro de
# node_modules. Docker COPY los dereferencia y rompe el `require` relativo
# (MODULE_NOT_FOUND ../lib/cli.js), así que los recreamos para que Node
# resuelva el path real del módulo.
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH" \
    REFLEX_USE_NPM=true

WORKDIR /app

# 1) Dependencias Python (reflex + openpyxl).
COPY requirements.txt .
RUN uv venv && uv pip install -r requirements.txt

# 2) Código de la app Reflex + assets + lock de frontend (npm).
COPY rxconfig.py ./
COPY reflex.lock ./reflex.lock
COPY assets ./assets
COPY fact_claro_frontend ./fact_claro_frontend

# 3) Pre-compila el frontend (npm install + react-router build) dentro de la
#    imagen para que el arranque no baje dependencias ni compile.
RUN reflex export --no-zip

EXPOSE 8001

# Producción: sirve frontend + backend de estado en un único puerto (8001).
CMD ["reflex", "run", "--env", "prod"]
