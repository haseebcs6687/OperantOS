from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import Actor
from app.models.agent import Agent
from app.models.audit_log import AuditStatus
from app.models.project import Project
from app.models.task import AssigneeType, Task
from app.models.user import User
from app.schemas.task import TaskCreateRequest, TaskUpdateRequest
from app.services.approval_lock import ensure_task_not_awaiting_approval
from app.services.audit_service import record_audit_log


def _validate_assignee(
    db: Session,
    assigned_to_type: str | None,
    assigned_to_id: UUID | None,
) -> None:
    if assigned_to_id is not None and assigned_to_type is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="assigned_to_type is required when assigned_to_id is provided.",
        )
    if assigned_to_id is None:
        return

    if assigned_to_type == AssigneeType.HUMAN.value:
        if db.get(User, assigned_to_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assigned human user '{assigned_to_id}' not found.",
            )
    elif assigned_to_type == AssigneeType.AGENT.value:
        if db.get(Agent, assigned_to_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assigned agent '{assigned_to_id}' not found.",
            )


def create_task(db: Session, actor: Actor, data: TaskCreateRequest) -> Task:
    if db.get(Project, data.project_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{data.project_id}' not found.",
        )

    assignee_type = (
        data.assigned_to_type.value if data.assigned_to_type is not None else None
    )
    _validate_assignee(db, assignee_type, data.assigned_to_id)

    task = Task(
        project_id=data.project_id,
        title=data.title,
        description=data.description,
        status=data.status.value,
        priority=data.priority.value,
        assigned_to_type=assignee_type,
        assigned_to_id=data.assigned_to_id,
        metadata_json=data.metadata_json,
    )
    db.add(task)
    db.flush()
    record_audit_log(
        db,
        actor,
        action="task.created",
        resource_type="task",
        resource_id=task.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "project_id": str(task.project_id),
            "title": task.title,
            "status": task.status,
            "priority": task.priority,
            "assigned_to_type": task.assigned_to_type,
            "assigned_to_id": (
                str(task.assigned_to_id) if task.assigned_to_id else None
            ),
        },
    )
    db.commit()
    db.refresh(task)
    return task


def list_tasks(
    db: Session,
    *,
    project_id: UUID | None = None,
    task_status: str | None = None,
    assigned_to_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Task]:
    query = db.query(Task)
    if project_id is not None:
        query = query.filter(Task.project_id == project_id)
    if task_status is not None:
        query = query.filter(Task.status == task_status)
    if assigned_to_type is not None:
        query = query.filter(Task.assigned_to_type == assigned_to_type)

    return (
        query.order_by(Task.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def get_task_or_404(db: Session, task_id: UUID) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
    return task


def update_task(
    db: Session, actor: Actor, task_id: UUID, data: TaskUpdateRequest
) -> Task:
    task = get_task_or_404(db, task_id)
    ensure_task_not_awaiting_approval(db, task_id)
    updates = data.model_dump(exclude_unset=True)

    next_assignee_type = (
        updates["assigned_to_type"].value
        if "assigned_to_type" in updates and updates["assigned_to_type"] is not None
        else updates.get("assigned_to_type", task.assigned_to_type)
    )
    next_assignee_id = updates.get("assigned_to_id", task.assigned_to_id)
    _validate_assignee(db, next_assignee_type, next_assignee_id)

    changes: dict[str, Any] = {}
    for field, value in updates.items():
        serialized = value.value if hasattr(value, "value") else value
        setattr(task, field, serialized)
        changes[field] = str(serialized) if isinstance(serialized, UUID) else serialized

    db.flush()
    record_audit_log(
        db,
        actor,
        action="task.updated",
        resource_type="task",
        resource_id=task.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={"changes": changes},
    )
    db.commit()
    db.refresh(task)
    return task
