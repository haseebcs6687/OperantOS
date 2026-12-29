from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.security import Actor
from app.models.approval_request import ApprovalRequest, ApprovalStatus, RiskLevel
from app.models.audit_log import AuditActorType, AuditStatus
from app.models.project import ProjectStatus
from app.models.task import TaskStatus
from app.models.workflow_run import WorkflowRun
from app.schemas.approval import ApprovalRequestResponse
from app.schemas.audit_log import AuditLogListResponse, AuditLogResponse
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.schemas.task import (
    TaskCreateRequest,
    TaskFilterParams,
    TaskResponse,
    TaskUpdateRequest,
)
from app.schemas.tool import ToolDefinitionResponse, ToolExecuteResponse
from app.schemas.workflow import WorkflowRunCreateRequest, WorkflowRunResponse
from app.services import audit_service, project_service, task_service
from app.workflows import engine as workflow_engine


class ListProjectsInput(BaseModel):
    status: ProjectStatus | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class UpdateTaskStatusInput(BaseModel):
    task_id: UUID
    status: TaskStatus
    metadata_json: dict[str, Any] | None = None


class GetAuditLogsInput(BaseModel):
    actor_type: AuditActorType | None = None
    actor_id: UUID | None = None
    resource_type: str | None = None
    action: str | None = None
    status: AuditStatus | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class ListApprovalsInput(BaseModel):
    status: ApprovalStatus | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class SetProjectStatusInput(BaseModel):
    project_id: UUID
    status: ProjectStatus


class GetWorkflowRunInput(BaseModel):
    run_id: UUID


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    required_scope: str
    http_method: str
    endpoint: str
    input_model: type[BaseModel]
    handler: Callable[[Session, Actor, Any], Any]
    # Above LOW, an agent cannot call the tool directly; it must go through approval.
    risk: RiskLevel = RiskLevel.LOW
    # Whether a workflow may run this tool as its action.
    workflow_action: bool = False
    # Server-written sentence shown to the approver.
    describe: Callable[[Session, Any], str] | None = None

    def to_response(self, actor: Actor) -> ToolDefinitionResponse:
        return ToolDefinitionResponse(
            name=self.name,
            description=self.description,
            required_scope=self.required_scope,
            risk_level=self.risk.value,
            http_method=self.http_method,
            endpoint=self.endpoint,
            input_schema=self.input_model.model_json_schema(),
            authorized=actor.has_scope(self.required_scope),
        )


def _handle_list_projects(
    db: Session, _actor: Actor, args: ListProjectsInput
) -> list[dict[str, Any]]:
    projects = project_service.list_projects(
        db,
        project_status=args.status.value if args.status is not None else None,
        limit=args.limit,
        offset=args.offset,
    )
    return [
        ProjectResponse.model_validate(project).model_dump(mode="json")
        for project in projects
    ]


def _handle_create_project(
    db: Session, actor: Actor, args: ProjectCreateRequest
) -> dict[str, Any]:
    project = project_service.create_project(db, actor, args)
    return ProjectResponse.model_validate(project).model_dump(mode="json")


def _handle_list_tasks(
    db: Session, _actor: Actor, args: TaskFilterParams
) -> list[dict[str, Any]]:
    tasks = task_service.list_tasks(
        db,
        project_id=args.project_id,
        task_status=args.status.value if args.status is not None else None,
        assigned_to_type=(
            args.assigned_to_type.value
            if args.assigned_to_type is not None
            else None
        ),
        limit=args.limit,
        offset=args.offset,
    )
    return [
        TaskResponse.model_validate(task).model_dump(mode="json")
        for task in tasks
    ]


def _handle_create_task(
    db: Session, actor: Actor, args: TaskCreateRequest
) -> dict[str, Any]:
    task = task_service.create_task(db, actor, args)
    return TaskResponse.model_validate(task).model_dump(mode="json")


def _handle_update_task_status(
    db: Session, actor: Actor, args: UpdateTaskStatusInput
) -> dict[str, Any]:
    update_payload = TaskUpdateRequest(
        status=args.status,
        **(
            {"metadata_json": args.metadata_json}
            if args.metadata_json is not None
            else {}
        ),
    )
    task = task_service.update_task(db, actor, args.task_id, update_payload)
    return TaskResponse.model_validate(task).model_dump(mode="json")


