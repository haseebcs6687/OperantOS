from typing import Any, TypedDict
from uuid import UUID

from fastapi import HTTPException, status
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.core.security import Actor
from app.models.approval_request import (
    ApprovalRequest,
    ApprovalStatus,
    RiskLevel,
)
from app.models.audit_log import AuditStatus
from app.models.task import Task, TaskStatus
from app.models.workflow_run import WorkflowRun, WorkflowStatus
from app.schemas.workflow import WorkflowRunCreateRequest
from app.services.audit_service import record_audit_log
from app.services.event_service import publish_event

SUPPORTED_WORKFLOW_TYPES = {
    "task_execution_with_approval",
    "project_launch_review",
}


class WorkflowGraphState(TypedDict):
    workflow_run_id: str
    workflow_type: str
    task_id: str | None
    risk_level: str
    requires_approval: bool
    action_summary: str
    execution_plan: list[str]
    approval_status: str | None
    approval_request_id: str | None
    decision_note: str | None
    completed_steps: list[str]
    result: dict[str, Any]
    current_step: str
    status: str
    error_message: str | None


def _build_start_graph(
    db: Session, workflow_run: WorkflowRun, actor: Actor
):
    """Build the LangGraph StateGraph for starting a resumable workflow run."""

    def validate_input(state: WorkflowGraphState) -> dict[str, Any]:
        task_id = state.get("task_id")
        if task_id is not None:
            task = db.get(Task, UUID(task_id))
            if task is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Task '{task_id}' not found.",
                )

        workflow_run.status = WorkflowStatus.RUNNING.value
        workflow_run.current_step = "validate_input"
        completed = [*state.get("completed_steps", []), "validate_input"]
        return {
            "status": WorkflowStatus.RUNNING.value,
            "current_step": "validate_input",
            "completed_steps": completed,
        }

    def prepare_execution(state: WorkflowGraphState) -> dict[str, Any]:
        task_id = state.get("task_id")
        if task_id is not None:
            task = db.get(Task, UUID(task_id))
            if task is not None:
                task.status = TaskStatus.IN_PROGRESS.value

        plan = [
            "validate_task_context",
            f"evaluate_risk_policy:{state['risk_level']}",
            "execute_target_action",
        ]
        workflow_run.current_step = "prepare_execution"
        completed = [*state.get("completed_steps", []), "prepare_execution"]
        return {
            "execution_plan": plan,
            "current_step": "prepare_execution",
            "completed_steps": completed,
        }

    def approval_gate(state: WorkflowGraphState) -> dict[str, Any]:
        needs_approval = state["requires_approval"] or state["risk_level"] in (
            RiskLevel.MEDIUM.value,
            RiskLevel.HIGH.value,
        )
        completed = [*state.get("completed_steps", []), "approval_gate"]

        if not needs_approval:
            return {
                "approval_status": "auto_approved",
                "current_step": "approval_gate",
                "completed_steps": completed,
            }

        approval = ApprovalRequest(
            workflow_run_id=workflow_run.id,
            requested_by_type=actor.actor_type,
            requested_by_id=actor.id,
            action_summary=state["action_summary"],
            risk_level=state["risk_level"],
            payload_json={
                "workflow_type": state["workflow_type"],
                "task_id": state["task_id"],
                "execution_plan": state["execution_plan"],
                "input_json": workflow_run.input_json,
            },
            status=ApprovalStatus.PENDING.value,
        )
        db.add(approval)
        db.flush()

        task_id = state.get("task_id")
        if task_id is not None:
            task = db.get(Task, UUID(task_id))
            if task is not None:
                task.status = TaskStatus.AWAITING_APPROVAL.value

        workflow_run.status = WorkflowStatus.AWAITING_APPROVAL.value
        workflow_run.current_step = "approval_gate"

        record_audit_log(
            db,
            actor,
            action="approval.requested",
            resource_type="approval_request",
            resource_id=approval.id,
            status=AuditStatus.SUCCESS.value,
            payload_json={
                "workflow_run_id": str(workflow_run.id),
                "risk_level": state["risk_level"],
                "action_summary": state["action_summary"],
            },
        )
        publish_event(
            event_type="approval.requested",
            actor=actor,
            resource_id=approval.id,
            payload={
                "workflow_run_id": str(workflow_run.id),
                "task_id": state["task_id"],
                "risk_level": state["risk_level"],
                "action_summary": state["action_summary"],
            },
        )

        return {
            "approval_status": ApprovalStatus.PENDING.value,
            "approval_request_id": str(approval.id),
            "status": WorkflowStatus.AWAITING_APPROVAL.value,
            "current_step": "approval_gate",
            "completed_steps": completed,
        }

    def execute_action(state: WorkflowGraphState) -> dict[str, Any]:
        return _run_execute_action_node(db, workflow_run, actor, state)

    def _route_after_gate(state: WorkflowGraphState) -> str:
        if state.get("approval_status") == ApprovalStatus.PENDING.value:
            return END
        return "execute_action"

    builder = StateGraph(WorkflowGraphState)
    builder.add_node("validate_input", validate_input)
    builder.add_node("prepare_execution", prepare_execution)
    builder.add_node("approval_gate", approval_gate)
    builder.add_node("execute_action", execute_action)

    builder.add_edge(START, "validate_input")
    builder.add_edge("validate_input", "prepare_execution")
    builder.add_edge("prepare_execution", "approval_gate")
    builder.add_conditional_edges(
        "approval_gate",
        _route_after_gate,
        {END: END, "execute_action": "execute_action"},
    )
    builder.add_edge("execute_action", END)
    return builder.compile()


