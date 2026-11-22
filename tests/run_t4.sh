#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

PAUSE_FOR_SCREENSHOT=0
if [[ "${1:-}" == "--pause" ]]; then
    PAUSE_FOR_SCREENSHOT=1
fi

echo "=== T4: Finance Consumer Stopped — Asynchronous Queue Buffering & Recovery ==="
ensure_infra
stop_consumer
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --add-unique --purge-queues --reset-scenario T4_ASYNC_DOWN

echo "--- Step 1: Consumer stopped, publishing 20 messages ---"
run_py -m academic.publisher --count 20 --scenario T4_ASYNC_DOWN

DEPTH_BEFORE="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)"
assert_eq "$DEPTH_BEFORE" "20" "fee.create ready messages while Consumer is down"

if [[ "$PAUSE_FOR_SCREENSHOT" == "1" ]]; then
    MGMT_PORT="$("$PYTHON_BIN" -c "import os; from common import config; print(os.getenv('RABBITMQ_MGMT_PORT', '15672'))")"
    echo ">>> Open RabbitMQ Management UI (http://localhost:${MGMT_PORT}) -> Queues -> fee.create (Ready = 20)."
    read -r -p "Press Enter after capturing screenshot to start Finance Consumer..." || true
fi

echo "--- Step 2: Starting Finance Consumer to drain buffered messages ---"
start_consumer 50 0 0 0
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T4_ASYNC_DOWN --expected 20 --timeout 45

DEPTH_AFTER="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)"
assert_eq "$DEPTH_AFTER" "0" "fee.create ready messages after Consumer recovery"
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T4_ASYNC_DOWN --fees 20 --logs 20 --send-ok 20 --send-fail 0 --status-check SUCCESS=20
echo "=== T4 PASSED ==="
