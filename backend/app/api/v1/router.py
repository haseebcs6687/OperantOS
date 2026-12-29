from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import get_current_actor
from app.api.v1 import (
    agents,
    approvals,
    audit_logs,
    auth,
    projects,
    tasks,
    tools,
    users,
    workflows,
)
from app.core.security import Actor

api_router = APIRouter()


@api_router.get("/whoami", tags=["auth"])
def whoami(actor: Actor = Depends(get_current_actor)) -> dict[str, Any]:
    """Return the authenticated human or agent identity."""
    data = asdict(actor)
    data["id"] = str(actor.id)
    data.pop("approval_id")
    return data


api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(agents.router)
api_router.include_router(projects.router)
api_router.include_router(tasks.router)
api_router.include_router(audit_logs.router)
api_router.include_router(tools.router)
api_router.include_router(workflows.router)
api_router.include_router(approvals.router)
