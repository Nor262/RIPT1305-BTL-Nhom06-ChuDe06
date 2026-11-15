"""Academic database access layer (isolated to academic_db) and shared helpers."""

from __future__ import annotations

import json
import math
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, NamedTuple, Optional

import pymysql

from common.config import get_mysql_connection
from common.schemas import to_mysql_dt, utc_now

_cached_conn: Optional[pymysql.connections.Connection] = None


class SendLogEntry(NamedTuple):
    """Typed row for academic_db.send_log batch inserts."""

    message_id: str
    scenario: str
    mode: str
    sent_at: datetime
    acked_at: Optional[datetime]
    academic_ack_ms: Optional[float]
    send_status: str
    http_status: Optional[int] = None
    note: Optional[str] = None


def build_body_bytes(
    payload: Optional[dict[str, Any]], raw_text: Optional[str]
) -> tuple[datetime, bytes]:
    """Stamp `created_at` and encode payload or raw text right before sending."""
    sent_at = utc_now()
    if payload is not None:
        payload["created_at"] = sent_at.isoformat()
        return sent_at, json.dumps(payload).encode("utf-8")
    return sent_at, (raw_text or "").encode("utf-8")


def get_academic_connection() -> pymysql.connections.Connection:
    """Return a reusable connection exclusively to academic_db."""
    global _cached_conn
    if _cached_conn is not None:
        try:
            _cached_conn.ping(reconnect=True)
            return _cached_conn
        except Exception:
            try:
                _cached_conn.close()
            except Exception:
                pass
    _cached_conn = get_mysql_connection(database="academic_db", role="academic")
    return _cached_conn


def fetch_seed_pairs() -> list[tuple[str, str, Decimal]]:
    """Load synthetic student x course Cartesian pairs (up to 100 distinct combinations)."""
    conn = get_academic_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT student_id FROM students ORDER BY student_id")
        students = [row["student_id"] for row in cur.fetchall()]
        cur.execute(
            "SELECT course_id, tuition_fee FROM courses ORDER BY course_id"
        )
        courses = [
            (row["course_id"], Decimal(str(row["tuition_fee"])))
            for row in cur.fetchall()
        ]
    conn.commit()

    if not students or not courses:
        return [("SV001", "IT101", Decimal("1800000.00"))]

    pairs: list[tuple[str, str, Decimal]] = []
    for course_id, fee in courses:
        for student_id in students:
            pairs.append((student_id, course_id, fee))
    return pairs


def extract_raw_message_id(raw_json: str) -> str:
    """Extract a valid-length message_id from raw JSON or generate a fallback UUID."""
    try:
        parsed = json.loads(raw_json)
        if isinstance(parsed, dict) and isinstance(parsed.get("message_id"), str):
            val = parsed["message_id"].strip()
            if 1 <= len(val) <= 36:
                return val
    except Exception:
        pass
    return str(uuid.uuid4())


def prepare_send_items(
    count: int,
    scenario: str,
    fixed_message_id: Optional[str] = None,
    raw_json: Optional[str] = None,
) -> list[tuple[str, Optional[dict[str, Any]], Optional[str]]]:
    """Prepare `(message_id, payload_dict, raw_text)` items before timing starts."""
    if raw_json is not None:
        return [(extract_raw_message_id(raw_json), None, raw_json)]

    if count <= 0:
        raise ValueError("--count must be >= 1")
    if fixed_message_id and count != 1:
        raise ValueError("--message-id can only be used with --count 1")

    pairs = fetch_seed_pairs()
    items: list[tuple[str, Optional[dict[str, Any]], Optional[str]]] = []
    for idx in range(count):
        student_id, course_id, amount = pairs[idx % len(pairs)]
        msg_id = fixed_message_id if fixed_message_id else str(uuid.uuid4())
        payload = {
            "message_id": msg_id,
            "student_id": student_id,
            "course_id": course_id,
            "amount": str(amount),
            "created_at": utc_now().isoformat(),
            "scenario": scenario,
        }
        items.append((msg_id, payload, None))
    return items


