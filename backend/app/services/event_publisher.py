"""Event publisher — publishes TaskEvents to Kafka via Dapr Pub/Sub HTTP API."""

import logging

import httpx

from ..config import get_settings
from ..schemas.events import TaskEvent

logger = logging.getLogger(__name__)


def publish_event(event: TaskEvent) -> None:
    """Publish a TaskEvent to the Dapr Pub/Sub topic.

    Fire-and-forget: logs success at INFO, logs failure at ERROR, never raises.

    Args:
        event: The TaskEvent to publish.
    """
    settings = get_settings()
    url = (
        f"http://localhost:{settings.dapr_http_port}"
        f"/v1.0/publish/{settings.dapr_pubsub_name}/{settings.dapr_pubsub_topic}"
    )

    try:
        response = httpx.post(
            url,
            json=event.model_dump(),
            timeout=5.0,
        )
        response.raise_for_status()
        logger.info(
            "Event published",
            extra={
                "action": "event_published",
                "event_id": event.event_id,
                "event_type": event.event_type,
                "task_id": event.task_id,
                "user_id": event.user_id,
            },
        )
    except Exception as exc:
        logger.error(
            "Event publish failed",
            extra={
                "action": "event_publish_failed",
                "event_id": event.event_id,
                "event_type": event.event_type,
                "task_id": event.task_id,
                "error": str(exc),
            },
        )
