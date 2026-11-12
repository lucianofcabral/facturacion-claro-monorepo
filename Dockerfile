# Imagen de producción de la API FastAPI (fact-claro-api).
# Base: uv + Python 3.14 (coincide con requires-python del proyecto).

FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Manifestos + código fuente. Se instala sin el grupo dev (pytest, ruff, etc.)
# usando el lockfile congelado para reproducibilidad. README.md es requerido
# por el build backend (readme = "README.md" en pyproject.toml).
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

EXPOSE 8000

# El entry point levanta uvicorn en 0.0.0.0:8000 (src/fact_claro_api/__init__.py).
CMD ["fact-claro-api"]
