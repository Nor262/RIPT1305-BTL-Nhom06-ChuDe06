"""Finance RabbitMQ consumer (Asynchronous integration worker)."""

from __future__ import annotations

import json
import os
import signal
import sys
import time

import pymysql
from pydantic import ValidationError

from common.config import (
    DLQ_NAME,
    MAIN_QUEUE,
    get_delay_ms,
    is_auto_ack,
    is_crash_before_ack,
    is_crash_during_process,
)
from common.rabbit import declare_topology, get_connection
from common.schemas import FeeMessage, extract_raw_metadata, utc_now
from finance.db import (
    log_failed_processing,
    log_invalid_payload,
    save_fee_and_log,
)


def main() -> None:
    auto_ack = is_auto_ack()
    crash_before_ack = is_crash_before_ack()
    crash_during_process = is_crash_during_process()
    delay_ms = get_delay_ms()

    connection = get_connection()
    channel = connection.channel()
    declare_topology(channel)

    channel.basic_qos(prefetch_count=1)
    if auto_ack:
        print(
            "[Finance-ASYNC] WARNING: AUTO_ACK=1 enabled. Per AMQP 0-9-1, "
            "prefetch_count=1 is IGNORED when auto_ack=True — the broker pushes "
            "queued messages immediately without awaiting acknowledgement.",
            flush=True,
        )

    print(
        f"[Finance-ASYNC] Listening on queue='{MAIN_QUEUE}' (DLQ='{DLQ_NAME}') | "
        f"auto_ack={auto_ack} | delay_ms={delay_ms} | "
        f"crash_before_ack={crash_before_ack} | crash_during_process={crash_during_process}",
        flush=True,
    )

    shutting_down = False

    def handle_shutdown(signum, _frame) -> None:
        nonlocal shutting_down
        if shutting_down:
            return
        shutting_down = True
        print(f"[Finance-ASYNC] Received signal {signum}, stopping...", flush=True)
        try:
            if connection.is_open:
                connection.add_callback_threadsafe  # shutdown guard(channel.stop_consuming)
        except Exception:
            pass

    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    def on_message(ch, method, properties, body: bytes) -> None:
        received_at = utc_now()
        raw_text = body.decode("utf-8", errors="replace")
        redelivered = bool(method.redelivered)
        headers = getattr(properties, "headers", None) or {}
        header_scenario = headers.get("x-scenario")
        default_scenario = (
            str(header_scenario)
            if isinstance(header_scenario, str) and header_scenario.strip()
            else "MANUAL"
        )
        prop_msg_id = getattr(properties, "message_id", None)

        msg_id, scenario = extract_raw_metadata(
            raw_text,
            default_scenario=default_scenario,
            fallback_message_id=prop_msg_id,
        )

        # 1. Decode JSON & validate against canonical schema
        try:
            parsed = json.loads(raw_text)
            msg = FeeMessage.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            print(
                f"[Finance-ASYNC] Invalid payload rejected (DLQ={DLQ_NAME}): {exc}",
                flush=True,
            )
            try:
                log_invalid_payload(
                    mode="ASYNC",
                    raw_body=raw_text,
                    error_msg=str(exc),
                    received_at=received_at,
                    scenario=scenario,
                    message_id=msg_id,
                )
            except Exception as db_exc:
                print(
                    f"[Finance-ASYNC] Failed to log invalid payload: {db_exc}",
                    flush=True,
                )
            if not auto_ack:
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return

        # 2. Simulated processing delay (using connection.sleep to keep Pika heartbeat alive)
        if delay_ms > 0:
            connection.sleep(delay_ms / 1000.0)

        # 3. Controlled experiment hook: crash BEFORE DB commit (T9)
        if crash_during_process:
            print(
                f"[Finance-ASYNC] CRASH_DURING_PROCESS=1 triggered for message_id={msg.message_id} "
                "before DB commit — exiting immediately via os._exit(1).",
                flush=True,
            )
            os._exit(1)

        # 4. Persist fee and log atomically with poison-pill protection
        try:
            result_status, fee_id, processed_at = save_fee_and_log(
                msg=msg,
                mode="ASYNC",
                received_at=received_at,
                redelivered=redelivered,
            )
        except (pymysql.err.DataError, pymysql.err.IntegrityError) as exc:
            print(
                f"[Finance-ASYNC] Non-recoverable DB error for message_id={msg.message_id} "
                f"(routing to DLQ): {exc}",
                flush=True,
            )
            try:
                log_failed_processing(
                    mode="ASYNC",
                    message_id=msg.message_id,
                    scenario=msg.scenario,
                    sent_at=msg.created_at,
                    received_at=received_at,
                    redelivered=redelivered,
                    error_msg=f"Non-recoverable DB error: {exc}",
                )
            except Exception:
                pass
            if not auto_ack:
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return
        except (pymysql.err.OperationalError, pymysql.err.InterfaceError) as exc:
            print(
                f"[Finance-ASYNC] Transient DB error for message_id={msg.message_id} "
                f"(requeueing after 1s): {exc}",
                flush=True,
            )
            time.sleep(1.0)
            if not auto_ack:
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            return

        print(
            f"[Finance-ASYNC] processed message_id={msg.message_id} "
            f"status={result_status} fee_id={fee_id} redelivered={redelivered} "
            f"at={processed_at.isoformat()}",
            flush=True,
        )

        # 5. Controlled experiment hook: crash AFTER DB commit, BEFORE basic_ack (T6/T7)
        if crash_before_ack and not redelivered:
            print(
                f"[Finance-ASYNC] CRASH_BEFORE_ACK=1 triggered after DB commit for "
                f"message_id={msg.message_id}, exiting via os._exit(1) BEFORE basic_ack.",
                flush=True,
            )
            os._exit(1)

        # 6. Manual acknowledgement after DB transaction has committed
        if not auto_ack:
            ch.basic_ack(delivery_tag=method.delivery_tag)

    channel.basic_consume(
        queue=MAIN_QUEUE,
        on_message_callback=on_message,
        auto_ack=auto_ack,
    )

    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            if connection.is_open:
                connection.close()
        except Exception:
            pass
        print("[Finance-ASYNC] Consumer stopped cleanly.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[Finance-ASYNC] Fatal error: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
