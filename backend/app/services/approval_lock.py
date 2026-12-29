from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.approval_request import ApprovalRequest, ApprovalStatus
from app.models.workflow_run import WorkflowRun


def ensure_task_not_awaiting_approval(db: Session, task_id: UUID) -> None:
    """Refuse to touch a task while a human decision about it is pending."""
    pending = (
        db.query(ApprovalRequest.id)
        .join(WorkflowRun, ApprovalRequest.workflow_run_id == WorkflowRun.id)
        .filter(
            WorkflowRun.task_id == task_id,
            ApprovalRequest.status == ApprovalStatus.PENDING.value,
        )
        .first()
    )
    if pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Task '{task_id}' is waiting for a human approval decision and cannot be changed.",
        )
