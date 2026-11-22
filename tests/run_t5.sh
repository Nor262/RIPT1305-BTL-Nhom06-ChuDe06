#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T5: Broker Restart — Message Persistence (durable=True + delivery_mode=2) ==="
ensure_infra
stop_consumer
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --add-unique --purge-queues --reset-scenario T5_BROKER_RESTART

echo "--- Step 1: Publishing 5 persistent messages while Consumer is stopped ---"
run_py -m academic.publisher --count 5 --scenario T5_BROKER_RESTART
DEPTH_PRE="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)"
assert_eq "$DEPTH_PRE" "5" "fee.create ready messages before RabbitMQ restart"

echo "--- Step 2: Restarting RabbitMQ broker container ---"
(cd "$ROOT_DIR" && docker compose restart rabbitmq)
run_py "$ROOT_DIR/tests/db_helper.py" --wait-infra

DEPTH_POST="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)"
assert_eq "$DEPTH_POST" "5" "fee.create ready messages surviving RabbitMQ restart"

echo "--- Step 3: Starting Consumer to process surviving messages ---"
start_consumer 50 0 0 0
run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T5_BROKER_RESTART --expected 5 --timeout 20
run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T5_BROKER_RESTART --fees 5 --logs 5 --send-ok 5 --send-fail 0 --status-check SUCCESS=5
echo "=== T5 PASSED ==="
