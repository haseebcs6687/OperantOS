from collections.abc import Callable
from datetime import datetime, timezone
from uuid import UUID

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    AGENT_API_KEY_PREFIX,
    Actor,
    decode_access_token,
    hash_agent_api_key,
    verify_agent_api_key,
)
from app.models.agent import Agent, AgentStatus
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)
agent_api_key_scheme = APIKeyHeader(name="X-Agent-API-Key", auto_error=False)


def get_current_actor(
    db: Session = Depends(get_db),
    bearer_credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    agent_api_key: str | None = Security(agent_api_key_scheme),
) -> Actor:
    """Authenticate either a human user (Bearer JWT) or an authorized AI agent (X-Agent-API-Key)."""
    if bearer_credentials is not None and agent_api_key is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either Authorization Bearer token or X-Agent-API-Key, not both.",
        )

    if bearer_credentials is not None:
        return _authenticate_human(db, bearer_credentials.credentials)

    if agent_api_key is not None:
        return _authenticate_agent(db, agent_api_key)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication credentials were not provided.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _authenticate_human(db: Session, token: str) -> Actor:
    try:
        payload = decode_access_token(token)
        user_id = UUID(str(payload["sub"]))
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate human credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive or unknown user account.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return Actor(
        actor_type="human",
        id=user.id,
        name=user.full_name,
        role_or_scopes=user.role,
    )


def _authenticate_agent(db: Session, raw_key: str) -> Actor:
    if not raw_key.startswith(AGENT_API_KEY_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agent API key format.",
        )

    key_hash = hash_agent_api_key(raw_key)
    agent = db.query(Agent).filter(Agent.api_key_hash == key_hash).first()
    if agent is None or not verify_agent_api_key(raw_key, agent.api_key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agent API key.",
        )

    if agent.status != AgentStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Agent is not active (status: {agent.status}).",
        )

    agent.last_active_at = datetime.now(timezone.utc)
    db.commit()

    return Actor(
        actor_type="agent",
        id=agent.id,
        name=agent.name,
        role_or_scopes=list(agent.scopes or []),
    )


def require_scope(scope: str) -> Callable[[Actor], Actor]:
    """Dependency factory enforcing that the authenticated actor holds the required scope."""

    def _check_scope(actor: Actor = Depends(get_current_actor)) -> Actor:
        if not actor.has_scope(scope):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission scope: '{scope}'.",
            )
        return actor

    return _check_scope
