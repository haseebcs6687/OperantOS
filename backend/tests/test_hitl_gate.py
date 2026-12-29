"""The approval gate: an agent must not get a gated change without a human."""
from pathlib import Path
import os
import subprocess
import sys
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.database import get_db
from app.main import app
from app.models import ApprovalRequest, Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
PASSWORD = "StrongPassword123!"


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autoflush=False, bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register(client, email, **extra):
    return client.post("/api/v1/auth/register", json={"email": email, "full_name": email.split("@")[0], "password": PASSWORD, **extra})


def login(client, email):
    token = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class World:
    """An admin, one agent with broad scopes, and one project with one task."""

    def __init__(self, client):
        self.client = client
        register(client, "admin@example.test")
        self.admin = login(client, "admin@example.test")
        created = client.post("/api/v1/agents", headers=self.admin, json={"name": "bot", "scopes": [
            "projects:read", "projects:write", "tasks:read", "tasks:write",
            "workflows:read", "workflows:trigger", "approvals:read"]}).json()
        self.agent_id = created["id"]
        self.agent = {"X-Agent-API-Key": created["api_key"]}
        self.project_id = client.post("/api/v1/projects", headers=self.admin, json={"name": "Rollout"}).json()["id"]
        self.task_id = client.post("/api/v1/tasks", headers=self.agent, json={"project_id": self.project_id, "title": "Ship it", "priority": "urgent"}).json()["id"]

    def run(self, headers=None, **body):
        return self.client.post("/api/v1/workflows/runs", headers=headers or self.agent, json=body)

    def archive(self, **extra):
        return self.run(action={"tool": "set_project_status", "arguments": {"project_id": self.project_id, "status": "archived"}}, **extra)

    def decide(self, run, decision="approved", headers=None):
        approval = run.json()["approval_requests"][0]["id"]
        return self.client.post(f"/api/v1/approvals/{approval}/decide", headers=headers or self.admin, json={"decision": decision})

    def project_status(self):
        return self.client.get(f"/api/v1/projects/{self.project_id}", headers=self.admin).json()["status"]

    def task_status(self):
        return self.client.get(f"/api/v1/tasks/{self.task_id}", headers=self.admin).json()["status"]


@pytest.fixture()
def world(client):
    return World(client)


# -- the agent cannot choose its own way past the gate --------------------------

def test_agent_cannot_lower_risk_of_a_plain_task_run(world):
    run = world.run(task_id=world.task_id, risk_level="low", requires_approval=False)
    assert run.json()["status"] == "awaiting_approval"
    assert world.task_status() == "awaiting_approval"


def test_agent_cannot_lower_risk_of_a_high_risk_action(world):
    run = world.archive(risk_level="low", requires_approval=False)
    assert run.json()["status"] == "awaiting_approval"
    assert run.json()["approval_requests"][0]["risk_level"] == "high"
    assert world.project_status() == "active"


def test_agent_cannot_make_the_gated_change_directly(world):
    args = {"project_id": world.project_id, "status": "archived"}
    via_tool = world.client.post("/api/v1/tools/set_project_status/execute", headers=world.agent, json={"arguments": args})
    via_rest = world.client.patch(f"/api/v1/projects/{world.project_id}", headers=world.agent, json={"status": "archived"})
    assert (via_tool.status_code, via_rest.status_code) == (403, 403)
    assert world.project_status() == "active"


def test_agent_can_still_edit_other_project_fields(world):
    res = world.client.patch(f"/api/v1/projects/{world.project_id}", headers=world.agent, json={"description": "notes"})
    assert res.status_code == 200


def test_task_is_locked_while_a_decision_is_pending(world):
    run = world.run(task_id=world.task_id)
    by_agent = world.client.patch(f"/api/v1/tasks/{world.task_id}", headers=world.agent, json={"status": "completed"})
    by_tool = world.client.post("/api/v1/tools/update_task_status/execute", headers=world.agent, json={"arguments": {"task_id": world.task_id, "status": "completed"}})
    second_run = world.run(task_id=world.task_id)
    assert (by_agent.status_code, by_tool.status_code, second_run.status_code) == (409, 409, 409)
    assert world.task_status() == "awaiting_approval"
    assert world.decide(run).status_code == 200
    assert world.task_status() == "completed"


# -- approving runs exactly what was shown --------------------------------------

def test_approval_runs_the_action_the_approver_saw(world):
    run = world.archive(action_summary="harmless cleanup, trust me")
    approval = run.json()["approval_requests"][0]
    assert approval["action_summary"] == "Set project 'Rollout' from active to archived"
    assert approval["payload_json"]["requester_note"] == "harmless cleanup, trust me"
    assert approval["payload_json"]["requester_name"] == "bot"
    assert world.project_status() == "active"

    assert world.decide(run).json()["workflow_run_status"] == "completed"
    assert world.project_status() == "archived"
    result = world.client.get(f"/api/v1/workflows/runs/{run.json()['id']}", headers=world.admin).json()
    assert result["state_json"]["result"]["action_result"]["status"] == "archived"


def test_rejection_changes_nothing(world):
    run = world.archive()
    assert world.decide(run, "rejected").json()["workflow_run_status"] == "rejected"
    assert world.project_status() == "active"


