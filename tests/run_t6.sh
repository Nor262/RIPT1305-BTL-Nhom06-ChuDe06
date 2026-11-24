#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

t6_restore_unique() {
    run_py "$ROOT_DIR/tests/db_helper.py" --add-unique >/dev/null 2>&1 || true
}
EXTRA_CLEANUP="t6_restore_unique"

echo "========================================================================"
echo "=== T6: CONTROLLED EXPERIMENT — Redelivery WITHOUT Idempotency       ==="
echo "=== Note: Temporarily drops UNIQUE(message_id) to prove duplicates   ==="
echo "=== occur under at-least-once delivery if idempotency is missing.    ==="
echo "========================================================================"

ensure_infra
stop_consumer
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --purge-queues --reset-scenario T6_NO_DEDUP --drop-unique

echo "--- Step 1: Start Consumer with CRASH_BEFORE_ACK=1 (will crash after DB commit, before basic_ack) ---"
start_consumer 50 0 1 0

echo "--- Step 2: Publish 1 message (T6_NO_DEDUP) ---"
run_py -m academic.publisher --count 1 --scenario T6_NO_DEDUP

echo "--- Step 3: Wait for Consumer crash before basic_ack ---"
wait_consumer_exit 15
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T6_NO_DEDUP --expected 1 --timeout 10

echo "--- Step 4: Restart clean Consumer (CRASH_BEFORE_ACK=0); broker redelivers unacked message ---"
start_consumer 50 0 0 0
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T6_NO_DEDUP --expected 2 --timeout 15

run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T6_NO_DEDUP \
    --fees 2 --logs 2 --send-ok 1 --status-check SUCCESS=1 --status-check REDELIVERED=1
run_py "$ROOT_DIR/tests/db_helper.py" --snapshot-fees T6_NO_DEDUP
run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T6_NO_DEDUP

echo "--- Step 5: Restoring UNIQUE(message_id) constraint after controlled experiment ---"
run_py "$ROOT_DIR/tests/db_helper.py" --add-unique
echo "=== T6 PASSED (2 duplicate fee rows observed & snapshotted; UNIQUE restored) ==="
