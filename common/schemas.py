"""Pydantic message schemas, raw metadata extraction, and UTC datetime helpers."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def to_mysql_dt(dt: Optional[datetime]) -> Optional[datetime]:
    """Convert a datetime to naive UTC suitable for PyMySQL DATETIME(6) columns."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def to_iso_utc(dt: Optional[datetime]) -> Optional[str]:
    """Serialize naive or aware datetime consistently as UTC ISO-8601."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def extract_raw_metadata(
    raw_text: str,
    default_scenario: str = "MANUAL",
    fallback_message_id: Optional[str] = None,
) -> tuple[Optional[str], str]:
    """Extract message_id and non-blank scenario from raw JSON with safe fallbacks."""
    msg_id: Optional[str] = (
        fallback_message_id.strip()
        if isinstance(fallback_message_id, str) and fallback_message_id.strip()
        else None
    )
    scenario = (
        default_scenario.strip()
        if isinstance(default_scenario, str) and default_scenario.strip()
        else "MANUAL"
    )
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict):
            raw_id = parsed.get("message_id")
            if isinstance(raw_id, str) and raw_id.strip():
                msg_id = raw_id.strip()
            raw_sc = parsed.get("scenario")
            if isinstance(raw_sc, str) and raw_sc.strip():
                scenario = raw_sc.strip()
    except Exception:
        pass
    return msg_id, scenario


class FeeMessage(BaseModel):
    """Canonical fee creation payload shared by REST API and RabbitMQ flows."""

    message_id: str = Field(..., min_length=1, max_length=36)
    student_id: str = Field(..., min_length=1, max_length=20)
    course_id: str = Field(..., min_length=1, max_length=20)
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False)
    created_at: datetime
    scenario: str = Field(default="MANUAL", min_length=1, max_length=32)

    @field_validator("message_id")
    @classmethod
    def validate_uuid(cls, value: str) -> str:
        cleaned = value.strip()
        try:
            uuid.UUID(cleaned)
        except ValueError as exc:
            raise ValueError("message_id must be a valid UUID string") from exc
        return cleaned

    @field_validator("student_id", "course_id", "scenario")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank")
        return cleaned

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
