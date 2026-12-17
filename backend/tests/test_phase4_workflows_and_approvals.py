from pathlib import Path
import sys
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import get_db
from app.main import app
from app.models import ApprovalRequest, AuditLog, Base, Task, WorkflowRun


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=engine
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _setup_human_and_agent(client: TestClient) -> tuple[dict[str, str], dict[str, str], str]:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "approver@operantos.dev",
            "full_name": "Human Approver",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == 201
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "approver@operantos.dev",
            "password": "StrongPassword123!",
        },
    )
    assert login_res.status_code == 200
    human_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    agent_res = client.post(
        "/api/v1/agents",
        headers=human_headers,
        json={
            "name": "workflow-agent",
            "scopes": [
                "projects:read",
                "projects:write",
                "tasks:read",
                "tasks:write",
                "workflows:read",
                "workflows:trigger",
                "approvals:read",
            ],
        },
    )
    assert agent_res.status_code == 201
    agent_headers = {"X-Agent-API-Key": agent_res.json()["api_key"]}

    proj_res = client.post(
        "/api/v1/projects",
        headers=human_headers,
        json={"name": "Production Operations"},
    )
    assert proj_res.status_code == 201
    return human_headers, agent_headers, proj_res.json()["id"]


def test_hitl_approval_and_resume_lifecycle(
    client: TestClient, db_session: Session
) -> None:
    human_headers, agent_headers, project_id = _setup_human_and_agent(client)

    # 1. Agent creates a task
    task_res = client.post(
        "/api/v1/tasks",
        headers=agent_headers,
        json={
            "project_id": project_id,
            "title": "Deploy billing configuration update",
            "priority": "high",
        },
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    # Agent triggers a high-risk workflow via tool registry
    tool_res = client.post(
        "/api/v1/tools/trigger_workflow/execute",
        headers=agent_headers,
        json={
            "arguments": {
                "workflow_type": "task_execution_with_approval",
                "task_id": task_id,
                "risk_level": "high",
                "action_summary": "Apply production billing rules",
                "input_json": {"environment": "production"},
            }
        },
    )
    assert tool_res.status_code == 200, tool_res.text
    run_data = tool_res.json()["result"]
    run_id = run_data["id"]

    # 2. Verify workflow pauses at awaiting_approval, task is awaiting_approval, and pending ApprovalRequest exists
    assert run_data["status"] == "awaiting_approval"
    assert run_data["current_step"] == "approval_gate"
    assert len(run_data["approval_requests"]) == 1
    approval_id = run_data["approval_requests"][0]["id"]
    assert run_data["approval_requests"][0]["status"] == "pending"

    task_check = client.get(f"/api/v1/tasks/{task_id}", headers=human_headers)
    assert task_check.json()["status"] == "awaiting_approval"

    # Agent can list approvals via tool
    list_app_tool = client.post(
        "/api/v1/tools/list_approvals/execute",
        headers=agent_headers,
        json={"arguments": {"status": "pending"}},
    )
    assert list_app_tool.status_code == 200
    assert len(list_app_tool.json()["result"]) == 1

    # 3. Verify agent trying to decide an approval gets 403 Forbidden
    agent_decide_res = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        headers=agent_headers,
        json={"decision": "approved", "decision_note": "Self-approving"},
    )
    assert agent_decide_res.status_code == 403

    # 4. Human approves -> workflow resumes and completes, task becomes completed
    human_decide_res = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        headers=human_headers,
        json={
            "decision": "approved",
            "decision_note": "Verified change plan in staging.",
        },
    )
    assert human_decide_res.status_code == 200, human_decide_res.text
    decided = human_decide_res.json()
    assert decided["status"] == "approved"
    assert decided["workflow_run_status"] == "completed"

    # Verify persisted WorkflowRun & Task
    run_after = client.get(
        f"/api/v1/workflows/runs/{run_id}", headers=human_headers
    )
    assert run_after.status_code == 200
    assert run_after.json()["status"] == "completed"
    assert run_after.json()["current_step"] == "execute_action"
    assert "execute_action" in run_after.json()["state_json"]["completed_steps"]

    task_after = client.get(f"/api/v1/tasks/{task_id}", headers=human_headers)
    assert task_after.json()["status"] == "completed"

    # Recent events endpoint succeeds gracefully even when Redis is offline
    events_res = client.get("/api/v1/events/recent", headers=human_headers)
    assert events_res.status_code == 200
    assert isinstance(events_res.json()["events"], list)

    # Verify audit trail captured full lifecycle + agent denial
    actions = {row.action for row in db_session.query(AuditLog).all()}
    assert {
        "workflow.started",
        "approval.requested",
        "approval.decision_denied",
        "approval.approved",
        "workflow.completed",
    }.issubset(actions)


def test_hitl_rejection_path(
    client: TestClient, db_session: Session
) -> None:
    human_headers, agent_headers, project_id = _setup_human_and_agent(client)

    task_res = client.post(
        "/api/v1/tasks",
        headers=agent_headers,
        json={"project_id": project_id, "title": "Delete legacy archive"},
    )
    task_id = task_res.json()["id"]

    run_res = client.post(
        "/api/v1/workflows/runs",
        headers=agent_headers,
        json={
            "workflow_type": "task_execution_with_approval",
            "task_id": task_id,
            "risk_level": "medium",
        },
    )
    assert run_res.status_code == 201
    run_id = run_res.json()["id"]
    approval_id = run_res.json()["approval_requests"][0]["id"]

    reject_res = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        headers=human_headers,
        json={
            "decision": "rejected",
            "decision_note": "Archive retention period not yet expired.",
        },
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "rejected"
    assert reject_res.json()["workflow_run_status"] == "rejected"

    # Cannot decide same approval twice
    second_attempt = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        headers=human_headers,
        json={"decision": "approved"},
    )
    assert second_attempt.status_code == 409

    run_obj = db_session.get(WorkflowRun, uuid.UUID(run_id))
    assert run_obj is not None
    assert run_obj.status == "rejected"
    assert "retention period" in (run_obj.error_message or "")

    task_obj = db_session.get(Task, uuid.UUID(task_id))
    assert task_obj is not None
    assert task_obj.status == "failed"

    # Verify list runs filter
    rejected_runs = client.get(
        "/api/v1/workflows/runs",
        headers=human_headers,
        params={"status": "rejected"},
    )
    assert rejected_runs.status_code == 200
    assert any(r["id"] == run_id for r in rejected_runs.json())


def test_low_risk_auto_execution_skips_approval(
    client: TestClient, db_session: Session
) -> None:
    human_headers, agent_headers, project_id = _setup_human_and_agent(client)

    task_res = client.post(
        "/api/v1/tasks",
        headers=agent_headers,
        json={"project_id": project_id, "title": "Generate daily metrics digest"},
    )
    task_id = task_res.json()["id"]

    run_res = client.post(
        "/api/v1/workflows/runs",
        headers=agent_headers,
        json={
            "workflow_type": "task_execution_with_approval",
            "task_id": task_id,
            "risk_level": "low",
        },
    )
    assert run_res.status_code == 201
    run_body = run_res.json()
    assert run_body["status"] == "completed"
    assert run_body["current_step"] == "execute_action"
    assert run_body["approval_requests"] == []
    assert run_body["state_json"]["approval_status"] == "auto_approved"

    task_check = client.get(f"/api/v1/tasks/{task_id}", headers=human_headers)
    assert task_check.json()["status"] == "completed"
    assert db_session.query(ApprovalRequest).count() == 0
