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



def declare_topology(channel) -> None:
    channel.queue_declare(queue='fee.create', durable=True)
