from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.security import Actor
from app.models.audit_log import AuditActorType, AuditLog, AuditStatus


def record_audit_log(
    db: Session,
    actor: Actor | None,
    action: str,
    resource_type: str,
    resource_id: str | UUID | None = None,
    status: str = AuditStatus.SUCCESS.value,
    payload_json: dict[str, Any] | None = None,
    *,
    actor_type: str | None = None,
    actor_id: UUID | None = None,
    actor_name: str | None = None,
    commit: bool = False,
) -> AuditLog:
    """Append an immutable AuditLog entry for any human, agent, or system action."""
    resolved_actor_type = (
        actor.actor_type if actor is not None else (actor_type or AuditActorType.SYSTEM.value)
    )
    resolved_actor_id = actor.id if actor is not None else actor_id
    resolved_actor_name = (
        actor.name if actor is not None else (actor_name or "system")
    )

    entry = AuditLog(
        actor_type=resolved_actor_type,
        actor_id=resolved_actor_id,
        actor_name=resolved_actor_name,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        status=status,
        payload_json=payload_json if payload_json is not None else {},
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    else:
        db.flush()
    return entry


def list_audit_logs(
    db: Session,
    *,
    actor_type: str | None = None,
    actor_id: UUID | None = None,
    resource_type: str | None = None,
    action: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[AuditLog], int]:
    """Query immutable audit log entries with optional filters and pagination."""
    query = db.query(AuditLog)
    if actor_type is not None:
        query = query.filter(AuditLog.actor_type == actor_type)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    if resource_type is not None:
        query = query.filter(AuditLog.resource_type == resource_type)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    if status is not None:
        query = query.filter(AuditLog.status == status)

    total = query.count()
    items = (
        query.order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return items, total
