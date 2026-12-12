#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME="$ROOT/.runtime"
PIDFILE="$RUNTIME/server.pid"
LOGFILE="$RUNTIME/server.log"
PORT=8765
running_pid() {
  [[ -f "$PIDFILE" ]] || return 1
  local pid args
  pid="$(cat "$PIDFILE")"
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  args="$(ps -p "$pid" -o args= 2>/dev/null || true)"
  [[ "$args" == *"$ROOT/.venv/bin/uvicorn app.main:app"* && "$args" == *"--port $PORT"* ]] || return 1
  [[ "$(readlink -f "/proc/$pid/cwd" 2>/dev/null || true)" == "$ROOT/backend" ]] || return 1
  printf '%s' "$pid"
}
case "${1:-}" in
  start)
    if pid="$(running_pid)"; then echo "Already running (PID $pid)"; exit 0; fi
    if (echo > /dev/tcp/127.0.0.1/$PORT) >/dev/null 2>&1; then echo "Port $PORT is already in use" >&2; exit 1; fi
    if [[ -f "$ROOT/.env" ]]; then
      set -a
      source "$ROOT/.env"
      set +a
    fi
    [[ -x "$ROOT/.venv/bin/uvicorn" ]] || { echo "Install backend dependencies first" >&2; exit 1; }
    [[ -d "$ROOT/frontend/node_modules" ]] || { echo "Install frontend dependencies first" >&2; exit 1; }
    (cd "$ROOT/frontend" && env -u COMPASS_GITHUB_CLIENT_SECRET -u COMPASS_GITHUB_CLIENT_ID -u COMPASS_GITHUB_API_TOKEN npm run build)
    (umask 077; mkdir -p "$RUNTIME" "$ROOT/data"; touch "$LOGFILE"; chmod 700 "$RUNTIME" "$ROOT/data"; chmod 600 "$LOGFILE")
    if ! (cd "$ROOT/backend" && umask 077 && "$ROOT/.venv/bin/python" -m alembic -c alembic.ini upgrade head); then
      echo "Database migration failed; server was not started" >&2
      exit 1
    fi
    (cd "$ROOT/backend"; setsid "$ROOT/.venv/bin/uvicorn" app.main:app --host 0.0.0.0 --port "$PORT" --no-access-log --no-proxy-headers >> "$LOGFILE" 2>&1 < /dev/null & echo $! > "$PIDFILE"; chmod 600 "$PIDFILE")
    for _ in {1..30}; do
      if curl --silent --fail "http://127.0.0.1:$PORT/api/health" >/dev/null && curl --silent --fail "http://127.0.0.1:$PORT/api/ready" >/dev/null; then echo "Running at http://127.0.0.1:$PORT (PID $(cat "$PIDFILE"))"; exit 0; fi
      sleep 0.2
    done
    if pid="$(running_pid)"; then kill "$pid"; fi
    rm -f "$PIDFILE"
    echo "Server did not become healthy; see logs" >&2; exit 1 ;;
  stop)
    if pid="$(running_pid)"; then kill "$pid"; rm -f "$PIDFILE"; echo "Stopped PID $pid"; else echo "Not running"; fi ;;
  status)
    if pid="$(running_pid)"; then echo "Running (PID $pid)"; else echo "Not running"; exit 1; fi ;;
  logs)
    if [[ -f "$LOGFILE" ]]; then tail -n 80 "$LOGFILE"; else echo "No logs yet"; fi ;;
  *) echo "Usage: $0 {start|stop|status|logs}" >&2; exit 2 ;;
esac