def _build_resume_graph(
    db: Session, workflow_run: WorkflowRun, actor: Actor
):
    """Build the LangGraph StateGraph for resuming a paused workflow after human decision."""

    def execute_action(state: WorkflowGraphState) -> dict[str, Any]:
        return _run_execute_action_node(db, workflow_run, actor, state)

    def handle_rejection(state: WorkflowGraphState) -> dict[str, Any]:
        return _run_rejection_node(db, workflow_run, actor, state)

    def _route_decision(state: WorkflowGraphState) -> str:
        if state.get("approval_status") == ApprovalStatus.APPROVED.value:
            return "execute_action"
        return "handle_rejection"

    builder = StateGraph(WorkflowGraphState)
    builder.add_node("execute_action", execute_action)
    builder.add_node("handle_rejection", handle_rejection)

    builder.add_conditional_edges(
        START,
        _route_decision,
        {
            "execute_action": "execute_action",
            "handle_rejection": "handle_rejection",
        },
    )
    builder.add_edge("execute_action", END)
    builder.add_edge("handle_rejection", END)
    return builder.compile()


def _run_execute_action_node(
    db: Session,
    workflow_run: WorkflowRun,
    actor: Actor,
    state: WorkflowGraphState,
) -> dict[str, Any]:
    task_id = state.get("task_id")
    if task_id is not None:
        task = db.get(Task, UUID(task_id))
        if task is not None:
            task.status = TaskStatus.COMPLETED.value
            task.metadata_json = {
                **(task.metadata_json or {}),
                "workflow_run_id": str(workflow_run.id),
                "workflow_outcome": WorkflowStatus.COMPLETED.value,
            }

    completed = [*state.get("completed_steps", []), "execute_action"]
    result_payload = {
        "outcome": "completed",
        "executed_plan": state.get("execution_plan", []),
        "task_id": task_id,
    }
    workflow_run.status = WorkflowStatus.COMPLETED.value
    workflow_run.current_step = "execute_action"

    record_audit_log(
        db,
        actor,
        action="workflow.completed",
        resource_type="workflow_run",
        resource_id=workflow_run.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "workflow_type": workflow_run.workflow_type,
            "task_id": task_id,
            "approval_status": state.get("approval_status"),
        },
    )
    publish_event(
        event_type="workflow.completed",
        actor=actor,
        resource_id=workflow_run.id,
        payload={
            "workflow_type": workflow_run.workflow_type,
            "task_id": task_id,
            "status": WorkflowStatus.COMPLETED.value,
        },
    )

    return {
        "status": WorkflowStatus.COMPLETED.value,
        "current_step": "execute_action",
        "completed_steps": completed,
        "result": result_payload,
    }


def _run_rejection_node(
    db: Session,
    workflow_run: WorkflowRun,
    actor: Actor,
    state: WorkflowGraphState,
) -> dict[str, Any]:
    reason = state.get("decision_note") or "Rejected during human approval gate."
    task_id = state.get("task_id")
    if task_id is not None:
        task = db.get(Task, UUID(task_id))
        if task is not None:
            task.status = TaskStatus.FAILED.value
            task.metadata_json = {
                **(task.metadata_json or {}),
                "workflow_run_id": str(workflow_run.id),
                "workflow_outcome": WorkflowStatus.REJECTED.value,
                "rejection_note": reason,
            }

    completed = [*state.get("completed_steps", []), "handle_rejection"]
    workflow_run.status = WorkflowStatus.REJECTED.value
    workflow_run.current_step = "handle_rejection"
    workflow_run.error_message = reason

    record_audit_log(
        db,
        actor,
        action="workflow.rejected",
        resource_type="workflow_run",
        resource_id=workflow_run.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "workflow_type": workflow_run.workflow_type,
            "task_id": task_id,
            "reason": reason,
        },
    )
    publish_event(
        event_type="workflow.rejected",
        actor=actor,
        resource_id=workflow_run.id,
        payload={
            "workflow_type": workflow_run.workflow_type,
            "task_id": task_id,
            "status": WorkflowStatus.REJECTED.value,
            "reason": reason,
        },
    )

    return {
        "status": WorkflowStatus.REJECTED.value,
        "current_step": "handle_rejection",
        "completed_steps": completed,
        "error_message": reason,
        "result": {"outcome": "rejected", "reason": reason},
    }


