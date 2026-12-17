from redis import Redis
from redis.exceptions import RedisError

from app.core.config import settings


def get_redis_client() -> Redis:
    """Create a Redis client configured with short timeouts for resilience."""
    return Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )


def ping_redis() -> bool:
    """Gracefully ping Redis and return connectivity status."""
    client: Redis | None = None
    try:
        client = get_redis_client()
        return bool(client.ping())
    except RedisError:
        return False
    except Exception:
        return False
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
