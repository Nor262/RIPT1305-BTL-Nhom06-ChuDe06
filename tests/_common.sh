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
        if [[ -s "$TMP_DIR/consumer.log" ]]; then
            echo "--- consumer.log (last 40 lines) ---" >&2
            tail -n 40 "$TMP_DIR/consumer.log" >&2 || true
        fi
    fi
    rm -rf "$TMP_DIR"
    exit "$exit_code"
}

trap 'exit 130' INT
trap 'exit 143' TERM
trap cleanup EXIT

run_py() {
    "$PYTHON_BIN" "$@"
}

ensure_infra() {
    if command -v docker >/dev/null 2>&1; then
        (cd "$ROOT_DIR" && docker compose up -d >/dev/null)
    fi
    run_py "$ROOT_DIR/tests/db_helper.py" --wait-infra
}

assert_api_port_free() {
    if "$PYTHON_BIN" -c "import socket; s=socket.socket(); s.settimeout(0.5); rc=s.connect_ex(('${API_HOST}', ${API_PORT})); s.close(); exit(0 if rc != 0 else 1)" 2>/dev/null; then
        return 0
    fi
    echo "[test] ERROR: Port ${API_HOST}:${API_PORT} is already in use by an external process. Stop it first." >&2
    return 1
}

start_api() {
    local delay_ms="${1:-50}"
    stop_api
    assert_api_port_free
    FINANCE_DELAY_MS="$delay_ms" "$PYTHON_BIN" -m uvicorn finance.api:app --host "$API_HOST" --port "$API_PORT" --log-level warning >"$TMP_DIR/api.log" 2>&1 &
    API_PID=$!
    for _ in $(seq 1 40); do
        if ! kill -0 "$API_PID" 2>/dev/null; then
            echo "[test] ERROR: Finance API exited early. Log:" >&2
            cat "$TMP_DIR/api.log" >&2 || true
            return 1
        fi
        if "$PYTHON_BIN" -c "import requests; r=requests.get('${API_BASE_URL}/health', timeout=1); assert r.status_code==200" 2>/dev/null; then
            echo "[test] Finance API ready (PID=$API_PID, url=${API_BASE_URL}, delay_ms=$delay_ms)"
            return 0
        fi
        sleep 0.25
    done
    echo "[test] ERROR: Finance API failed to start. Log:" >&2
    cat "$TMP_DIR/api.log" >&2 || true
    return 1
}

start_consumer() {
    local delay_ms="${1:-50}"
    local auto_ack="${2:-0}"
    local crash_before_ack="${3:-0}"
    local crash_during_process="${4:-0}"
    stop_consumer
    FINANCE_DELAY_MS="$delay_ms" \
    AUTO_ACK="$auto_ack" \
    CRASH_BEFORE_ACK="$crash_before_ack" \
    CRASH_DURING_PROCESS="$crash_during_process" \
        "$PYTHON_BIN" -u -m finance.consumer >"$TMP_DIR/consumer.log" 2>&1 &
    CONSUMER_PID=$!
    for _ in $(seq 1 40); do
        if grep -q "Listening on queue=" "$TMP_DIR/consumer.log" 2>/dev/null; then
            echo "[test] Finance Consumer ready (PID=$CONSUMER_PID, auto_ack=$auto_ack, delay_ms=$delay_ms, crash_before_ack=$crash_before_ack, crash_during_process=$crash_during_process)"
            return 0
        fi
        if ! kill -0 "$CONSUMER_PID" 2>/dev/null; then
            echo "[test] ERROR: Consumer exited early. Log:" >&2
            cat "$TMP_DIR/consumer.log" >&2 || true
            return 1
        fi
        sleep 0.2
    done
    echo "[test] ERROR: Consumer readiness timed out. Log:" >&2
    cat "$TMP_DIR/consumer.log" >&2 || true
    return 1
}

wait_consumer_exit() {
    local timeout_sec="${1:-15}"
    local waited=0
    while kill -0 "$CONSUMER_PID" 2>/dev/null; do
        if (( waited >= timeout_sec * 10 )); then
            echo "[test] ERROR: Consumer did not crash/exit within ${timeout_sec}s" >&2
            cat "$TMP_DIR/consumer.log" >&2 || true
            return 1
        fi
        sleep 0.1
        waited=$((waited + 1))
    done
    set +e
    wait "$CONSUMER_PID" 2>/dev/null
    local rc=$?
    set -e
    CONSUMER_PID=""
    echo "[test] Consumer exited with code=$rc"
    return 0
}

assert_eq() {
    local actual="$1"
    local expected="$2"
    local label="$3"
    if [[ "$actual" != "$expected" ]]; then
        echo "[ASSERT FAIL] $label: actual='$actual', expected='$expected'" >&2
        return 1
    fi
    echo "[ASSERT OK] $label: $actual == $expected"
}
