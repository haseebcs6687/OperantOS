"""Idempotent demo data seeder for OperantOS.

Run from `backend/`:
    python -m app.scripts.seed_demo
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import (
    Actor,
    generate_agent_api_key,
    hash_password,
)
from app.models import (
    Agent,
    AgentStatus,
    AssigneeType,
    AuditActorType,
    AuditStatus,
    Project,
    RiskLevel,
    Task,
    TaskPriority,
    TaskStatus,
    User,
    UserRole,
    WorkflowRun,
)
from app.schemas.project import ProjectCreateRequest
from app.schemas.task import TaskCreateRequest
from app.schemas.workflow import WorkflowAction, WorkflowRunCreateRequest
from app.services import project_service, task_service
from app.services.audit_service import record_audit_log
from app.workflows.engine import start_workflow

DEMO_ADMIN_EMAIL = "admin@operantos.ai"
DEMO_ADMIN_PASSWORD = "OperantOS!2026"
DEMO_AGENT_NAME = "OpsCopilot-Alpha"
DEMO_AGENT_SCOPES = [
    "projects:read",
    "projects:write",
    "tasks:read",
    "tasks:write",
    "workflows:trigger",
    "workflows:read",
    "approvals:read",
]


@dataclass
class SeedSummary:
    admin_id: UUID
    agent_id: UUID
    agent_api_key: str | None
    projects_created: int
    tasks_created: int
    workflows_triggered: int


def _get_or_create_admin(db: Session) -> User:
    admin = db.query(User).filter(User.email == DEMO_ADMIN_EMAIL).first()
    if admin is not None:
        return admin

    admin = User(
        email=DEMO_ADMIN_EMAIL,
        full_name="OperantOS Admin",
        hashed_password=hash_password(DEMO_ADMIN_PASSWORD),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    db.add(admin)
    db.flush()
    record_audit_log(
        db,
        actor=None,
        action="user.registered",
        resource_type="user",
        resource_id=admin.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={"email": admin.email, "role": admin.role, "seeded": True},
        actor_type=AuditActorType.HUMAN.value,
        actor_id=admin.id,
        actor_name=admin.full_name,
    )
    db.commit()
    db.refresh(admin)
    return admin


def _get_or_create_agent(
    db: Session, human_actor: Actor
) -> tuple[Agent, str | None]:
    agent = db.query(Agent).filter(Agent.name == DEMO_AGENT_NAME).first()
    if agent is not None:
        return agent, None

    raw_key, key_prefix, key_hash = generate_agent_api_key()
    agent = Agent(
        name=DEMO_AGENT_NAME,
        description=(
            "Autonomous operations copilot authorized for project planning, "
            "task orchestration, and gated workflow execution."
        ),
        api_key_hash=key_hash,
        api_key_prefix=key_prefix,
        scopes=DEMO_AGENT_SCOPES,
        status=AgentStatus.ACTIVE.value,
        created_by_user_id=human_actor.id,
    )
    db.add(agent)
    db.flush()
    record_audit_log(
        db,
        human_actor,
        action="agent.created",
        resource_type="agent",
        resource_id=agent.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "name": agent.name,
            "api_key_prefix": key_prefix,
            "scopes": agent.scopes,
            "seeded": True,
        },
    )
    db.commit()
    db.refresh(agent)
    return agent, raw_key


def _get_or_create_project(
    db: Session, actor: Actor, name: str, description: str
) -> tuple[Project, bool]:
    existing = db.query(Project).filter(Project.name == name).first()
    if existing is not None:
        return existing, False
    created = project_service.create_project(
        db,
        actor,
        ProjectCreateRequest(name=name, description=description),
    )
    return created, True


def _get_or_create_task(
    db: Session,
    actor: Actor,
    *,
    project_id: UUID,
    title: str,
    description: str,
    status: TaskStatus,
    priority: TaskPriority,
    assigned_to_type: AssigneeType,
    assigned_to_id: UUID,
    metadata_json: dict,
) -> tuple[Task, bool]:
    existing = (
        db.query(Task)
        .filter(Task.project_id == project_id, Task.title == title)
        .first()
    )
    if existing is not None:
        return existing, False

    created = task_service.create_task(
        db,
        actor,
        TaskCreateRequest(
            project_id=project_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            assigned_to_type=assigned_to_type,
            assigned_to_id=assigned_to_id,
            metadata_json=metadata_json,
        ),
    )
    return created, True


def seed_demo(db: Session) -> SeedSummary:
    """Populate realistic OperantOS demo data idempotently."""
    admin = _get_or_create_admin(db)
    human_actor = Actor(
        actor_type="human",
        id=admin.id,
        name=admin.full_name,
        role_or_scopes=admin.role,
    )

    agent, raw_agent_key = _get_or_create_agent(db, human_actor)
    agent_actor = Actor(
        actor_type="agent",
        id=agent.id,
        name=agent.name,
        role_or_scopes=list(agent.scopes or []),
    )

    projects_created = 0
    infra_proj, infra_new = _get_or_create_project(
        db,
        human_actor,
        name="Q4 Infrastructure Migration",
        description="Zero-downtime PostgreSQL 16 cutover, IAM hardening, and failover validation.",
    )
    projects_created += int(infra_new)

    support_proj, support_new = _get_or_create_project(
        db,
        human_actor,
        name="AI Customer Support Rollout",
        description="Agent-assisted ticket triage, SLA escalation workflows, and quality audits.",
    )
    projects_created += int(support_new)

    tasks_created = 0
    _, t1_new = _get_or_create_task(
        db,
        human_actor,
        project_id=infra_proj.id,
        title="Audit production IAM policies",
        description="Verify least-privilege service roles prior to database cutover.",
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.HIGH,
        assigned_to_type=AssigneeType.HUMAN,
        assigned_to_id=admin.id,
        metadata_json={"environment": "production", "owner": "secops"},
    )
    tasks_created += int(t1_new)

    failover_task, t2_new = _get_or_create_task(
        db,
        agent_actor,
        project_id=infra_proj.id,
        title="Promote blue-green PostgreSQL failover cluster",
        description="Automated traffic shift to PostgreSQL 16 primary replica; gated by human approval.",
        status=TaskStatus.TODO,
        priority=TaskPriority.URGENT,
        assigned_to_type=AssigneeType.AGENT,
        assigned_to_id=agent.id,
        metadata_json={"target_cluster": "pg16-prod-east", "change_window": "Q4"},
    )
    tasks_created += int(t2_new)

    _, t3_new = _get_or_create_task(
        db,
        human_actor,
        project_id=support_proj.id,
        title="Finalize tier-2 escalation SLA matrix",
        description="Define response thresholds for billing and enterprise incidents.",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.MEDIUM,
        assigned_to_type=AssigneeType.HUMAN,
        assigned_to_id=admin.id,
        metadata_json={"sla_tier": "enterprise"},
    )
    tasks_created += int(t3_new)

    triage_task, t4_new = _get_or_create_task(
        db,
        agent_actor,
        project_id=support_proj.id,
        title="Run automated support triage benchmark",
        description="Low-risk evaluation of routing accuracy across 250 historical tickets.",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
        assigned_to_type=AssigneeType.AGENT,
        assigned_to_id=agent.id,
        metadata_json={"sample_size": 250},
    )
    tasks_created += int(t4_new)

    _, t5_new = _get_or_create_task(
        db,
        agent_actor,
        project_id=infra_proj.id,
        title="Configure webhook dead-letter replay queue",
        description="Ensure failed event deliveries are retained for manual inspection.",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        assigned_to_type=AssigneeType.AGENT,
        assigned_to_id=agent.id,
        metadata_json={"queue": "operantos:dlq"},
    )
    tasks_created += int(t5_new)

    workflows_triggered = 0
    existing_high_run = (
        db.query(WorkflowRun)
        .filter(WorkflowRun.task_id == failover_task.id)
        .first()
    )
    if existing_high_run is None:
        start_workflow(
            db,
            agent_actor,
            WorkflowRunCreateRequest(
                workflow_type="task_execution_with_approval",
                task_id=failover_task.id,
                risk_level=RiskLevel.HIGH,
                action_summary=(
                    "Cut over production database traffic to PostgreSQL 16 failover cluster"
                ),
                input_json={
                    "source_cluster": "pg15-prod",
                    "target_cluster": "pg16-prod-east",
                    "rollback_ready": True,
                },
            ),
        )
        workflows_triggered += 1

    existing_low_run = (
        db.query(WorkflowRun)
        .filter(WorkflowRun.task_id == triage_task.id)
        .first()
    )
    if existing_low_run is None:
        # A low-risk action: the gate lets it through without a human.
        start_workflow(
            db,
            agent_actor,
            WorkflowRunCreateRequest(
                workflow_type="task_execution_with_approval",
                task_id=triage_task.id,
                action=WorkflowAction(
                    tool="update_task_status",
                    arguments={"task_id": str(triage_task.id), "status": "in_progress"},
                ),
                action_summary="Start the support triage benchmark",
                input_json={"dataset": "support_tickets_sample_250"},
            ),
        )
        workflows_triggered += 1

    existing_status_run = (
        db.query(WorkflowRun)
        .filter(WorkflowRun.workflow_type == "project_launch_review")
        .first()
    )
    if existing_status_run is None:
        # A high-risk action: nothing changes until a human approves it.
        start_workflow(
            db,
            agent_actor,
            WorkflowRunCreateRequest(
                workflow_type="project_launch_review",
                action=WorkflowAction(
                    tool="set_project_status",
                    arguments={"project_id": str(support_proj.id), "status": "paused"},
                ),
                action_summary="Pause the rollout until the SLA matrix is signed off",
            ),
        )
        workflows_triggered += 1

    return SeedSummary(
        admin_id=admin.id,
        agent_id=agent.id,
        agent_api_key=raw_agent_key,
        projects_created=projects_created,
        tasks_created=tasks_created,
        workflows_triggered=workflows_triggered,
    )


def main() -> None:
    db = SessionLocal()
    try:
        summary = seed_demo(db)
        print("=== OperantOS Demo Seed Complete ===")
        print(f"Admin login : {DEMO_ADMIN_EMAIL} / {DEMO_ADMIN_PASSWORD}")
        print(f"Agent name  : {DEMO_AGENT_NAME} (id={summary.agent_id})")
        if summary.agent_api_key:
            print(f"Agent key   : {summary.agent_api_key}  <-- save now (shown once)")
        else:
            print("Agent key   : already exists (plaintext key not re-issued)")
        print(
            f"Created     : {summary.projects_created} projects, "
            f"{summary.tasks_created} tasks, {summary.workflows_triggered} workflows"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
