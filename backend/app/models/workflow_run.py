from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
import uuid

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class WorkflowStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowRun(Base):
    """Persisted resumable workflow execution record."""

    __tablename__ = "workflow_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workflow_type: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=WorkflowStatus.PENDING.value, index=True, nullable=False
    )
    input_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    state_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    current_step: Mapped[str] = mapped_column(
        String(128), default="initialized", nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    triggered_by_type: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    triggered_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), index=True, nullable=False
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    task = relationship("Task", lazy="selectin")
    approval_requests = relationship(
        "ApprovalRequest",
        back_populates="workflow_run",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
