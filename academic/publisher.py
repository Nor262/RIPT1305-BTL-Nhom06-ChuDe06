"""Academic asynchronous publisher (Method ii: durable RabbitMQ + Publisher Confirms)."""

from __future__ import annotations

import argparse
import sys
import time

import pika
import pika.exceptions

from academic.db import (
    SendLogEntry,
    build_body_bytes,
    prepare_send_items,
    print_summary,
    record_send_logs_batch,
)
from common.config import MAIN_QUEUE
from common.rabbit import declare_topology, get_connection
from common.schemas import utc_now


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Academic asynchronous publisher using persistent RabbitMQ messages."
    )
    parser.add_argument("--count", type=int, default=1, help="Number of messages to publish")
    parser.add_argument("--scenario", type=str, default="MANUAL", help="Scenario tag")
    parser.add_argument(
        "--message-id",
        type=str,
        default=None,
        help="Optional explicit UUID when --count 1",
    )
    parser.add_argument(
        "--raw-json",
        type=str,
        default=None,
        help="Publish raw body verbatim (bypasses schema validation for T8 DLQ test)",
    )
    return parser.parse_args()


def main() -> int:
    return 0
