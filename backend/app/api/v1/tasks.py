from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_scope
from app.core.database import get_db
from app.core.security import Actor
from app.models.task import AssigneeType, Task, TaskStatus
from app.schemas.task import (
    TaskCreateRequest,
    TaskResponse,
    TaskUpdateRequest,
)
from app.services import task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    payload: TaskCreateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_scope("tasks:write")),
) -> Task:
    """Create a task assignable to either a human user or an AI agent."""
    return task_service.create_task(db, actor, payload)


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    project_id: UUID | None = Query(default=None),
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    assigned_to_type: AssigneeType | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("tasks:read")),
) -> list[Task]:
    """List tasks filtered by project_id, status, or assigned_to_type."""
    return task_service.list_tasks(
        db,
        project_id=project_id,
        task_status=status_filter.value if status_filter is not None else None,
        assigned_to_type=(
            assigned_to_type.value if assigned_to_type is not None else None
        ),
        limit=limit,
        offset=offset,
    )


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: UUID,
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("tasks:read")),
) -> Task:
    """Fetch a single task by ID."""
    return task_service.get_task_or_404(db, task_id)


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: UUID,
    payload: TaskUpdateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_scope("tasks:write")),
) -> Task:
    """Update a task's status, priority, assignment, or metadata."""
    return task_service.update_task(db, actor, task_id, payload)
