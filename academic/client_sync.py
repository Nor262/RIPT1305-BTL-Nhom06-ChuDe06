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
    args = parse_args()
    endpoint = f"{args.api_url.rstrip('/')}/api/fees"
    items = prepare_send_items(
        count=args.count,
        scenario=args.scenario,
        fixed_message_id=args.message_id,
        raw_json=args.raw_json,
    )

    ok_count = 0
    fail_count = 0
    latencies_ms: list[float] = []
    log_entries: list[SendLogEntry] = []

    wall_start = time.perf_counter()
    with requests.Session() as session:
        for msg_id, payload, raw_text in items:
            sent_at, body_bytes = build_body_bytes(payload, raw_text)
            t0 = time.perf_counter()
            try:
                resp = session.post(
                    endpoint,
                    data=body_bytes,
                    headers={
                        "Content-Type": "application/json",
                        "X-Scenario": args.scenario,
                    },
                    timeout=args.timeout,
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                acked_at = utc_now()
                latencies_ms.append(elapsed_ms)

                if 200 <= resp.status_code < 300:
                    ok_count += 1
                    send_status = "HTTP_OK"
                else:
                    fail_count += 1
                    send_status = "HTTP_ERROR"
                log_entries.append(
                    SendLogEntry(
                        msg_id,
                        args.scenario,
                        "SYNC",
                        sent_at,
                        acked_at,
                        elapsed_ms,
                        send_status,
                        resp.status_code,
                        resp.text[:300],
                    )
                )
            except requests.exceptions.Timeout as exc:
                fail_count += 1
                log_entries.append(
                    SendLogEntry(
                        msg_id,
                        args.scenario,
                        "SYNC",
                        sent_at,
                        None,
                        (time.perf_counter() - t0) * 1000.0,
                        "TIMEOUT",
                        None,
                        str(exc)[:300],
                    )
                )
            except requests.exceptions.ConnectionError as exc:
                fail_count += 1
                log_entries.append(
                    SendLogEntry(
                        msg_id,
                        args.scenario,
                        "SYNC",
                        sent_at,
                        None,
                        (time.perf_counter() - t0) * 1000.0,
                        "CONN_REFUSED",
                        None,
                        str(exc)[:300],
                    )
                )
            except requests.exceptions.RequestException as exc:
                fail_count += 1
                log_entries.append(
                    SendLogEntry(
                        msg_id,
                        args.scenario,
                        "SYNC",
                        sent_at,
                        None,
                        (time.perf_counter() - t0) * 1000.0,
                        "HTTP_ERROR",
                        None,
                        str(exc)[:300],
                    )
                )

    wall_ms = (time.perf_counter() - wall_start) * 1000.0
    record_send_logs_batch(log_entries)
    print_summary(
        label="Academic-SYNC",
        scenario=args.scenario,
        ok_count=ok_count,
        fail_count=fail_count,
        latencies_ms=latencies_ms,
        wall_ms=wall_ms,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
