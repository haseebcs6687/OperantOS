from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.agent import AgentStatus


class AgentCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    scopes: list[str] = Field(default_factory=list)


class AgentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    scopes: list[str] | None = None
    status: AgentStatus | None = None


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    api_key_prefix: str
    scopes: list[str]
    status: str
    created_by_user_id: UUID
    created_at: datetime
    last_active_at: datetime | None


class AgentCreateResponse(AgentResponse):
    """Returned once upon agent creation; includes the plaintext API key."""

    api_key: str
