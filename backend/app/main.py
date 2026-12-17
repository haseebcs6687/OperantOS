from dataclasses import asdict
from typing import Any

from fastapi import Depends, FastAPI

from app.api.deps import get_current_actor
from app.core.config import settings
from app.core.database import check_db_connection
from app.core.redis_client import ping_redis
from app.core.security import Actor

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Agent-Native Business Operating System API supporting unified "
        "human and authorized AI agent identities."
    ),
)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, Any]:
    """Return API liveness and graceful connectivity status for Postgres and Redis."""
    db_ok = check_db_connection()
    redis_ok = ping_redis()
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "dependencies": {
            "database": "connected" if db_ok else "unreachable",
            "redis": "connected" if redis_ok else "unreachable",
        },
    }


@app.get(f"{settings.API_V1_PREFIX}/whoami", tags=["auth"])
def whoami(actor: Actor = Depends(get_current_actor)) -> dict[str, Any]:
    """Return the authenticated human or agent identity."""
    data = asdict(actor)
    data["id"] = str(actor.id)
    return data
