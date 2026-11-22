#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T7: Deduplication / Idempotency with UNIQUE(message_id) ==="
ensure_infra
stop_consumer
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --purge-queues --add-unique --reset-scenario T7_WITH_DEDUP

echo "--- Step 1: Start Consumer with CRASH_BEFORE_ACK=1 ---"
start_consumer 50 0 1 0

echo "--- Step 2: Publish 1 message (T7_WITH_DEDUP) ---"
run_py -m academic.publisher --count 1 --scenario T7_WITH_DEDUP

echo "--- Step 3: Wait for Consumer crash before basic_ack ---"
wait_consumer_exit 15
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T7_WITH_DEDUP --expected 1 --timeout 10

echo "--- Step 4: Restart clean Consumer (CRASH_BEFORE_ACK=0); UNIQUE(message_id) blocks duplicate ---"
start_consumer 50 0 0 0
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T7_WITH_DEDUP --expected 2 --timeout 15

run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T7_WITH_DEDUP \
    --fees 1 --logs 2 --send-ok 1 --status-check SUCCESS=1 --status-check DUPLICATE_SKIPPED=1
run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T7_WITH_DEDUP
echo "=== T7 PASSED (Exactly 1 fee row stored; duplicate skipped & logged) ==="
