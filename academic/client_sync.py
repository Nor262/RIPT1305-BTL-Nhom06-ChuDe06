"""Academic synchronous client (Method i: direct HTTP POST /api/fees)."""

from __future__ import annotations

import argparse
import sys
import time

import requests

from academic.db import (
    SendLogEntry,
    build_body_bytes,
    prepare_send_items,
    print_summary,
    record_send_logs_batch,
)
from common.config import get_finance_api_url
from common.schemas import utc_now


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Academic synchronous client sending HTTP POST /api/fees."
    )
    parser.add_argument("--count", type=int, default=1, help="Number of requests to send")
    parser.add_argument("--scenario", type=str, default="MANUAL", help="Scenario tag")
    parser.add_argument(
        "--timeout", type=float, default=5.0, help="HTTP request timeout in seconds"
    )
    parser.add_argument(
        "--api-url",
        type=str,
        default=get_finance_api_url(),
        help="Finance API base URL",
    )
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
        help="Send a raw JSON body verbatim (used to test invalid payloads in T8)",
    )
    return parser.parse_args()


def main() -> int:
    return 0
