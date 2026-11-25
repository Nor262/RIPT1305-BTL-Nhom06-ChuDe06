#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T9: Batch of 5 Messages — AUTO_ACK=1 (Multi-Message Loss) vs AUTO_ACK=0 ==="
ensure_infra
run_py "$ROOT_DIR/tests/db_helper.py" --add-unique

echo "--- Part A (AUTO_ACK=1): Publish 5 messages while Consumer is stopped ---"
stop_consumer
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --purge-queues --reset-scenario T9_AUTO_ACK_TRUE
run_py -m academic.publisher --count 5 --scenario T9_AUTO_ACK_TRUE
assert_eq "$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)" "5" "T9 Part A queued before consumer start"

echo "--- Part A: Start Consumer with AUTO_ACK=1, CRASH_DURING_PROCESS=1, delay=400ms ---"
start_consumer 400 1 0 1
wait_consumer_exit 15

DEPTH_A="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)"
assert_eq "$DEPTH_A" "0" "T9 Part A queue depth after crash (broker pushed & auto-acked batch ignoring prefetch)"

echo "--- Part A: Restart clean Consumer briefly to verify no messages remain to recover ---"
start_consumer 50 0 0 0
sleep 1.5
stop_consumer

run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T9_AUTO_ACK_TRUE --fees 0 --logs 0 --send-ok 5
echo "[T9 Part A Summary] Sent=5, Saved=0/5, Lost=5/5 (multi-message loss under auto_ack=True)"

echo "--- Part B (AUTO_ACK=0): Publish 5 messages while Consumer is stopped ---"
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --purge-queues --reset-scenario T9_AUTO_ACK_FALSE
run_py -m academic.publisher --count 5 --scenario T9_AUTO_ACK_FALSE
assert_eq "$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)" "5" "T9 Part B queued before consumer start"

echo "--- Part B: Start Consumer with AUTO_ACK=0, CRASH_DURING_PROCESS=1, delay=200ms ---"
start_consumer 200 0 0 1
wait_consumer_exit 15

echo "--- Part B: Restart clean Consumer (AUTO_ACK=0, CRASH_DURING_PROCESS=0) to recover all 5 ---"
start_consumer 50 0 0 0
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T9_AUTO_ACK_FALSE --expected 5 --timeout 20
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T9_AUTO_ACK_FALSE \
    --fees 5 --logs 5 --send-ok 5 --status-check SUCCESS=4 --status-check REDELIVERED=1
run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T9_AUTO_ACK_FALSE
echo "[T9 Part B Summary] Sent=5, Saved=5/5, Lost=0/5 (1 redelivered after crash + 4 queued via prefetch_count=1)"
echo "=== T9 PASSED ==="
