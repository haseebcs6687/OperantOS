from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ApprovalRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workflow_run_id: UUID
    requested_by_type: str
    requested_by_id: UUID | None
    action_summary: str
    risk_level: str
    payload_json: dict[str, Any]
    status: str
    decided_by_user_id: UUID | None
    decision_note: str | None
    created_at: datetime
    decided_at: datetime | None


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    decision_note: str | None = None


class ApprovalDecisionResponse(ApprovalRequestResponse):
    workflow_run_status: str