def _handle_get_audit_logs(
    db: Session, _actor: Actor, args: GetAuditLogsInput
) -> dict[str, Any]:
    items, total = audit_service.list_audit_logs(
        db,
        actor_type=(
            args.actor_type.value if args.actor_type is not None else None
        ),
        actor_id=args.actor_id,
        resource_type=args.resource_type,
        action=args.action,
        status=args.status.value if args.status is not None else None,
        limit=args.limit,
        offset=args.offset,
    )
    response = AuditLogListResponse(
        items=[AuditLogResponse.model_validate(item) for item in items],
        total=total,
        limit=args.limit,
        offset=args.offset,
    )
    return response.model_dump(mode="json")


def _handle_trigger_workflow(
    db: Session, actor: Actor, args: WorkflowRunCreateRequest
) -> dict[str, Any]:
    run = workflow_engine.start_workflow(db, actor, args)
    return WorkflowRunResponse.model_validate(run).model_dump(mode="json")


def _handle_list_approvals(
    db: Session, _actor: Actor, args: ListApprovalsInput
) -> list[dict[str, Any]]:
    query = db.query(ApprovalRequest)
    if args.status is not None:
        query = query.filter(ApprovalRequest.status == args.status.value)
    approvals = (
        query.order_by(ApprovalRequest.created_at.desc())
        .offset(args.offset)
        .limit(args.limit)
        .all()
    )
    return [
        ApprovalRequestResponse.model_validate(item).model_dump(mode="json")
        for item in approvals
    ]


def _handle_set_project_status(
    db: Session, actor: Actor, args: SetProjectStatusInput
) -> dict[str, Any]:
    project = project_service.update_project(
        db, actor, args.project_id, ProjectUpdateRequest(status=args.status)
    )
    return ProjectResponse.model_validate(project).model_dump(mode="json")


def _describe_set_project_status(db: Session, args: SetProjectStatusInput) -> str:
    project = project_service.get_project_or_404(db, args.project_id)
    return f"Set project '{project.name}' from {project.status} to {args.status.value}"


def _handle_get_workflow_run(
    db: Session, _actor: Actor, args: GetWorkflowRunInput
) -> dict[str, Any]:
    run = db.get(WorkflowRun, args.run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WorkflowRun '{args.run_id}' not found.",
        )
    return WorkflowRunResponse.model_validate(run).model_dump(mode="json")


