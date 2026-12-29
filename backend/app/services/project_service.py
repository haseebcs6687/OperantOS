from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import Actor
from app.models.agent import Agent
from app.models.audit_log import AuditStatus
from app.models.project import Project
from app.schemas.project import ProjectCreateRequest, ProjectUpdateRequest
from app.services.audit_service import record_audit_log


def _resolve_owner_user_id(db: Session, actor: Actor) -> UUID:
    if actor.actor_type == "human":
        return actor.id
    agent = db.get(Agent, actor.id)
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authenticated agent record not found.",
        )
    return agent.created_by_user_id


def create_project(
    db: Session, actor: Actor, data: ProjectCreateRequest
) -> Project:
    owner_id = _resolve_owner_user_id(db, actor)
    project = Project(
        name=data.name,
        description=data.description,
        status=data.status.value,
        owner_id=owner_id,
    )
    db.add(project)
    db.flush()
    record_audit_log(
        db,
        actor,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={"name": project.name, "status": project.status},
    )
    db.commit()
    db.refresh(project)
    return project


def list_projects(
    db: Session,
    *,
    project_status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Project]:
    query = db.query(Project)
    if project_status is not None:
        query = query.filter(Project.status == project_status)
    return (
        query.order_by(Project.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def get_project_or_404(db: Session, project_id: UUID) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' not found.",
        )
    return project


def update_project(
    db: Session, actor: Actor, project_id: UUID, data: ProjectUpdateRequest
) -> Project:
    project = get_project_or_404(db, project_id)
    updates = data.model_dump(exclude_unset=True)

    new_status = updates.get("status")
    if (
        actor.actor_type == "agent"
        and actor.approval_id is None
        and new_status is not None
        and new_status.value != project.status
    ):
        record_audit_log(
            db,
            actor,
            action="project.status_change_denied",
            resource_type="project",
            resource_id=project.id,
            status=AuditStatus.DENIED.value,
            payload_json={"requested_status": new_status.value},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Changing a project's status needs human approval. Start a workflow "
                "with action 'set_project_status'."
            ),
        )

    changes: dict[str, str | None] = {}

    for field, value in updates.items():
        serialized = value.value if hasattr(value, "value") else value
        setattr(project, field, serialized)
        changes[field] = serialized

    db.flush()
    record_audit_log(
        db,
        actor,
        action="project.updated",
        resource_type="project",
        resource_id=project.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "changes": changes,
            **({"approval_id": str(actor.approval_id)} if actor.approval_id else {}),
        },
    )
    db.commit()
    db.refresh(project)
    return project
