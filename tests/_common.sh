#!/usr/bin/env bash
# Shared bash helpers for bai06 test scripts (T1-T9).

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
elif [[ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]]; then
    PYTHON_BIN="$ROOT_DIR/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python)"
else
    echo "[test] ERROR: No Python interpreter found." >&2
    exit 1
fi

if command -v cygpath >/dev/null 2>&1; then
    export PYTHONPATH="$(cygpath -w "$ROOT_DIR")"
else
    export PYTHONPATH="$ROOT_DIR"
fi

# Parse FINANCE_API_URL dynamically (supports .env overrides)
_api_info="$("$PYTHON_BIN" -c "
from urllib.parse import urlparse
from common.config import get_finance_api_url
u = get_finance_api_url()
p = urlparse(u)
host = p.hostname or '127.0.0.1'
port = p.port or (443 if p.scheme == 'https' else 80)
print(u, host, port)
")" || { echo "[test] ERROR: Cannot load Python config (did you run pip install -r requirements.txt?)" >&2; exit 1; }
read -r API_BASE_URL API_HOST API_PORT <<<"$_api_info"

API_PID=""
CONSUMER_PID=""
EXTRA_CLEANUP=""
TMP_DIR="$(mktemp -d)"

_terminate_pid() {
    local pid="$1"
    if [[ -z "${pid:-}" ]] || ! kill -0 "$pid" 2>/dev/null; then
        return 0
    fi
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 50); do
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid" 2>/dev/null || true
            return 0
        fi
        sleep 0.1
    done
    kill -9 "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
}

stop_api() {
    _terminate_pid "${API_PID:-}"
    API_PID=""
}

stop_consumer() {
    _terminate_pid "${CONSUMER_PID:-}"
    CONSUMER_PID=""
}

cleanup() {
    local exit_code="${1:-$?}"
    stop_api
    stop_consumer
    if [[ -n "${EXTRA_CLEANUP:-}" ]]; then
        "$EXTRA_CLEANUP" || true
    fi
    if [[ "$exit_code" -ne 0 ]]; then
        echo "--- [test] Failure detected (exit=$exit_code). Dumping background logs ---" >&2
        if [[ -s "$TMP_DIR/api.log" ]]; then
            echo "--- api.log (last 40 lines) ---" >&2
            tail -n 40 "$TMP_DIR/api.log" >&2 || true
        fi
