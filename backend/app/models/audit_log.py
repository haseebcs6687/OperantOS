from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
import uuid

from sqlalchemy import JSON, DateTime, String, Uuid, event
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AuditActorType(StrEnum):
    HUMAN = "human"
    AGENT = "agent"
    SYSTEM = "system"


class AuditStatus(StrEnum):
    SUCCESS = "success"
    DENIED = "denied"
    FAILED = "failed"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuditLog(Base):
    """Append-only, immutable audit trail record for all human, agent, and system actions."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    actor_type: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), index=True, nullable=True
    )
    actor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    resource_id: Mapped[str | None] = mapped_column(
        String(128), index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=AuditStatus.SUCCESS.value, index=True, nullable=False
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, index=True, nullable=False
    )


@event.listens_for(AuditLog, "before_update")
def _prevent_audit_log_update(*_args: Any, **_kwargs: Any) -> None:
    raise ValueError("AuditLog records are immutable and cannot be updated.")


@event.listens_for(AuditLog, "before_delete")
def _prevent_audit_log_delete(*_args: Any, **_kwargs: Any) -> None:
    raise ValueError("AuditLog records are immutable and cannot be deleted.")
