#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "=== T8: Invalid Payloads, DLQ Routing (basic_nack requeue=False) & HTTP 422 ==="
ensure_infra
run_py "$ROOT_DIR/tests/db_helper.py" --assert-no-consumers --add-unique --purge-queues --reset-scenario T8_INVALID --reset-scenario T8_INVALID_SYNC

start_api 50
start_consumer 50 0 0 0

echo "--- Step 1: Publish 3 invalid messages to RabbitMQ (malformed JSON, missing field, negative amount) ---"
run_py -m academic.publisher --scenario T8_INVALID --raw-json "{bad json"
run_py -m academic.publisher --scenario T8_INVALID --raw-json '{"message_id":"11111111-1111-4111-8111-111111111101","student_id":"SV001","course_id":"IT101","created_at":"2026-01-01T00:00:00Z","scenario":"T8_INVALID"}'
run_py -m academic.publisher --scenario T8_INVALID --raw-json '{"message_id":"11111111-1111-4111-8111-111111111102","student_id":"SV002","course_id":"IT102","amount":"-500","created_at":"2026-01-01T00:00:00Z","scenario":"T8_INVALID"}'

echo "--- Step 2: Publish 1 valid message immediately after to confirm Consumer stays alive ---"
run_py -m academic.publisher --count 1 --scenario T8_INVALID

run_py "$ROOT_DIR/tests/db_helper.py" --wait-scenario T8_INVALID --expected 4 --timeout 15

MAIN_DEPTH="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create)"
DLQ_DEPTH="$(run_py "$ROOT_DIR/tests/db_helper.py" --queue-depth fee.create.dlq)"
assert_eq "$MAIN_DEPTH" "0" "fee.create ready messages after invalid+valid handling"
assert_eq "$DLQ_DEPTH" "3" "fee.create.dlq dead-lettered invalid messages"

run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T8_INVALID \
    --fees 1 --logs 4 --send-ok 4 --status-check INVALID_PAYLOAD=3 --status-check SUCCESS=1

echo "--- Step 3: Send 3 invalid payloads over REST API (missing field, amount=-500, invalid UUID -> expect HTTP 422) ---"
run_py -m academic.client_sync --scenario T8_INVALID_SYNC --raw-json '{"student_id":"SV001","scenario":"T8_INVALID_SYNC"}'
run_py -m academic.client_sync --scenario T8_INVALID_SYNC --raw-json '{"message_id":"22222222-2222-4222-8222-222222222201","student_id":"SV002","course_id":"IT102","amount":-500,"created_at":"2026-01-01T00:00:00Z","scenario":"T8_INVALID_SYNC"}'
run_py -m academic.client_sync --scenario T8_INVALID_SYNC --raw-json '{"message_id":"not-a-uuid","student_id":"SV003","course_id":"IT103","amount":1800000,"created_at":"2026-01-01T00:00:00Z","scenario":"T8_INVALID_SYNC"}'

# Assert all 3 returned HTTP 422 (never HTTP 500)
HTTP_422_COUNT="$("$PYTHON_BIN" -c "
from common.config import get_mysql_connection
conn = get_mysql_connection('academic_db', role='admin')
with conn.cursor() as cur:
    cur.execute(\"SELECT COUNT(*) AS c FROM send_log WHERE scenario='T8_INVALID_SYNC' AND http_status=422\")
    print(cur.fetchone()['c'])
conn.close()
")"
assert_eq "$HTTP_422_COUNT" "3" "REST API returned HTTP 422 for all 3 invalid payloads"

run_py "$ROOT_DIR/tests/db_helper.py" --assert-counts T8_INVALID_SYNC \
    --fees 0 --logs 3 --send-ok 0 --send-fail 3 --status-check INVALID_PAYLOAD=3

run_py "$ROOT_DIR/tests/db_helper.py" --show-scenario T8_INVALID
echo "=== T8 PASSED ==="
