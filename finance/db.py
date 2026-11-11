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


