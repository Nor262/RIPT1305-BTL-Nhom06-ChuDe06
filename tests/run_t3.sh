#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T3: Finance Stopped — Synchronous Failure (Connection Refused) ==="
ensure_infra
stop_api
assert_api_port_free

run_py "$ROOT_DIR/tests/db_helper.py" --reset-scenario T3_SYNC_DOWN
run_py -m academic.client_sync --count 5 --scenario T3_SYNC_DOWN
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T3_SYNC_DOWN --fees 0 --logs 0 --send-ok 0 --send-fail 5
run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T3_SYNC_DOWN
echo "=== T3 PASSED ==="
