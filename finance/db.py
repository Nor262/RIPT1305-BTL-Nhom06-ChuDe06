"""Finance database access layer (isolated to finance_db, connection-reused)."""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any, Optional

import pymysql
import pymysql.cursors

from common.config import get_mysql_connection
from common.schemas import FeeMessage, to_iso_utc, to_mysql_dt, utc_now

_thread_local = threading.local()


def get_finance_connection() -> pymysql.connections.Connection:
    """Return a reusable thread-local transactional connection to finance_db."""
    conn: Optional[pymysql.connections.Connection] = getattr(
        _thread_local, "conn", None
    )
    if conn is not None:
        try:
            conn.ping(reconnect=True)
            return conn
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
    conn = get_mysql_connection(database="finance_db", role="finance")
    _thread_local.conn = conn
    return conn


def check_health() -> bool:
    """Verify connectivity to finance_db."""
    conn = get_finance_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT 1 AS ok")
        row = cur.fetchone()
    conn.commit()
    return bool(row and row.get("ok") == 1)


def _insert_integration_log(
    cur: pymysql.cursors.Cursor,
    *,
    message_id: Optional[str],
    scenario: str,
    mode: str,
    sent_at: Optional[datetime],
    received_at: datetime,
    processed_at: Optional[datetime],
    redelivered: bool,
    status: str,
    note: Optional[str],
) -> None:
    safe_msg_id = (
        message_id.strip()
        if isinstance(message_id, str) and 1 <= len(message_id.strip()) <= 36
        else None
    )
    safe_scenario = (
        scenario.strip()[:32]
        if isinstance(scenario, str) and scenario.strip()
        else "MANUAL"
    )
    cur.execute(
        """
        INSERT INTO integration_log (
            message_id, scenario, mode, sent_at, received_at,
            processed_at, redelivered, status, note
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            safe_msg_id,
            safe_scenario,
            mode,
            to_mysql_dt(sent_at),
            to_mysql_dt(received_at),
            to_mysql_dt(processed_at),
            1 if redelivered else 0,
            status,
            note,
        ),
    )


def save_fee_and_log(
    msg: FeeMessage,
    mode: str,
    received_at: datetime,
    redelivered: bool,
) -> tuple[str, Optional[int], datetime]:
    """Persist fee and audit log in a single atomic transaction.

    On MySQL 1062 (duplicate message_id), rolls back Transaction 1 and records
    `DUPLICATE_SKIPPED` in a separate Transaction 2.
    """
    conn = get_finance_connection()
    try:
        processed_at = utc_now()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO fees (
                    message_id, student_id, course_id, amount,
                    created_at, processed_mode, scenario
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    msg.message_id,
                    msg.student_id,
                    msg.course_id,
                    msg.amount,
                    to_mysql_dt(msg.created_at),
                    mode,
                    msg.scenario,
                ),
            )
            fee_id = int(cur.lastrowid)
            status = "REDELIVERED" if redelivered else "SUCCESS"
            note = (
                "Redelivered message inserted into fees (prior attempt uncommitted or UNIQUE disabled)"
                if redelivered
                else None
            )
            _insert_integration_log(
                cur,
                message_id=msg.message_id,
                scenario=msg.scenario,
                mode=mode,
                sent_at=msg.created_at,
                received_at=received_at,
                processed_at=processed_at,
                redelivered=redelivered,
                status=status,
                note=note,
            )
        conn.commit()
        return status, fee_id, processed_at
    except pymysql.err.IntegrityError as exc:
        conn.rollback()
        if exc.args and exc.args[0] == 1062:
            processed_at = utc_now()
            with conn.cursor() as cur:
                _insert_integration_log(
                    cur,
                    message_id=msg.message_id,
                    scenario=msg.scenario,
                    mode=mode,
                    sent_at=msg.created_at,
                    received_at=received_at,
                    processed_at=processed_at,
                    redelivered=redelivered,
                    status="DUPLICATE_SKIPPED",
                    note="Duplicate message_id blocked by UNIQUE constraint",
                )
            conn.commit()
            return "DUPLICATE_SKIPPED", None, processed_at
        raise
    except Exception:
        conn.rollback()
        raise


def log_invalid_payload(
    mode: str,
    raw_body: str,
    error_msg: str,
    received_at: datetime,
    scenario: str = "MANUAL",
    message_id: Optional[str] = None,
) -> None:
    """Record an invalid payload event in finance_db.integration_log."""
    conn = get_finance_connection()
    note = f"{error_msg} | raw={raw_body[:400]}"
    with conn.cursor() as cur:
        _insert_integration_log(
            cur,
            message_id=message_id,
            scenario=scenario,
            mode=mode,
            sent_at=None,
            received_at=received_at,
            processed_at=utc_now(),
            redelivered=False,
            status="INVALID_PAYLOAD",
            note=note,
        )
    conn.commit()


def log_failed_processing(
    mode: str,
    message_id: Optional[str],
    scenario: str,
    sent_at: Optional[datetime],
    received_at: datetime,
    redelivered: bool,
    error_msg: str,
) -> None:
    """Record a non-recoverable DB processing failure as status=FAILED."""
    conn = get_finance_connection()
    with conn.cursor() as cur:
        _insert_integration_log(
            cur,
            message_id=message_id,
            scenario=scenario,
            mode=mode,
            sent_at=sent_at,
            received_at=received_at,
            processed_at=utc_now(),
            redelivered=redelivered,
            status="FAILED",
            note=error_msg[:500],
        )
    conn.commit()


def list_fees(limit: int = 50, scenario: Optional[str] = None) -> list[dict[str, Any]]:
    """Fetch recent rows from finance_db.fees with UTC ISO timestamps."""
    conn = get_finance_connection()
    where_sql = "WHERE scenario = %s" if scenario else ""
    params: tuple[Any, ...] = (scenario, limit) if scenario else (limit,)
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT fee_id, message_id, student_id, course_id,
                   CAST(amount AS CHAR) AS amount, created_at,
                   processed_mode, scenario
            FROM fees
            {where_sql}
            ORDER BY fee_id DESC
            LIMIT %s
            """,
            params,
        )
        rows = list(cur.fetchall())
    conn.commit()
    for row in rows:
        row["created_at"] = to_iso_utc(row.get("created_at"))
    return rows


def list_logs(limit: int = 50, scenario: Optional[str] = None) -> list[dict[str, Any]]:
    """Fetch recent rows from finance_db.integration_log with UTC ISO timestamps."""
    conn = get_finance_connection()
    where_sql = "WHERE scenario = %s" if scenario else ""
    params: tuple[Any, ...] = (scenario, limit) if scenario else (limit,)
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT log_id, message_id, scenario, mode, sent_at,
                   received_at, processed_at, redelivered, status, note
            FROM integration_log
            {where_sql}
            ORDER BY log_id DESC
            LIMIT %s
            """,
            params,
        )
        rows = list(cur.fetchall())
    conn.commit()
    for row in rows:
        row["sent_at"] = to_iso_utc(row.get("sent_at"))
        row["received_at"] = to_iso_utc(row.get("received_at"))
        row["processed_at"] = to_iso_utc(row.get("processed_at"))
    return rows
