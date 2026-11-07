"""Centralized environment configuration, DB connection helper, and RabbitMQ constants."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import pymysql
import pymysql.cursors
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
_ENV_FILE = BASE_DIR / ".env"
if _ENV_FILE.exists():
    load_dotenv(_ENV_FILE)

# RabbitMQ topology constants (shared by both publisher and consumer)
MAIN_QUEUE = "fee.create"
DLX_NAME = "fee.dlx"
DLQ_NAME = "fee.create.dlq"
DLQ_ROUTING_KEY = "fee.create.dlq"


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def get_mysql_config(database: Optional[str] = None, role: str = "admin") -> dict:
    """Return PyMySQL connection kwargs for the requested database and privilege role."""
    if role == "academic":
        user = os.getenv("ACADEMIC_DB_USER", "academic_user")
        password = os.getenv("ACADEMIC_DB_PASS", "academic_pass")
        db_name = database or "academic_db"
    elif role == "finance":
        user = os.getenv("FINANCE_DB_USER", "finance_user")
        password = os.getenv("FINANCE_DB_PASS", "finance_pass")
        db_name = database or "finance_db"
    else:
        user = os.getenv("MYSQL_USER", "root")
        password = os.getenv("MYSQL_PASSWORD", "rootpass")
        db_name = database

    cfg = {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": user,
        "password": password,
        "charset": "utf8mb4",
        "autocommit": False,
    }
    if db_name is not None:
        cfg["database"] = db_name
    return cfg


def get_mysql_connection(
    database: Optional[str] = None, role: str = "admin"
) -> pymysql.connections.Connection:
    """Open a PyMySQL transactional connection with DictCursor."""
    cfg = get_mysql_config(database=database, role=role)
    return pymysql.connect(**cfg, cursorclass=pymysql.cursors.DictCursor)


def get_rabbitmq_config() -> dict:
    """Return RabbitMQ AMQP connection parameters."""
    return {
        "host": os.getenv("RABBITMQ_HOST", "127.0.0.1"),
        "port": int(os.getenv("RABBITMQ_PORT", "5672")),
        "user": os.getenv("RABBITMQ_USER", "guest"),
        "password": os.getenv("RABBITMQ_PASS", "guest"),
    }


def get_finance_api_url() -> str:
    return os.getenv("FINANCE_API_URL", "http://127.0.0.1:8000").rstrip("/")


def get_delay_ms() -> int:
    return max(0, int(os.getenv("FINANCE_DELAY_MS", "50")))


def is_auto_ack() -> bool:
    return _env_bool("AUTO_ACK", False)


def is_crash_before_ack() -> bool:
    return _env_bool("CRASH_BEFORE_ACK", False)


def is_crash_during_process() -> bool:
    return _env_bool("CRASH_DURING_PROCESS", False)
