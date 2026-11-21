#!/usr/bin/env bash
# =============================================================================
# dev.sh — levanta y frena el stack de desarrollo completo de fact-claro-api.
#
#   ./dev.sh up      Levanta PostgreSQL + API (8000) + frontend (3000).
#   ./dev.sh down    Frena API y frontend (la DB queda con sus datos).
#   ./dev.sh reset   Borra la base y la recrea desde cero (PIERDE los datos).
#
# Prerequisitos: Docker y uv instalados.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Estado y logs en el directorio temporal del sistema, fuera del repo.
RUN_DIR="${TMPDIR:-/tmp}/fact-claro-dev"
mkdir -p "$RUN_DIR"
API_PID_FILE="$RUN_DIR/api.pid"
FRONTEND_PID_FILE="$RUN_DIR/frontend.pid"
API_LOG="$RUN_DIR/api.log"
FRONTEND_LOG="$RUN_DIR/frontend.log"

BLUE=$'\033[1;34m'; GREEN=$'\033[1;32m'; RED=$'\033[1;31m'; RESET=$'\033[0m'
info() { printf '%s[dev]%s %s\n' "$BLUE" "$RESET" "$*"; }
ok()   { printf '%s[dev]%s %s\n' "$GREEN" "$RESET" "$*"; }
die()  { printf '%s[dev]%s %s\n' "$RED" "$RESET" "$*" >&2; exit 1; }

require() {
  command -v "$1" >/dev/null 2>&1 || die "Falta '$1'. Instalalo antes de usar dev.sh."
}

# --- helpers de procesos -----------------------------------------------------
is_running() {
  local pid_file="$1"
  [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null
}

kill_proc() {
  local pid_file="$1" name="$2"
  if [[ -f "$pid_file" ]]; then
    local pid; pid="$(cat "$pid_file")"
    if kill -0 "$pid" 2>/dev/null; then
      info "Frenando $name (PID $pid)..."
      kill "$pid" 2>/dev/null || true
      # uvicorn --reload y reflex levantan procesos hijos: matamos el árbol.
      pkill -P "$pid" 2>/dev/null || true
      sleep 1
    fi
    rm -f "$pid_file"
  fi
}

# --- pasos -------------------------------------------------------------------
start_db() {
  info "Levantando PostgreSQL (docker compose up -d db)..."
  docker compose up -d db
  info "Esperando a que PostgreSQL esté sano..."
  for _ in $(seq 1 30); do
    if docker compose exec -T db pg_isready -U claro -d fact_claro >/dev/null 2>&1; then
      ok "PostgreSQL listo."
      return 0
    fi
    sleep 1
  done
  die "PostgreSQL no respondió a tiempo. Mirá: docker compose logs db"
}

ensure_env() {
  if [[ ! -f .env ]]; then
    info "No existe .env; lo creo desde env.example."
    cp env.example .env
  fi
}

start_api() {
  if is_running "$API_PID_FILE"; then
    info "La API ya está corriendo (PID $(cat "$API_PID_FILE"))."
    return 0
  fi
  info "Sincronizando dependencias (uv sync)..."
  uv sync
  info "Levantando la API en http://localhost:8000 ..."
  nohup uv run uvicorn fact_claro_api.presentation.main:create_app \
    --factory --reload >"$API_LOG" 2>&1 &
  echo $! > "$API_PID_FILE"
  ok "API corriendo (PID $(cat "$API_PID_FILE"), log: $API_LOG)."
}

start_frontend() {
  if is_running "$FRONTEND_PID_FILE"; then
    info "El frontend ya está corriendo (PID $(cat "$FRONTEND_PID_FILE"))."
    return 0
  fi
  info "Levantando el frontend en http://localhost:3000 ..."
  (
    cd frontend
    nohup uv run reflex run >"$FRONTEND_LOG" 2>&1 &
    echo $! > "$FRONTEND_PID_FILE"
  )
  ok "Frontend corriendo (PID $(cat "$FRONTEND_PID_FILE"), log: $FRONTEND_LOG)."
}

# --- comandos ----------------------------------------------------------------
cmd_up() {
  require docker
  require uv
  start_db
  ensure_env
  start_api
  start_frontend
  echo
  ok "Stack levantado:"
  ok "  API:      http://localhost:8000   (health: /health)"
  ok "  Frontend: http://localhost:3000"
  info "Logs: API -> $API_LOG · Frontend -> $FRONTEND_LOG"
  info "Para frenar API y frontend usá './dev.sh down' (la DB queda con datos)."
}

cmd_down() {
  kill_proc "$API_PID_FILE" "la API"
  kill_proc "$FRONTEND_PID_FILE" "el frontend"
  ok "API y frontend frenados. La DB sigue viva; frenala con: docker compose down"
}

cmd_reset() {
  info "Borrando y recreando la base desde cero (docker compose down -v)..."
  docker compose down -v
  start_db
  ok "Base recreada con data de ejemplo. Levantá la app con: ./dev.sh up"
}

usage() {
  cat <<'EOF'
Uso:
  ./dev.sh up      Levanta PostgreSQL + API (8000) + frontend (3000).
  ./dev.sh down    Frena API y frontend (la DB queda con sus datos).
  ./dev.sh reset   Borra la base y la recrea desde cero (PIERDE los datos).
EOF
}

case "${1:-up}" in
  up)    cmd_up ;;
  down)  cmd_down ;;
  reset) cmd_reset ;;
  -h|--help|help) usage ;;
  *)     usage; die "Comando desconocido: '$1'" ;;
esac
