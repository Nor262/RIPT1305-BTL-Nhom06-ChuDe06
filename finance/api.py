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


@app.post("/api/fees")
def create_fee(payload: FeeMessage) -> JSONResponse:
    """Synchronously create a fee record and write integration_log."""
    received_at = utc_now()
    delay_ms = get_delay_ms()
    if delay_ms > 0:
        time.sleep(delay_ms / 1000.0)

    try:
        result_status, fee_id, processed_at = save_fee_and_log(
            msg=payload,
            mode="SYNC",
            received_at=received_at,
            redelivered=False,
        )
    except pymysql.err.DataError as exc:
        try:
            log_failed_processing(
                mode="SYNC",
                message_id=payload.message_id,
                scenario=payload.scenario,
                sent_at=payload.created_at,
                received_at=received_at,
                redelivered=False,
                error_msg=f"DataError: {exc}",
            )
        except Exception:
            pass
        raise HTTPException(status_code=422, detail=f"Invalid DB value: {exc}") from exc
    except Exception as exc:
        try:
            log_failed_processing(
                mode="SYNC",
                message_id=payload.message_id,
                scenario=payload.scenario,
                sent_at=payload.created_at,
                received_at=received_at,
                redelivered=False,
                error_msg=str(exc),
            )
        except Exception:
            pass
        raise HTTPException(status_code=503, detail=f"Database error: {exc}") from exc

    http_code = 201 if result_status == "SUCCESS" else 200
    return JSONResponse(
        status_code=http_code,
        content={
            "status": result_status,
            "fee_id": fee_id,
            "message_id": payload.message_id,
            "scenario": payload.scenario,
            "sent_at": payload.created_at.isoformat(),
            "received_at": received_at.isoformat(),
            "processed_at": processed_at.isoformat(),
        },
    )


