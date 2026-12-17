from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import AssigneeType, TaskPriority, TaskStatus


class TaskCreateRequest(BaseModel):
    project_id: UUID
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    assigned_to_type: AssigneeType | None = None
    assigned_to_id: UUID | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assigned_to_type: AssigneeType | None = None
    assigned_to_id: UUID | None = None
    metadata_json: dict[str, Any] | None = None


class TaskFilterParams(BaseModel):
    project_id: UUID | None = None
    status: TaskStatus | None = None
    assigned_to_type: AssigneeType | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    title: str
    description: str | None
    status: str
    priority: str
    assigned_to_type: str | None
    assigned_to_id: UUID | None
    metadata_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime
