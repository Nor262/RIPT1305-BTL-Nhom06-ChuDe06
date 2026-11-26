"""Generate experimental comparison report (Markdown & CSV) from MySQL logs."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

import pymysql

from academic.db import percentile
from common.config import BASE_DIR, get_delay_ms, get_mysql_connection
from common.schemas import utc_now

DOCS_DIR = BASE_DIR / "docs"
SNAPSHOT_PATH = BASE_DIR / "tests" / ".t6_snapshot.json"


def _fetch_latency_stats(
    conn: pymysql.connections.Connection, scenario: str
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT academic_ack_ms, send_status, sent_at, acked_at
            FROM academic_db.send_log
            WHERE scenario = %s
            ORDER BY id
            """,
            (scenario,),
        )
        send_rows = cur.fetchall()

        # Aggregate per message_id+mode to avoid M x N fan-out on retries/redelivery
        cur.execute(
            """
            SELECT
                s.message_id,
                MIN(s.sent_at) AS sent_at,
                MIN(f.processed_at) AS processed_at,
                TIMESTAMPDIFF(MICROSECOND, MIN(s.sent_at), MIN(f.processed_at)) / 1000.0 AS end_to_end_ms
            FROM academic_db.send_log s
            INNER JOIN finance_db.integration_log f
                ON s.message_id = f.message_id
               AND s.scenario = f.scenario
               AND s.mode = f.mode
            WHERE s.scenario = %s
              AND f.status IN ('SUCCESS', 'REDELIVERED')
              AND f.processed_at IS NOT NULL
            GROUP BY s.message_id, s.mode
            """,
            (scenario,),
        )
        summary_rows = cur.fetchall()

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM finance_db.fees WHERE scenario = %s",
            (scenario,),
        )
        fee_count = int(cur.fetchone()["cnt"])

    ack_vals = [
        float(r["academic_ack_ms"])
        for r in send_rows
        if r["academic_ack_ms"] is not None
        and r["send_status"] in ("HTTP_OK", "PUBLISHED_CONFIRMED")
    ]
    e2e_vals = [
        float(r["end_to_end_ms"])
        for r in summary_rows
        if r["end_to_end_ms"] is not None
    ]

    sent_times = [r["sent_at"] for r in send_rows if r["sent_at"] is not None]
    acked_times = [r["acked_at"] for r in send_rows if r["acked_at"] is not None]
    proc_times = [r["processed_at"] for r in summary_rows if r["processed_at"] is not None]

    acad_wall_ms = (
        (max(acked_times) - min(sent_times)).total_seconds() * 1000.0
        if sent_times and acked_times
        else 0.0
    )
    e2e_wall_ms = (
        (max(proc_times) - min(sent_times)).total_seconds() * 1000.0
        if sent_times and proc_times
        else 0.0
    )

    ok_count = sum(
        1 for r in send_rows if r["send_status"] in ("HTTP_OK", "PUBLISHED_CONFIRMED")
    )

    return {
        "scenario": scenario,
        "sent": len(send_rows),
        "send_ok": ok_count,
        "fees_saved": fee_count,
        "ack_avg_ms": sum(ack_vals) / len(ack_vals) if ack_vals else 0.0,
        "ack_p50_ms": percentile(ack_vals, 50),
        "ack_p95_ms": percentile(ack_vals, 95),
        "acad_wall_ms": acad_wall_ms,
        "e2e_avg_ms": sum(e2e_vals) / len(e2e_vals) if e2e_vals else 0.0,
        "e2e_p50_ms": percentile(e2e_vals, 50),
        "e2e_p95_ms": percentile(e2e_vals, 95),
        "e2e_wall_ms": e2e_wall_ms,
    }


def _fetch_scenario_summary(
    conn: pymysql.connections.Connection, scenario: str
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT mode, send_status, COUNT(*) AS cnt
            FROM academic_db.send_log
            WHERE scenario = %s
            GROUP BY mode, send_status
            """,
            (scenario,),
        )
        send_rows = cur.fetchall()

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM finance_db.fees WHERE scenario = %s",
            (scenario,),
        )
        fee_count = int(cur.fetchone()["cnt"])

        cur.execute(
            """
            SELECT status, COUNT(*) AS cnt
            FROM finance_db.integration_log
            WHERE scenario = %s
            GROUP BY status
            """,
            (scenario,),
        )
        log_rows = cur.fetchall()

    sent_total = sum(int(r["cnt"]) for r in send_rows)
    send_ok = sum(
        int(r["cnt"])
        for r in send_rows
        if r["send_status"] in ("HTTP_OK", "PUBLISHED_CONFIRMED")
    )
    modes = sorted({r["mode"] for r in send_rows})
    status_breakdown = {r["status"]: int(r["cnt"]) for r in log_rows}
    return {
        "scenario": scenario,
        "mode": "/".join(modes) if modes else "-",
        "sent": sent_total,
        "send_ok": send_ok,
        "fees_saved": fee_count,
        "statuses": status_breakdown,
    }


