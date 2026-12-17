from datetime import datetime, timezone
import json
import logging
from typing import Any
from uuid import UUID

from redis.exceptions import RedisError

from app.core.redis_client import get_redis_client
from app.core.security import Actor

logger = logging.getLogger(__name__)

EVENTS_CHANNEL = "operantos:events"
RECENT_EVENTS_KEY = "operantos:recent_events"
MAX_RECENT_EVENTS = 200


def publish_event(
    *,
    event_type: str,
    actor: Actor | None,
    resource_id: str | UUID | None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish a structured JSON event to Redis PubSub and a capped list, failing gracefully if offline."""
    event = {
        "event_type": event_type,
        "actor": (
            {
                "actor_type": actor.actor_type,
                "id": str(actor.id),
                "name": actor.name,
            }
            if actor is not None
            else {"actor_type": "system", "id": None, "name": "system"}
        ),
        "resource_id": str(resource_id) if resource_id is not None else None,
        "payload": payload if payload is not None else {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    client = None
    try:
        client = get_redis_client()
        serialized = json.dumps(event)
        client.publish(EVENTS_CHANNEL, serialized)
        client.lpush(RECENT_EVENTS_KEY, serialized)
        client.ltrim(RECENT_EVENTS_KEY, 0, MAX_RECENT_EVENTS - 1)
    except RedisError as exc:
        logger.warning(
            "Redis unavailable when publishing event '%s': %s", event_type, exc
        )
    except Exception as exc:
        logger.warning(
            "Unexpected error publishing Redis event '%s': %s", event_type, exc
        )
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass

    return event


def get_recent_events(limit: int = 50) -> list[dict[str, Any]]:
    """Fetch recent events from Redis, returning an empty list gracefully if Redis is unreachable."""
    client = None
    try:
        client = get_redis_client()
        raw_items = client.lrange(RECENT_EVENTS_KEY, 0, max(limit - 1, 0))
        events: list[dict[str, Any]] = []
        for item in raw_items:
            try:
                events.append(json.loads(item))
            except json.JSONDecodeError:
                continue
        return events
    except RedisError as exc:
        logger.warning("Redis unavailable when fetching recent events: %s", exc)
        return []
    except Exception as exc:
        logger.warning("Unexpected error fetching recent events: %s", exc)
        return []
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
