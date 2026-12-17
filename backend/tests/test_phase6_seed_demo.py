from pathlib import Path
import sys

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import (
    Agent,
    ApprovalRequest,
    AuditLog,
    Base,
    Project,
    Task,
    User,
    WorkflowRun,
)
from app.scripts.seed_demo import (
    DEMO_ADMIN_EMAIL,
    DEMO_AGENT_NAME,
    seed_demo,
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


def test_seed_demo_populates_and_is_idempotent(db_session: Session) -> None:
    first = seed_demo(db_session)
    assert first.agent_api_key is not None
    assert first.agent_api_key.startswith("op_agent_")
    assert first.projects_created == 2
    assert first.tasks_created == 5
    assert first.workflows_triggered == 2

    assert db_session.query(User).filter(User.email == DEMO_ADMIN_EMAIL).count() == 1
    assert db_session.query(Agent).filter(Agent.name == DEMO_AGENT_NAME).count() == 1
    assert db_session.query(Project).count() == 2
    assert db_session.query(Task).count() == 5
    assert db_session.query(WorkflowRun).count() == 2
    assert db_session.query(ApprovalRequest).filter(ApprovalRequest.status == "pending").count() == 1
    assert db_session.query(AuditLog).count() >= 10

    statuses = {t.status for t in db_session.query(Task).all()}
    assert {"todo", "in_progress", "awaiting_approval", "completed"}.issubset(statuses)

    # Re-running must be strictly idempotent
    second = seed_demo(db_session)
    assert second.agent_api_key is None
    assert second.projects_created == 0
    assert second.tasks_created == 0
    assert second.workflows_triggered == 0
    assert db_session.query(Project).count() == 2
    assert db_session.query(Task).count() == 5
    assert db_session.query(WorkflowRun).count() == 2
