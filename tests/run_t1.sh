#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T1: Finance Running — Synchronous (REST API) ==="
ensure_infra
run_py "$ROOT_DIR/tests/db_helper.py" --add-unique --reset-scenario T1_SYNC_1 --reset-scenario T1_SYNC_100

start_api 50

echo "--- T1a: Sending 1 synchronous request ---"
run_py -m academic.client_sync --count 1 --scenario T1_SYNC_1
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T1_SYNC_1 --fees 1 --logs 1 --send-ok 1 --send-fail 0 --status-check SUCCESS=1
run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T1_SYNC_1

echo "--- T1b: Sending 100 synchronous requests ---"
run_py -m academic.client_sync --count 100 --scenario T1_SYNC_100
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T1_SYNC_100 --fees 100 --logs 100 --send-ok 100 --send-fail 0 --status-check SUCCESS=100
echo "=== T1 PASSED ==="
