"""Database, queue, and assertion utilities for automated tests T1-T9."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

import pika.exceptions
import pymysql

from common.config import (
    DLQ_NAME,
    DLX_NAME,
    MAIN_QUEUE,
    get_mysql_connection,
)
from common.rabbit import declare_topology, get_connection

SNAPSHOT_PATH = _ROOT_DIR / "tests" / ".t6_snapshot.json"


def _conn(database: Optional[str] = None) -> pymysql.connections.Connection:
    return get_mysql_connection(database=database, role="admin")


def wait_infra(timeout_sec: int = 90) -> None:
    """Block until MySQL (admin + academic/finance roles + seed rows) and RabbitMQ are ready."""
    deadline = time.monotonic() + timeout_sec
    last_err = ""
    while time.monotonic() < deadline:
        try:
            conn = _conn("finance_db")
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS c FROM academic_db.students")
                stu_cnt = int(cur.fetchone()["c"])
                cur.execute("SELECT COUNT(*) AS c FROM academic_db.courses")
                crs_cnt = int(cur.fetchone()["c"])
            conn.close()
            if stu_cnt == 0 or crs_cnt == 0:
                raise RuntimeError(
                    "Seed tables academic_db.students/courses are empty. "
                    "If using an old mysql_data volume, run `docker compose down -v && docker compose up -d`."
                )

            for role in ("academic", "finance"):
                rconn = get_mysql_connection(role=role)
                with rconn.cursor() as rcur:
                    rcur.execute("SELECT 1")
                rconn.close()

            rmq = get_connection(heartbeat=10)
            rmq.close()
            print("[db_helper] Infrastructure ready (MySQL roles + RabbitMQ).", flush=True)
            return
        except Exception as exc:
            last_err = str(exc)
            time.sleep(1.5)
    raise RuntimeError(
        f"Infrastructure not ready after {timeout_sec}s: {last_err}. "
        "If using an old mysql_data volume or changed DB passwords, run `docker compose down -v && docker compose up -d`."
    )


def has_unique_index() -> bool:
    """Return True if uq_fees_message_id exists on finance_db.fees."""
    conn = _conn("finance_db")
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM INFORMATION_SCHEMA.STATISTICS
                WHERE TABLE_SCHEMA = 'finance_db'
                  AND TABLE_NAME = 'fees'
                  AND INDEX_NAME = 'uq_fees_message_id'
                """
            )
            row = cur.fetchone()
            return bool(row and row["cnt"] > 0)
    finally:
        conn.close()


def drop_unique_index() -> None:
    """Temporarily drop UNIQUE(message_id) for controlled T6 experiment."""
    if not has_unique_index():
        print("[db_helper] uq_fees_message_id already absent.", flush=True)
        return
    conn = _conn("finance_db")
    try:
        with conn.cursor() as cur:
            cur.execute("ALTER TABLE finance_db.fees DROP INDEX uq_fees_message_id")
        conn.commit()
        print("[db_helper] Dropped uq_fees_message_id (T6 controlled experiment).", flush=True)
    finally:
        conn.close()


def add_unique_index() -> None:
    """Deduplicate fees rows safely if needed, then ensure UNIQUE(message_id)."""
    if has_unique_index():
        print("[db_helper] uq_fees_message_id already present.", flush=True)
        return
    conn = _conn("finance_db")
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE f1 FROM finance_db.fees f1
                INNER JOIN finance_db.fees f2
                    ON f1.message_id = f2.message_id
                   AND f1.fee_id > f2.fee_id
                """
            )
            removed = cur.rowcount
            cur.execute(
                "ALTER TABLE finance_db.fees ADD UNIQUE KEY uq_fees_message_id (message_id)"
            )
        conn.commit()
        print(
            f"[db_helper] Restored uq_fees_message_id (cleaned {removed} duplicate fee rows).",
            flush=True,
        )
    finally:
        conn.close()


def snapshot_fees(scenario: str) -> None:
    """Save observed fees count for `scenario` before subsequent cleanup."""
    conn = _conn("finance_db")
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM finance_db.fees WHERE scenario = %s",
                (scenario,),
            )
            cnt = int(cur.fetchone()["cnt"])
    finally:
        conn.close()

    data = {}
    if SNAPSHOT_PATH.exists():
        try:
            data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data[scenario] = {"fees_observed": cnt}
    SNAPSHOT_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[db_helper] Saved snapshot for {scenario}: fees_observed={cnt}", flush=True)


def reset_scenario(scenario: str) -> None:
    """Delete rows belonging to a specific scenario across all log/data tables."""
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM academic_db.send_log WHERE scenario = %s", (scenario,))
            cur.execute(
                "DELETE FROM finance_db.integration_log WHERE scenario = %s", (scenario,)
            )
            cur.execute("DELETE FROM finance_db.fees WHERE scenario = %s", (scenario,))
        conn.commit()
        print(f"[db_helper] Reset scenario={scenario}", flush=True)
    finally:
        conn.close()


def reset_all() -> None:
    """Clear all runtime tables, snapshots, and ensure UNIQUE(message_id) is active."""
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE academic_db.send_log")
            cur.execute("TRUNCATE TABLE finance_db.integration_log")
            cur.execute("TRUNCATE TABLE finance_db.fees")
        conn.commit()
    finally:
        conn.close()
    if SNAPSHOT_PATH.exists():
        SNAPSHOT_PATH.unlink()
    add_unique_index()
    purge_queues()
    print("[db_helper] Reset all tables, restored UNIQUE index, and purged queues.", flush=True)


def purge_queues() -> None:
    """Declare topology and purge both main and dead-letter queues."""
    conn = get_connection()
    try:
        ch = conn.channel()
        declare_topology(ch)
        ch.queue_purge(queue=MAIN_QUEUE)
        ch.queue_purge(queue=DLQ_NAME)
        print(f"[db_helper] Purged queues: {MAIN_QUEUE}, {DLQ_NAME}", flush=True)
    finally:
        if conn.is_open:
            conn.close()


