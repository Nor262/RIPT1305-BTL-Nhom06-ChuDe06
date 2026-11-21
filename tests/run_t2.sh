#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T2: Finance Running — Asynchronous (RabbitMQ) ==="
ensure_infra
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --add-unique --purge-queues --reset-scenario T2_ASYNC_1 --reset-scenario T2_ASYNC_100

start_consumer 50 0 0 0

echo "--- T2a: Publishing 1 asynchronous message ---"
run_py -m academic.publisher --count 1 --scenario T2_ASYNC_1
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T2_ASYNC_1 --expected 1 --timeout 15
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T2_ASYNC_1 --fees 1 --logs 1 --send-ok 1 --send-fail 0 --status-check SUCCESS=1
run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T2_ASYNC_1

echo "--- T2b: Publishing 100 asynchronous messages ---"
run_py -m academic.publisher --count 100 --scenario T2_ASYNC_100
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T2_ASYNC_100 --expected 100 --timeout 90
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T2_ASYNC_100 --fees 100 --logs 100 --send-ok 100 --send-fail 0 --status-check SUCCESS=100
echo "=== T2 PASSED ==="
