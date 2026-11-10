"""RabbitMQ connection and shared topology declaration with DLX/DLQ support."""

from __future__ import annotations

import pika
import pika.exceptions

from common.config import (
    DLQ_NAME,
    DLQ_ROUTING_KEY,
    DLX_NAME,
    MAIN_QUEUE,
    get_rabbitmq_config,
)


def get_connection(heartbeat: int = 30) -> pika.BlockingConnection:
    """Create a blocking RabbitMQ connection using project configuration."""
    cfg = get_rabbitmq_config()
    credentials = pika.PlainCredentials(cfg["user"], cfg["password"])
    params = pika.ConnectionParameters(
        host=cfg["host"],
        port=cfg["port"],
        credentials=credentials,
        heartbeat=heartbeat,
        blocked_connection_timeout=30,
    )
    return pika.BlockingConnection(params)


def declare_topology(channel: pika.adapters.blocking_connection.BlockingChannel) -> None:
    """Declare DLX, DLQ, and main durable queue identically on publisher and consumer."""
    try:
        channel.exchange_declare(
            exchange=DLX_NAME,
            exchange_type="direct",
            durable=True,
        )
        channel.queue_declare(
            queue=DLQ_NAME,
            durable=True,
        )
        channel.queue_bind(
            queue=DLQ_NAME,
            exchange=DLX_NAME,
            routing_key=DLQ_ROUTING_KEY,
        )
        channel.queue_declare(
            queue=MAIN_QUEUE,
            durable=True,
            arguments={
                "x-dead-letter-exchange": DLX_NAME,
                "x-dead-letter-routing-key": DLQ_ROUTING_KEY,
            },
        )
    except pika.exceptions.ChannelClosedByBroker as exc:
        if exc.reply_code == 406:
            raise RuntimeError(
                "RabbitMQ returned 406 PRECONDITION_FAILED when declaring queue "
                f"'{MAIN_QUEUE}' with DLX arguments. An existing '{MAIN_QUEUE}' queue "
                "was likely created earlier without DLX settings. Delete the old queue "
                "(e.g. `python tests/db_helper.py --delete-queues`) or reset volumes "
                "with `docker compose down -v && docker compose up -d`."
            ) from exc
        raise
