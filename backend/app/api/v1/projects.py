from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_scope
from app.core.database import get_db
from app.core.security import Actor
from app.models.project import Project, ProjectStatus
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: ProjectCreateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_scope("projects:write")),
) -> Project:
    """Create a new business project (accessible to authorized humans and agents)."""
    return project_service.create_project(db, actor, payload)


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    status_filter: ProjectStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("projects:read")),
) -> list[Project]:
    """List projects with optional status filter and pagination."""
    return project_service.list_projects(
        db,
        project_status=status_filter.value if status_filter is not None else None,
        limit=limit,
        offset=offset,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    db: Session = Depends(get_db),
    _actor: Actor = Depends(require_scope("projects:read")),
) -> Project:
    """Fetch a single project by ID."""
    return project_service.get_project_or_404(db, project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    payload: ProjectUpdateRequest,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_scope("projects:write")),
) -> Project:
    """Update a project's metadata or status."""
    return project_service.update_project(db, actor, project_id, payload)