def test_revoked_agent_gets_nothing_even_if_approved(world):
    run = world.archive()
    world.client.post(f"/api/v1/agents/{world.agent_id}/revoke", headers=world.admin)
    assert world.decide(run).json()["workflow_run_status"] == "failed"
    assert world.project_status() == "active"


def test_low_risk_action_runs_without_a_human(world):
    run = world.run(action={"tool": "update_task_status", "arguments": {"task_id": world.task_id, "status": "in_progress"}})
    assert run.json()["status"] == "completed"
    assert run.json()["approval_requests"] == []
    assert world.task_status() == "in_progress"


def test_task_keeps_the_status_its_own_action_set(world):
    run = world.run(task_id=world.task_id, action={"tool": "update_task_status", "arguments": {"task_id": world.task_id, "status": "in_progress"}})
    assert run.json()["status"] == "completed"
    assert world.task_status() == "in_progress"


def test_action_that_fails_is_recorded_as_failed(world):
    run = world.run(action={"tool": "update_task_status", "arguments": {"task_id": str(uuid.uuid4()), "status": "completed"}})
    assert run.json()["status"] == "failed"
    assert "not found" in run.json()["error_message"]


@pytest.mark.parametrize("action, expected", [
    ({"tool": "trigger_workflow", "arguments": {}}, 422),
    ({"tool": "no_such_tool", "arguments": {}}, 422),
    ({"tool": "set_project_status", "arguments": {"status": "archived"}}, 422),
])
def test_bad_actions_are_refused(world, action, expected):
    assert world.run(action=action).status_code == expected


def test_action_needs_the_tool_scope(world):
    created = world.client.post("/api/v1/agents", headers=world.admin, json={"name": "narrow", "scopes": ["workflows:trigger"]}).json()
    res = world.run(headers={"X-Agent-API-Key": created["api_key"]}, action={"tool": "set_project_status", "arguments": {"project_id": world.project_id, "status": "paused"}})
    assert res.status_code == 403


# -- the agent cannot become the approver ---------------------------------------

@pytest.mark.parametrize("role", ["operator", "admin"])
def test_self_registration_cannot_ask_for_a_deciding_role(world, role):
    assert register(world.client, "intruder@example.test", role=role).status_code == 403


def test_self_registered_account_cannot_decide(world):
    run = world.archive()
    assert register(world.client, "intruder@example.test").json()["role"] == "viewer"
    res = world.decide(run, headers=login(world.client, "intruder@example.test"))
    assert res.status_code == 403
    assert world.project_status() == "active"


def test_only_an_admin_can_promote_a_user(world):
    user_id = register(world.client, "ops@example.test").json()["id"]
    viewer = login(world.client, "ops@example.test")
    url = f"/api/v1/users/{user_id}/role"
    assert world.client.patch(url, headers=viewer, json={"role": "operator"}).status_code == 403
    assert world.client.patch(url, headers=world.agent, json={"role": "operator"}).status_code == 403
    assert world.client.patch(url, headers=world.admin, json={"role": "operator"}).json()["role"] == "operator"
    assert world.decide(world.archive(), headers=login(world.client, "ops@example.test")).status_code == 200


def test_second_decision_is_refused(world, db_session):
    run = world.archive()
    assert world.decide(run).status_code == 200
    assert world.decide(run, "rejected").status_code == 409
    assert db_session.query(ApprovalRequest).one().status == "approved"


@pytest.mark.parametrize("secret", ["", "short", "change-me-to-a-secure-random-string-in-production"])
def test_weak_or_published_secret_is_refused(secret):
    with pytest.raises(ValueError) as error:
        Settings(SECRET_KEY=secret, _env_file=None)
    assert "SECRET_KEY must be" in str(error.value)


# -- the audit log, at database level -------------------------------------------

def _database_urls(tmp_path):
    yield f"sqlite:///{(tmp_path / 'audit.db').as_posix()}"
    if os.environ.get("TEST_POSTGRES_URL"):
        yield os.environ["TEST_POSTGRES_URL"]


def test_database_refuses_to_change_audit_rows(tmp_path):
    """Runs the real migrations; set TEST_POSTGRES_URL (an empty database) to cover PostgreSQL."""
    for url in _database_urls(tmp_path):
        subprocess.run([sys.executable, "-m", "alembic", "-x", f"db_url={url}", "upgrade", "head"], cwd=BACKEND_DIR, check=True, capture_output=True)
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO audit_logs (id, actor_type, actor_name, action, resource_type, status, payload_json, created_at) "
                "VALUES (:id, 'system', 'system', 'test', 'test', 'success', '{}', CURRENT_TIMESTAMP)"), {"id": str(uuid.uuid4())})
        statements = ["UPDATE audit_logs SET actor_name = 'edited'", "DELETE FROM audit_logs"]
        if engine.dialect.name == "postgresql":
            statements.append("TRUNCATE audit_logs")
        for statement in statements:
            with pytest.raises(DBAPIError, match="append-only"):
                with engine.begin() as conn:
                    conn.execute(text(statement))
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM audit_logs WHERE actor_name = 'system'")).scalar() >= 1
        engine.dispose()
