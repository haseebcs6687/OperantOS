from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.approval_request import RiskLevel
from app.schemas.approval import ApprovalRequestResponse


class WorkflowAction(BaseModel):
    """A tool call the workflow runs itself once the gate lets it through."""

    tool: str = Field(..., max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)


class WorkflowRunCreateRequest(BaseModel):
    workflow_type: str = Field(default="task_execution_with_approval", max_length=128)
    task_id: UUID | None = None
    # The server sets the minimum; a caller can raise the risk but not lower it.
    risk_level: RiskLevel | None = None
    requires_approval: bool | None = None
    action_summary: str | None = Field(default=None, max_length=500)
    input_json: dict[str, Any] = Field(default_factory=dict)
    action: WorkflowAction | None = None


class WorkflowRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workflow_type: str
    status: str
    input_json: dict[str, Any]
    state_json: dict[str, Any]
    current_step: str
    error_message: str | None
    triggered_by_type: str
    triggered_by_id: UUID
    task_id: UUID | None
    created_at: datetime
    updated_at: datetime
    approval_requests: list[ApprovalRequestResponse] = Field(default_factory=list)


class EventActorResponse(BaseModel):
    actor_type: str
    id: str | None
    name: str


class EventResponse(BaseModel):
    event_type: str
    actor: EventActorResponse
    resource_id: str | None
    payload: dict[str, Any]
    timestamp: str


class EventListResponse(BaseModel):
    events: list[EventResponse]
