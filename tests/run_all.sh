#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

echo "========================================================================"
echo "=== Running Full Suite T1 -> T9 and Generating Benchmark Report      ==="
echo "========================================================================"

ensure_infra
run_py "$ROOT_DIR/tests/db_helper.py" --reset-all

for t in t1 t2 t3 t4 t5 t6 t7 t8 t9; do
    echo ""
    bash "$ROOT_DIR/tests/run_${t}.sh"
done

echo ""
echo "=== Generating Comparison Report (docs/benchmark_report.md & .csv) ==="
run_py "$ROOT_DIR/tests/report.py"

echo "========================================================================"
echo "=== ALL TESTS T1..T9 PASSED AND REPORT GENERATED                     ==="
echo "========================================================================"
