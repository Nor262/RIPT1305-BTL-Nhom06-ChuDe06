"""Finance REST API service (Synchronous integration endpoint)."""

from __future__ import annotations

import time
from typing import Optional

import pymysql
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from common.config import get_delay_ms
from common.schemas import FeeMessage, extract_raw_metadata, utc_now
from finance.db import (
    check_health,
    list_fees,
    list_logs,
    log_failed_processing,
    log_invalid_payload,
    save_fee_and_log,
)

app = FastAPI(
    title="Finance Integration API",
    version="1.0.0",
    description="Synchronous REST endpoint for tuition fee creation (Subject 06).",
)


@app.get("/health")
def health() -> dict:
    """Check Finance DB readiness and report configured simulated processing delay."""
    try:
        ok = check_health()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"finance_db unavailable: {exc}",
        ) from exc

    return {
        "status": "ok" if ok else "degraded",
        "service": "finance-api",
        "delay_ms": get_delay_ms(),
    }


