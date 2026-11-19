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
    args = parse_args()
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

    connection = None
    channel = None
    try:
        connection = get_connection()
        channel = connection.channel()
        declare_topology(channel)
        channel.confirm_delivery()
    except Exception as exc:
        now = utc_now()
        for msg_id, _payload, _raw in items:
            fail_count += 1
            log_entries.append(
                SendLogEntry(
                    msg_id,
                    args.scenario,
                    "ASYNC",
                    now,
                    None,
                    0.0,
                    "PUBLISH_FAILED",
                    None,
                    f"Broker connection/topology error: {exc}"[:300],
                )
            )
        try:
            record_send_logs_batch(log_entries)
        except Exception as db_exc:
            print(f"[Academic-ASYNC] Failed to write send_log: {db_exc}", file=sys.stderr)
        print_summary(
            label="Academic-ASYNC",
            scenario=args.scenario,
            ok_count=0,
            fail_count=fail_count,
            latencies_ms=[],
            wall_ms=0.0,
        )
        return 1

    wall_start = time.perf_counter()
    try:
        for idx, (msg_id, payload, raw_text) in enumerate(items):
            sent_at, body_bytes = build_body_bytes(payload, raw_text)
            props = pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json",
                message_id=msg_id,
                headers={"x-scenario": args.scenario},
            )

            t0 = time.perf_counter()
            try:
                channel.basic_publish(
                    exchange="",
                    routing_key=MAIN_QUEUE,
                    body=body_bytes,
                    properties=props,
                    mandatory=True,
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                acked_at = utc_now()
                latencies_ms.append(elapsed_ms)
                ok_count += 1
                log_entries.append(
                    SendLogEntry(
                        msg_id,
                        args.scenario,
                        "ASYNC",
                        sent_at,
                        acked_at,
                        elapsed_ms,
                        "PUBLISHED_CONFIRMED",
                        None,
                        f"Confirmed on queue={MAIN_QUEUE}",
                    )
                )
            except (
                pika.exceptions.AMQPConnectionError,
                pika.exceptions.StreamLostError,
                pika.exceptions.ChannelClosedByBroker,
            ) as exc:
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                for rem_id, _, _ in items[idx:]:
                    fail_count += 1
                    log_entries.append(
                        SendLogEntry(
                            rem_id,
                            args.scenario,
                            "ASYNC",
                            sent_at,
                            None,
                            elapsed_ms,
                            "PUBLISH_FAILED",
                            None,
                            f"AMQP connection lost: {exc}"[:300],
                        )
                    )
                break
            except Exception as exc:
                fail_count += 1
                log_entries.append(
                    SendLogEntry(
                        msg_id,
                        args.scenario,
                        "ASYNC",
                        sent_at,
                        None,
                        (time.perf_counter() - t0) * 1000.0,
                        "PUBLISH_FAILED",
                        None,
                        str(exc)[:300],
                    )
                )
    finally:
        if connection is not None and connection.is_open:
            connection.close()

    wall_ms = (time.perf_counter() - wall_start) * 1000.0
    try:
        record_send_logs_batch(log_entries)
    except Exception as db_exc:
        print(
            f"[Academic-ASYNC] WARNING: messages published ({ok_count}) but send_log batch failed: {db_exc}",
            file=sys.stderr,
            flush=True,
        )

    print_summary(
        label="Academic-ASYNC",
        scenario=args.scenario,
        ok_count=ok_count,
        fail_count=fail_count,
        latencies_ms=latencies_ms,
        wall_ms=wall_ms,
    )
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