def start_workflow(
    db: Session,
    actor: Actor,
    data: WorkflowRunCreateRequest,
) -> WorkflowRun:
    """Create a WorkflowRun and execute the LangGraph workflow until completion or HITL pause."""
    if data.workflow_type not in SUPPORTED_WORKFLOW_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Unsupported workflow_type '{data.workflow_type}'. "
                f"Supported types: {sorted(SUPPORTED_WORKFLOW_TYPES)}"
            ),
        )

    if data.task_id is not None and db.get(Task, data.task_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{data.task_id}' not found.",
        )

    requires_approval = (
        data.requires_approval
        if data.requires_approval is not None
        else data.risk_level in (RiskLevel.MEDIUM, RiskLevel.HIGH)
    )
    action_summary = data.action_summary or (
        f"Execute {data.workflow_type} (risk={data.risk_level.value})"
        + (f" for task {data.task_id}" if data.task_id else "")
    )

    workflow_run = WorkflowRun(
        workflow_type=data.workflow_type,
        status=WorkflowStatus.PENDING.value,
        input_json=data.input_json,
        state_json={},
        current_step="initialized",
        triggered_by_type=actor.actor_type,
        triggered_by_id=actor.id,
        task_id=data.task_id,
    )
    db.add(workflow_run)
    db.flush()

    record_audit_log(
        db,
        actor,
        action="workflow.started",
        resource_type="workflow_run",
        resource_id=workflow_run.id,
        status=AuditStatus.SUCCESS.value,
        payload_json={
            "workflow_type": workflow_run.workflow_type,
            "task_id": str(data.task_id) if data.task_id else None,
            "risk_level": data.risk_level.value,
            "requires_approval": requires_approval,
        },
    )
    publish_event(
        event_type="workflow.started",
        actor=actor,
        resource_id=workflow_run.id,
        payload={
            "workflow_type": workflow_run.workflow_type,
            "task_id": str(data.task_id) if data.task_id else None,
            "risk_level": data.risk_level.value,
        },
    )

    initial_state: WorkflowGraphState = {
        "workflow_run_id": str(workflow_run.id),
        "workflow_type": workflow_run.workflow_type,
        "task_id": str(data.task_id) if data.task_id else None,
        "risk_level": data.risk_level.value,
        "requires_approval": requires_approval,
        "action_summary": action_summary,
        "execution_plan": [],
        "approval_status": None,
        "approval_request_id": None,
        "decision_note": None,
        "completed_steps": [],
        "result": {},
        "current_step": "initialized",
        "status": WorkflowStatus.PENDING.value,
        "error_message": None,
    }

    graph = _build_start_graph(db, workflow_run, actor)
    final_state = graph.invoke(initial_state)
    workflow_run.state_json = dict(final_state)

    db.commit()
    db.refresh(workflow_run)
    return workflow_run


def resume_workflow(
    db: Session,
    workflow_run: WorkflowRun,
    approval_request: ApprovalRequest,
    actor: Actor,
) -> WorkflowRun:
    """Resume a paused WorkflowRun from its persisted state_json after a human decision."""
    if workflow_run.status != WorkflowStatus.AWAITING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"WorkflowRun '{workflow_run.id}' is not awaiting approval "
                f"(status: {workflow_run.status})."
            ),
        )

    prior_state = dict(workflow_run.state_json or {})
    resume_state: WorkflowGraphState = {
        "workflow_run_id": str(workflow_run.id),
        "workflow_type": prior_state.get(
            "workflow_type", workflow_run.workflow_type
        ),
        "task_id": prior_state.get(
            "task_id",
            str(workflow_run.task_id) if workflow_run.task_id else None,
        ),
        "risk_level": prior_state.get("risk_level", approval_request.risk_level),
        "requires_approval": prior_state.get("requires_approval", True),
        "action_summary": prior_state.get(
            "action_summary", approval_request.action_summary
        ),
        "execution_plan": prior_state.get("execution_plan", []),
        "approval_status": approval_request.status,
        "approval_request_id": str(approval_request.id),
        "decision_note": approval_request.decision_note,
        "completed_steps": list(prior_state.get("completed_steps", [])),
        "result": dict(prior_state.get("result", {})),
        "current_step": workflow_run.current_step,
        "status": workflow_run.status,
        "error_message": workflow_run.error_message,
    }

    graph = _build_resume_graph(db, workflow_run, actor)
    final_state = graph.invoke(resume_state)
    workflow_run.state_json = dict(final_state)

    db.commit()
    db.refresh(workflow_run)
    return workflow_run
