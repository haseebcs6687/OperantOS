from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_scope
from app.core.database import get_db
from app.core.security import Actor
from app.models.audit_log import AuditActorType, AuditStatus
from app.schemas.audit_log import AuditLogListResponse, AuditLogResponse
from app.services.audit_service import list_audit_logs

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
def get_audit_logs(
    actor_type: AuditActorType | None = Query(default=None),
    actor_id: UUID | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    status_filter: AuditStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("audit:read")),
) -> AuditLogListResponse:
    """Query immutable audit log entries with filters and pagination."""
    items, total = list_audit_logs(
        db,
        actor_type=actor_type.value if actor_type is not None else None,
        actor_id=actor_id,
        resource_type=resource_type,
        action=action,
        status=status_filter.value if status_filter is not None else None,
        limit=limit,
        offset=offset,
    )
    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
