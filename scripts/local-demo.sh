#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state="$root/.runtime"
web_port="${WEB_PORT:-5173}"
api_port="${API_PORT:-8000}"
db_port="${DEMO_DB_PORT:-55443}"
redis_port="${DEMO_REDIS_PORT:-56389}"
web_host="${WEB_HOST:-127.0.0.1}"
demo_python="${DEMO_PYTHON:-python3}"

for dependency in node npm redis-server redis-cli curl "$demo_python"; do
    if ! command -v "$dependency" >/dev/null; then
        echo "Install $dependency first, or use Docker Compose." >&2
        exit 1
    fi
done

mkdir -p "$state/redis"
if [ -n "${DEMO_VENV:-}" ]; then
    venv="$DEMO_VENV"
else
    venv="$state/venv"
    if [ ! -x "$venv/bin/python" ]; then
        "$demo_python" -m venv "$venv"
    fi
    "$venv/bin/python" -m pip install --disable-pip-version-check -r "$root/server/requirements.txt"
fi
npm ci --prefix "$root/scripts/demo" --no-audit --no-fund
npm ci --prefix "$root/web" --no-audit --no-fund

pids=()
cleanup() {
    if [ "${#pids[@]}" -gt 0 ]; then
        kill "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

redis-server --bind 127.0.0.1 --port "$redis_port" --dir "$state/redis" --appendonly yes >"$state/redis.log" 2>&1 &
pids+=("$!")
node "$root/scripts/demo/start.mjs" "$state/postgres" "$db_port" >"$state/postgres.log" 2>&1 &
pids+=("$!")
(
    cd "$root/server"
    export DATABASE_POOL=1 REDIS_URL="redis://127.0.0.1:$redis_port/0"
    export DATABASE_URL="postgresql://postgres@127.0.0.1:$db_port/postgres?sslmode=disable"
    # PGlite shares the prepared statement namespace across socket connections.
    export DATABASE_DISABLE_PREPARE=1
    exec "$venv/bin/python" -m uvicorn sovereign.main:app --host 127.0.0.1 --port "$api_port" --ws-max-size 16384
) >"$state/api.log" 2>&1 &
api_pid="$!"
pids+=("$api_pid")

for ((retry=0; retry<45; retry++)); do
    if curl --silent --fail "http://127.0.0.1:$api_port/api/health" >/dev/null; then break; fi
    if ! kill -0 "$api_pid" 2>/dev/null; then
        tail -25 "$state/api.log" >&2
        exit 1
    fi
    sleep 1
done
curl --silent --fail "http://127.0.0.1:$api_port/api/health" >/dev/null || { tail -25 "$state/api.log" >&2; exit 1; }

echo "Open http://127.0.0.1:$web_port/ to play. Press Ctrl+C to stop."
(
    cd "$root/web"
    export WEB_HOST="$web_host" WEB_PORT="$web_port" API_PROXY="http://127.0.0.1:$api_port"
    exec node node_modules/vite/bin/vite.js --strictPort
) &
pids+=("$!")
wait "$!"