TOOL_REGISTRY: dict[str, ToolDefinition] = {
    "list_projects": ToolDefinition(
        name="list_projects",
        description="List business projects with optional status filter and pagination.",
        required_scope="projects:read",
        http_method="GET",
        endpoint="/api/v1/projects",
        input_model=ListProjectsInput,
        handler=_handle_list_projects,
    ),
    "create_project": ToolDefinition(
        name="create_project",
        description="Create a new business project.",
        required_scope="projects:write",
        http_method="POST",
        endpoint="/api/v1/projects",
        input_model=ProjectCreateRequest,
        handler=_handle_create_project,
        workflow_action=True,
    ),
    "list_tasks": ToolDefinition(
        name="list_tasks",
        description="List tasks optionally filtered by project_id, status, or assigned_to_type.",
        required_scope="tasks:read",
        http_method="GET",
        endpoint="/api/v1/tasks",
        input_model=TaskFilterParams,
        handler=_handle_list_tasks,
    ),
    "create_task": ToolDefinition(
        name="create_task",
        description="Create a new task under a project and optionally assign it to a human or agent.",
        required_scope="tasks:write",
        http_method="POST",
        endpoint="/api/v1/tasks",
        input_model=TaskCreateRequest,
        handler=_handle_create_task,
        workflow_action=True,
    ),
    "update_task_status": ToolDefinition(
        name="update_task_status",
        description="Update an existing task's execution status and optional metadata.",
        required_scope="tasks:write",
        http_method="PATCH",
        endpoint="/api/v1/tasks/{task_id}",
        input_model=UpdateTaskStatusInput,
        handler=_handle_update_task_status,
        workflow_action=True,
    ),
    "get_audit_logs": ToolDefinition(
        name="get_audit_logs",
        description="Query the immutable audit trail with optional actor, resource, action, and status filters.",
        required_scope="audit:read",
        http_method="GET",
        endpoint="/api/v1/audit-logs",
        input_model=GetAuditLogsInput,
        handler=_handle_get_audit_logs,
    ),
    "trigger_workflow": ToolDefinition(
        name="trigger_workflow",
        description=(
            "Start a workflow run. Put the change you want in 'action' "
            "({tool, arguments}); it runs immediately if low risk, otherwise only after "
            "a human approves it."
        ),
        required_scope="workflows:trigger",
        http_method="POST",
        endpoint="/api/v1/workflows/runs",
        input_model=WorkflowRunCreateRequest,
        handler=_handle_trigger_workflow,
    ),
    "set_project_status": ToolDefinition(
        name="set_project_status",
        description=(
            "Pause, archive or reactivate a project. High risk: agents must request it "
            "through trigger_workflow with this tool as the action."
        ),
        required_scope="projects:write",
        http_method="PATCH",
        endpoint="/api/v1/projects/{project_id}",
        input_model=SetProjectStatusInput,
        handler=_handle_set_project_status,
        risk=RiskLevel.HIGH,
        workflow_action=True,
        describe=_describe_set_project_status,
    ),
    "get_workflow_run": ToolDefinition(
        name="get_workflow_run",
        description="Read one workflow run, to see whether a human has approved or rejected it.",
        required_scope="workflows:read",
        http_method="GET",
        endpoint="/api/v1/workflows/runs/{run_id}",
        input_model=GetWorkflowRunInput,
        handler=_handle_get_workflow_run,
    ),
    "list_approvals": ToolDefinition(
        name="list_approvals",
        description="List human-in-the-loop approval requests with optional status filter.",
        required_scope="approvals:read",
        http_method="GET",
        endpoint="/api/v1/approvals",
        input_model=ListApprovalsInput,
        handler=_handle_list_approvals,
    ),
}


def list_tools_for_actor(
    actor: Actor, *, only_authorized: bool = False
) -> list[ToolDefinitionResponse]:
    tools = [tool.to_response(actor) for tool in TOOL_REGISTRY.values()]
    if only_authorized:
        return [tool for tool in tools if tool.authorized]
    return tools


def execute_tool(
    db: Session,
    actor: Actor,
    tool_name: str,
    arguments: dict[str, Any],
) -> ToolExecuteResponse:
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tool '{tool_name}' is not registered.",
        )

    if not actor.has_scope(tool.required_scope):
        audit_service.record_audit_log(
            db,
            actor,
            action="tool.executed",
            resource_type="tool",
            resource_id=tool_name,
            status=AuditStatus.DENIED.value,
            payload_json={"required_scope": tool.required_scope},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing required permission scope: '{tool.required_scope}'.",
        )

    if actor.actor_type == "agent" and tool.risk != RiskLevel.LOW:
        audit_service.record_audit_log(
            db,
            actor,
            action="tool.executed",
            resource_type="tool",
            resource_id=tool_name,
            status=AuditStatus.DENIED.value,
            payload_json={"reason": "approval_required", "risk_level": tool.risk.value},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"'{tool_name}' needs human approval. Call trigger_workflow with "
                f"action={{'tool': '{tool_name}', 'arguments': ...}}."
            ),
        )

    try:
        validated_args = tool.input_model.model_validate(arguments)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(include_context=False, include_url=False),
        ) from exc

    try:
        result = tool.handler(db, actor, validated_args)
    except HTTPException as exc:
        audit_service.record_audit_log(
            db,
            actor,
            action="tool.executed",
            resource_type="tool",
            resource_id=tool_name,
            status=AuditStatus.FAILED.value,
            payload_json={
                "arguments": validated_args.model_dump(mode="json"),
                "error": exc.detail,
            },
            commit=True,
        )
        raise

    audit_service.record_audit_log(
        db,
        actor,
        action="tool.executed",
        resource_type="tool",
        resource_id=tool_name,
        status=AuditStatus.SUCCESS.value,
        payload_json={"arguments": validated_args.model_dump(mode="json")},
        commit=True,
    )
    return ToolExecuteResponse(
        tool_name=tool_name,
        status=AuditStatus.SUCCESS.value,
        result=result,
    )
