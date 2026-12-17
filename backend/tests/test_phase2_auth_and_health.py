from datetime import timedelta
from pathlib import Path
import sys
import uuid

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.deps import get_current_actor, require_scope
from app.core.database import get_db
from app.core.security import (
    Actor,
    create_access_token,
    generate_agent_api_key,
    hash_password,
)
from app.main import app
from app.models import (
    Agent,
    AgentStatus,
    AuditActorType,
    AuditLog,
    AuditStatus,
    Base,
    User,
    UserRole,
)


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


def test_health_endpoint_graceful(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "OperantOS API"
    assert body["version"] == "0.1.0"
    assert "dependencies" in body
    assert body["dependencies"]["database"] in {"connected", "unreachable"}
    assert body["dependencies"]["redis"] in {"connected", "unreachable"}


def test_whoami_requires_credentials(client: TestClient) -> None:
    response = client.get("/api/v1/whoami")
    assert response.status_code == 401


def test_whoami_human_jwt_success_and_inactive_rejected(
    client: TestClient, db_session: Session
) -> None:
    user = User(
        email="alice@operantos.dev",
        full_name="Alice Operator",
        hashed_password=hash_password("super-secret-pass"),
        role=UserRole.OPERATOR.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = create_access_token(
        subject=user.id, expires_delta=timedelta(minutes=15)
    )
    res = client.get(
        "/api/v1/whoami", headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 200
    assert res.json() == {
        "actor_type": "human",
        "id": str(user.id),
        "name": "Alice Operator",
        "role_or_scopes": "operator",
    }

    user.is_active = False
    db_session.commit()
    res_inactive = client.get(
        "/api/v1/whoami", headers={"Authorization": f"Bearer {token}"}
    )
    assert res_inactive.status_code == 401


def test_whoami_agent_api_key_lifecycle(
    client: TestClient, db_session: Session
) -> None:
    owner = User(
        email="admin@operantos.dev",
        full_name="Admin User",
        hashed_password=hash_password("admin-secret"),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    raw_key, key_prefix, key_hash = generate_agent_api_key()
    assert raw_key.startswith("op_agent_")

    agent = Agent(
        name="triage-bot",
        description="Automated task triage agent",
        api_key_hash=key_hash,
        api_key_prefix=key_prefix,
        scopes=["tasks:read", "tasks:write"],
        status=AgentStatus.ACTIVE.value,
        created_by_user_id=owner.id,
    )
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)
    assert agent.last_active_at is None

    res = client.get("/api/v1/whoami", headers={"X-Agent-API-Key": raw_key})
    assert res.status_code == 200
    assert res.json() == {
        "actor_type": "agent",
        "id": str(agent.id),
        "name": "triage-bot",
        "role_or_scopes": ["tasks:read", "tasks:write"],
    }
    db_session.refresh(agent)
    assert agent.last_active_at is not None

    # Reject simultaneous credentials
    token = create_access_token(subject=owner.id)
    res_both = client.get(
        "/api/v1/whoami",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Agent-API-Key": raw_key,
        },
    )
    assert res_both.status_code == 400

    # Reject suspended agent
    agent.status = AgentStatus.SUSPENDED.value
    db_session.commit()
    res_suspended = client.get(
        "/api/v1/whoami", headers={"X-Agent-API-Key": raw_key}
    )
    assert res_suspended.status_code == 401


def test_require_scope_rbac() -> None:
    admin_actor = Actor(
        actor_type="human",
        id=uuid.uuid4(),
        name="Admin",
        role_or_scopes="admin",
    )
    viewer_actor = Actor(
        actor_type="human",
        id=uuid.uuid4(),
        name="Viewer",
        role_or_scopes="viewer",
    )
    agent_actor = Actor(
        actor_type="agent",
        id=uuid.uuid4(),
        name="Bot",
        role_or_scopes=["tasks:read"],
    )

    assert admin_actor.has_scope("anything:write") is True
    assert viewer_actor.has_scope("tasks:read") is True
    assert viewer_actor.has_scope("tasks:write") is False
    assert agent_actor.has_scope("tasks:read") is True
    assert agent_actor.has_scope("tasks:write") is False

    # Verify dependency wrapper enforces 403
    @app.get("/_test/scope-check")
    def _scoped(actor: Actor = Depends(require_scope("tasks:write"))):
        return {"actor": actor.name}

    app.dependency_overrides[get_current_actor] = lambda: agent_actor
    try:
        with TestClient(app) as tc:
            r = tc.get("/_test/scope-check")
            assert r.status_code == 403
    finally:
        app.dependency_overrides.clear()
        app.router.routes = [
            route
            for route in app.router.routes
            if getattr(route, "path", None) != "/_test/scope-check"
        ]


def test_audit_log_is_immutable(db_session: Session) -> None:
    entry = AuditLog(
        actor_type=AuditActorType.SYSTEM.value,
        actor_id=None,
        actor_name="system",
        action="system.initialized",
        resource_type="system",
        resource_id="phase2",
        status=AuditStatus.SUCCESS.value,
        payload_json={"version": "0.1.0"},
    )
    db_session.add(entry)
    db_session.commit()
    db_session.refresh(entry)

    entry.action = "tampered.action"
    with pytest.raises(ValueError, match="immutable"):
        db_session.commit()
    db_session.rollback()

    persisted = db_session.get(AuditLog, entry.id)
    assert persisted is not None
    db_session.delete(persisted)
    with pytest.raises(ValueError, match="immutable"):
        db_session.commit()
    db_session.rollback()
