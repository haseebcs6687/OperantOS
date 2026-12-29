from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.api.deps import get_current_actor, require_scope
from app.core.database import get_db
from app.core.security import Actor
from app.models.approval_request import ApprovalRequest, ApprovalStatus
from app.models.audit_log import AuditStatus
from app.models.workflow_run import WorkflowRun
from app.schemas.approval import (
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    ApprovalRequestResponse,
)
from app.services.audit_service import record_audit_log
from app.services.event_service import publish_event
from app.workflows.engine import resume_workflow

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalRequestResponse])
def list_approvals(
    status_filter: ApprovalStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("approvals:read")),
) -> list[ApprovalRequest]:
    """List approval requests with optional status filter."""
    query = db.query(ApprovalRequest)
    if status_filter is not None:
        query = query.filter(ApprovalRequest.status == status_filter.value)
    return (
        query.order_by(ApprovalRequest.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("/{approval_id}/decide", response_model=ApprovalDecisionResponse)
def decide_approval(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
) -> ApprovalDecisionResponse:
    """Approve or reject a pending HITL request (human-only) and resume the linked workflow."""
    if actor.actor_type != "human":
        record_audit_log(
            db,
            actor,
            action="approval.decision_denied",
            resource_type="approval_request",
            resource_id=approval_id,
            status=AuditStatus.DENIED.value,
            payload_json={"reason": "Only human operators may decide approvals."},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only human operators can approve or reject approval requests.",
        )

    if not actor.has_scope("approvals:decide"):
        record_audit_log(
            db,
            actor,
            action="approval.decision_denied",
            resource_type="approval_request",
            resource_id=approval_id,
            status=AuditStatus.DENIED.value,
            payload_json={"required_scope": "approvals:decide"},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing required permission scope: 'approvals:decide'.",
        )

    approval = db.get(ApprovalRequest, approval_id)
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ApprovalRequest '{approval_id}' not found.",
        )

    if approval.status != ApprovalStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"ApprovalRequest '{approval_id}' has already been decided ({approval.status}).",
        )

    workflow_run = db.get(WorkflowRun, approval.workflow_run_id)
    if workflow_run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Linked WorkflowRun '{approval.workflow_run_id}' not found.",
        )

    # Conditional update so two simultaneous decisions cannot both run the action.
    claimed = db.execute(
        update(ApprovalRequest)
        .where(
            ApprovalRequest.id == approval.id,
            ApprovalRequest.status == ApprovalStatus.PENDING.value,
        )
        .values(
            status=payload.decision,
            decided_by_user_id=actor.id,
            decision_note=payload.decision_note,
            decided_at=datetime.now(timezone.utc),
        )
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"ApprovalRequest '{approval_id}' has already been decided.",
        )
    db.refresh(approval)

    record_audit_log(
        db,
        actor,
        action=f"approval.{payload.decision}",
        resource_type="approval_request",
        resource_id=approval.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "workflow_run_id": str(workflow_run.id),
            "decision": payload.decision,
            "decision_note": payload.decision_note,
        },
    )
    publish_event(
        event_type=f"approval.{payload.decision}",
        actor=actor,
        resource_id=approval.id,
        payload={
            "workflow_run_id": str(workflow_run.id),
            "decision": payload.decision,
            "decision_note": payload.decision_note,
        },
    )

    updated_run = resume_workflow(db, workflow_run, approval, actor)
    db.refresh(approval)

    return ApprovalDecisionResponse(
        id=approval.id,
        workflow_run_id=approval.workflow_run_id,
        requested_by_type=approval.requested_by_type,
        requested_by_id=approval.requested_by_id,
        action_summary=approval.action_summary,
        risk_level=approval.risk_level,
        payload_json=approval.payload_json,
        status=approval.status,
        decided_by_user_id=approval.decided_by_user_id,
        decision_note=approval.decision_note,
        created_at=approval.created_at,
        decided_at=approval.decided_at,
        workflow_run_status=updated_run.status,
    )
