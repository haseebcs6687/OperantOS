from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_actor, require_scope
from app.core.database import get_db
from app.core.security import Actor
from app.models.workflow_run import WorkflowRun, WorkflowStatus
from app.schemas.workflow import (
    EventListResponse,
    EventResponse,
    WorkflowRunCreateRequest,
    WorkflowRunResponse,
)
from app.services.event_service import get_recent_events
from app.workflows import engine as workflow_engine

router = APIRouter(tags=["workflows"])


@router.post(
    "/workflows/runs",
    response_model=WorkflowRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def trigger_workflow_run(
    payload: WorkflowRunCreateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_scope("workflows:trigger")),
) -> WorkflowRun:
    """Start a resumable workflow run (accessible to authorized humans and agents)."""
    return workflow_engine.start_workflow(db, actor, payload)


@router.get("/workflows/runs", response_model=list[WorkflowRunResponse])
def list_workflow_runs(
    status_filter: WorkflowStatus | None = Query(default=None, alias="status"),
    workflow_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("workflows:read")),
) -> list[WorkflowRun]:
    """List workflow runs with optional status and workflow_type filters."""
    query = db.query(WorkflowRun)
    if status_filter is not None:
        query = query.filter(WorkflowRun.status == status_filter.value)
    if workflow_type is not None:
        query = query.filter(WorkflowRun.workflow_type == workflow_type)
    return (
        query.order_by(WorkflowRun.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/workflows/runs/{run_id}", response_model=WorkflowRunResponse)
def get_workflow_run(
    run_id: UUID,
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("workflows:read")),
) -> WorkflowRun:
    """Fetch a single workflow run with its persisted state and approval requests."""
    run = db.get(WorkflowRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WorkflowRun '{run_id}' not found.",
        )
    return run


@router.get("/events/recent", response_model=EventListResponse)
def list_recent_events(
    limit: int = Query(default=50, ge=1, le=200),
    _actor: Actor = Depends(get_current_actor),
) -> EventListResponse:
    """Fetch recent events from Redis (returns an empty list gracefully if Redis is offline)."""
    raw_events = get_recent_events(limit=limit)
    return EventListResponse(
        events=[EventResponse.model_validate(evt) for evt in raw_events]
    )
