from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_actor
from app.core.database import get_db
from app.core.security import Actor, generate_agent_api_key
from app.models.agent import Agent, AgentStatus
from app.models.audit_log import AuditStatus
from app.schemas.agent import (
    AgentCreateRequest,
    AgentCreateResponse,
    AgentResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/agents", tags=["agents"])


def _require_human_scope(scope: str) -> Callable[[Actor], Actor]:
    def _dependency(actor: Actor = Depends(get_current_actor)) -> Actor:
        if actor.actor_type != "human":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only human operators may manage agent identities.",
            )
        if not actor.has_scope(scope):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission scope: '{scope}'.",
            )
        return actor

    return _dependency


@router.post(
    "",
    response_model=AgentCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_agent(
    payload: AgentCreateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(_require_human_scope("agents:write")),
) -> AgentCreateResponse:
    """Create a new AI agent identity and return its API key once."""
    raw_key, key_prefix, key_hash = generate_agent_api_key()
    agent = Agent(
        name=payload.name,
        description=payload.description,
        api_key_hash=key_hash,
        api_key_prefix=key_prefix,
        scopes=payload.scopes,
        status=AgentStatus.ACTIVE.value,
        created_by_user_id=actor.id,
    )
    db.add(agent)
    db.flush()
    record_audit_log(
        db,
        actor,
        action="agent.created",
        resource_type="agent",
        resource_id=agent.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "name": agent.name,
            "api_key_prefix": key_prefix,
            "scopes": agent.scopes,
        },
    )
    db.commit()
    db.refresh(agent)

    return AgentCreateResponse(
        id=agent.id,
        name=agent.name,
        description=agent.description,
        api_key_prefix=agent.api_key_prefix,
        scopes=agent.scopes,
        status=agent.status,
        created_by_user_id=agent.created_by_user_id,
        created_at=agent.created_at,
        last_active_at=agent.last_active_at,
        api_key=raw_key,
    )


@router.get("", response_model=list[AgentResponse])
def list_agents(
    db: Session = Depends(get_db),
    _actor: Actor = Depends(_require_human_scope("agents:read")),
) -> list[Agent]:
    """List registered AI agents (exposing prefixes and scopes only)."""
    return db.query(Agent).order_by(Agent.created_at.desc()).all()


@router.post("/{agent_id}/revoke", response_model=AgentResponse)
def revoke_agent(
    agent_id: UUID,
    db: Session = Depends(get_db),
    actor: Actor = Depends(_require_human_scope("agents:write")),
) -> Agent:
    """Revoke an AI agent API key immediately and log the action."""
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_id}' not found.",
        )

    previous_status = agent.status
    agent.status = AgentStatus.REVOKED.value
    db.flush()
    record_audit_log(
        db,
        actor,
        action="agent.revoked",
        resource_type="agent",
        resource_id=agent.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "name": agent.name,
            "previous_status": previous_status,
            "new_status": agent.status,
        },
    )
    db.commit()
    db.refresh(agent)
    return agent
