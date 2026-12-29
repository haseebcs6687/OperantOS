from pathlib import Path
import sys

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
from app.models import AuditLog, Base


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


def _register_and_login(
    client: TestClient,
    email: str,
    full_name: str,
    password: str = "StrongPass123!",
) -> tuple[dict, str]:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg_res.status_code == 201, reg_res.text
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200, login_res.text
    return reg_res.json(), login_res.json()["access_token"]


def test_auth_register_login_and_agent_creation(
    client: TestClient, db_session: Session
) -> None:
    # First user defaults to admin
    admin_user, admin_token = _register_and_login(
        client, "admin@operantos.dev", "Admin Operator"
    )
    assert admin_user["role"] == "admin"

    # Later users are read-only viewers and cannot self-register with a higher role
    forbidden_admin = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@operantos.dev",
            "full_name": "Attacker",
            "password": "StrongPass123!",
            "role": "admin",
        },
    )
    assert forbidden_admin.status_code == 403

    second_user, _ = _register_and_login(
        client, "second@operantos.dev", "Second User"
    )
    assert second_user["role"] == "viewer"

    # OAuth2 form login also works
    form_login = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@operantos.dev", "password": "StrongPass123!"},
    )
    assert form_login.status_code == 200
    assert "access_token" in form_login.json()

    # Create agent as human admin
    create_agent_res = client.post(
        "/api/v1/agents",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "name": "ops-planner",
            "description": "Plans and updates tasks",
            "scopes": ["projects:read", "tasks:read", "tasks:write"],
        },
    )
    assert create_agent_res.status_code == 201, create_agent_res.text
    agent_data = create_agent_res.json()
    raw_key = agent_data["api_key"]
    assert raw_key.startswith("op_agent_")
    assert agent_data["api_key_prefix"] == raw_key[:17]

    # List agents only exposes prefix, never raw key
    list_res = client.get(
        "/api/v1/agents",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert "api_key" not in list_res.json()[0]
    assert list_res.json()[0]["api_key_prefix"] == raw_key[:17]

    # Authenticate as agent via X-Agent-API-Key
    whoami_res = client.get(
        "/api/v1/whoami",
        headers={"X-Agent-API-Key": raw_key},
    )
    assert whoami_res.status_code == 200
    assert whoami_res.json()["actor_type"] == "agent"
    assert whoami_res.json()["name"] == "ops-planner"

    # Agent cannot create/manage other agents
    agent_create_attempt = client.post(
        "/api/v1/agents",
        headers={"X-Agent-API-Key": raw_key},
        json={"name": "rogue-agent", "scopes": ["*"]},
    )
    assert agent_create_attempt.status_code == 403

    # Revoke agent as human admin and verify key immediately fails
    revoke_res = client.post(
        f"/api/v1/agents/{agent_data['id']}/revoke",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert revoke_res.status_code == 200
    assert revoke_res.json()["status"] == "revoked"

    revoked_whoami = client.get(
        "/api/v1/whoami",
        headers={"X-Agent-API-Key": raw_key},
    )
    assert revoked_whoami.status_code == 401

    actions = [row.action for row in db_session.query(AuditLog).all()]
    assert "user.registered" in actions
    assert "auth.login" in actions
    assert "agent.created" in actions
    assert "agent.revoked" in actions


def test_project_and_task_crud_and_scope_enforcement(
    client: TestClient, db_session: Session
) -> None:
    admin_user, admin_token = _register_and_login(
        client, "lead@operantos.dev", "Lead Human"
    )
    human_headers = {"Authorization": f"Bearer {admin_token}"}

    agent_res = client.post(
        "/api/v1/agents",
        headers=human_headers,
        json={
            "name": "worker-agent",
            "scopes": ["projects:read", "tasks:read", "tasks:write"],
        },
    )
    agent_id = agent_res.json()["id"]
    agent_headers = {"X-Agent-API-Key": agent_res.json()["api_key"]}

    # Human creates project
    proj_res = client.post(
        "/api/v1/projects",
        headers=human_headers,
        json={"name": "Q1 Revenue Ops", "description": "Core pipeline"},
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # Human updates project
    proj_patch = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=human_headers,
        json={"status": "paused"},
    )
    assert proj_patch.status_code == 200
    assert proj_patch.json()["status"] == "paused"

    # Agent reads projects (allowed) but cannot create project (no projects:write)
    assert client.get("/api/v1/projects", headers=agent_headers).status_code == 200
    assert (
        client.get(f"/api/v1/projects/{project_id}", headers=agent_headers).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/projects",
            headers=agent_headers,
            json={"name": "Unauthorized Project"},
        ).status_code
        == 403
    )

    # Human creates task assigned to human; Agent creates task assigned to agent
    human_task = client.post(
        "/api/v1/tasks",
        headers=human_headers,
        json={
            "project_id": project_id,
            "title": "Approve budget",
            "priority": "high",
            "assigned_to_type": "human",
            "assigned_to_id": admin_user["id"],
        },
    )
    assert human_task.status_code == 201

    agent_task = client.post(
        "/api/v1/tasks",
        headers=agent_headers,
        json={
            "project_id": project_id,
            "title": "Triage inbound tickets",
            "status": "in_progress",
            "assigned_to_type": "agent",
            "assigned_to_id": agent_id,
            "metadata_json": {"source": "agent_api"},
        },
    )
    assert agent_task.status_code == 201
    agent_task_id = agent_task.json()["id"]

    # Agent updates task
    task_patch = client.patch(
        f"/api/v1/tasks/{agent_task_id}",
        headers=agent_headers,
        json={"status": "awaiting_approval"},
    )
    assert task_patch.status_code == 200
    assert task_patch.json()["status"] == "awaiting_approval"

    # Filter tasks by assigned_to_type & status
    filtered = client.get(
        "/api/v1/tasks",
        headers=agent_headers,
        params={
            "project_id": project_id,
            "status": "awaiting_approval",
            "assigned_to_type": "agent",
        },
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == agent_task_id

    # Agent without audit:read gets 403 on /api/v1/audit-logs
    denied_audit = client.get("/api/v1/audit-logs", headers=agent_headers)
    assert denied_audit.status_code == 403

    # Human admin can query /api/v1/audit-logs and inspect all mutations
    audit_res = client.get(
        "/api/v1/audit-logs",
        headers=human_headers,
        params={"limit": 50},
    )
    assert audit_res.status_code == 200
    audit_body = audit_res.json()
    assert audit_body["total"] >= 7
    recorded_actions = {item["action"] for item in audit_body["items"]}
    assert {
        "project.created",
        "project.updated",
        "task.created",
        "task.updated",
    }.issubset(recorded_actions)

    # Confirm DB has immutable entries from both human and agent actors
    actor_types = {row.actor_type for row in db_session.query(AuditLog).all()}
    assert {"human", "agent"}.issubset(actor_types)


def test_tool_registry_discovery_and_execution(
    client: TestClient, db_session: Session
) -> None:
    _, admin_token = _register_and_login(
        client, "architect@operantos.dev", "System Architect"
    )
    human_headers = {"Authorization": f"Bearer {admin_token}"}

    # Agent allowed to create/list projects & tasks, but NOT audit logs
    agent_res = client.post(
        "/api/v1/agents",
        headers=human_headers,
        json={
            "name": "tool-runner",
            "scopes": [
                "projects:read",
                "projects:write",
                "tasks:read",
                "tasks:write",
            ],
        },
    )
    agent_headers = {"X-Agent-API-Key": agent_res.json()["api_key"]}

    # Discover all tools as agent
    tools_res = client.get("/api/v1/tools", headers=agent_headers)
    assert tools_res.status_code == 200
    tools_map = {t["name"]: t for t in tools_res.json()["tools"]}
    assert set(tools_map.keys()) == {
        "list_projects",
        "create_project",
        "list_tasks",
        "create_task",
        "update_task_status",
        "get_audit_logs",
        "trigger_workflow",
        "list_approvals",
        "set_project_status",
        "get_workflow_run",
    }
    assert tools_map["create_project"]["authorized"] is True
    assert tools_map["get_audit_logs"]["authorized"] is False
    assert "properties" in tools_map["create_task"]["input_schema"]

    # only_authorized=true filters out get_audit_logs
    auth_only_res = client.get(
        "/api/v1/tools",
        headers=agent_headers,
        params={"only_authorized": True},
    )
    assert auth_only_res.status_code == 200
    assert len(auth_only_res.json()["tools"]) == 6

    # Agent executes create_project via tool endpoint
    exec_proj = client.post(
        "/api/v1/tools/create_project/execute",
        headers=agent_headers,
        json={"arguments": {"name": "Agent-Created Project"}},
    )
    assert exec_proj.status_code == 200, exec_proj.text
    project_id = exec_proj.json()["result"]["id"]

    # Same DB state is immediately visible through REST API
    rest_proj = client.get(
        f"/api/v1/projects/{project_id}", headers=human_headers
    )
    assert rest_proj.status_code == 200
    assert rest_proj.json()["name"] == "Agent-Created Project"

    # Agent executes create_task & update_task_status via tool endpoint
    exec_task = client.post(
        "/api/v1/tools/create_task/execute",
        headers=agent_headers,
        json={
            "arguments": {
                "project_id": project_id,
                "title": "Synthesize weekly report",
            }
        },
    )
    assert exec_task.status_code == 200
    task_id = exec_task.json()["result"]["id"]

    exec_update = client.post(
        "/api/v1/tools/update_task_status/execute",
        headers=agent_headers,
        json={
            "arguments": {
                "task_id": task_id,
                "status": "completed",
                "metadata_json": {"summary": "done"},
            }
        },
    )
    assert exec_update.status_code == 200
    assert exec_update.json()["result"]["status"] == "completed"

    # Agent executes list_projects & list_tasks via tool endpoint
    exec_list_proj = client.post(
        "/api/v1/tools/list_projects/execute",
        headers=agent_headers,
        json={"arguments": {}},
    )
    assert exec_list_proj.status_code == 200
    assert len(exec_list_proj.json()["result"]) == 1

    exec_list_tasks = client.post(
        "/api/v1/tools/list_tasks/execute",
        headers=agent_headers,
        json={"arguments": {"project_id": project_id, "status": "completed"}},
    )
    assert exec_list_tasks.status_code == 200
    assert len(exec_list_tasks.json()["result"]) == 1

    # Unauthorized tool execution returns 403 and writes a denied audit entry
    exec_denied = client.post(
        "/api/v1/tools/get_audit_logs/execute",
        headers=agent_headers,
        json={"arguments": {}},
    )
    assert exec_denied.status_code == 403

    # Unknown tool returns 404; invalid schema returns 422
    assert (
        client.post(
            "/api/v1/tools/nonexistent_tool/execute",
            headers=agent_headers,
            json={"arguments": {}},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/tools/create_task/execute",
            headers=agent_headers,
            json={"arguments": {"title": "Missing project_id"}},
        ).status_code
        == 422
    )

    # Human executes get_audit_logs via tool endpoint and sees denied + success tool logs
    exec_audit = client.post(
        "/api/v1/tools/get_audit_logs/execute",
        headers=human_headers,
        json={"arguments": {"action": "tool.executed"}},
    )
    assert exec_audit.status_code == 200
    tool_logs = exec_audit.json()["result"]["items"]
    statuses = {entry["status"] for entry in tool_logs}
    assert {"success", "denied"}.issubset(statuses)
