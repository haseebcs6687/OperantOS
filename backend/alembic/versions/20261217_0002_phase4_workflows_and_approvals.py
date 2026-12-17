"""Phase 4 models: workflow_runs and approval_requests

Revision ID: 20261217_0002
Revises: 20261217_0001
Create Date: 2026-12-17 19:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20261217_0002"
down_revision: Union[str, Sequence[str], None] = "20261217_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create workflow_runs and approval_requests tables."""
    op.create_table(
        "workflow_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workflow_type", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("input_json", sa.JSON(), nullable=False),
        sa.Column("state_json", sa.JSON(), nullable=False),
        sa.Column("current_step", sa.String(length=128), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("triggered_by_type", sa.String(length=32), nullable=False),
        sa.Column("triggered_by_id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_workflow_runs_status"),
        "workflow_runs",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_task_id"),
        "workflow_runs",
        ["task_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_triggered_by_id"),
        "workflow_runs",
        ["triggered_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_triggered_by_type"),
        "workflow_runs",
        ["triggered_by_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_workflow_type"),
        "workflow_runs",
        ["workflow_type"],
        unique=False,
    )

    op.create_table(
        "approval_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workflow_run_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_type", sa.String(length=32), nullable=False),
        sa.Column("requested_by_id", sa.Uuid(), nullable=True),
        sa.Column("action_summary", sa.String(length=500), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("decided_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["decided_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_approval_requests_requested_by_id"),
        "approval_requests",
        ["requested_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_approval_requests_requested_by_type"),
        "approval_requests",
        ["requested_by_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_approval_requests_risk_level"),
        "approval_requests",
        ["risk_level"],
        unique=False,
    )
    op.create_index(
        op.f("ix_approval_requests_status"),
        "approval_requests",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_approval_requests_workflow_run_id"),
        "approval_requests",
        ["workflow_run_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop approval_requests and workflow_runs tables."""
    op.drop_index(
        op.f("ix_approval_requests_workflow_run_id"),
        table_name="approval_requests",
    )
    op.drop_index(
        op.f("ix_approval_requests_status"), table_name="approval_requests"
    )
    op.drop_index(
        op.f("ix_approval_requests_risk_level"), table_name="approval_requests"
    )
    op.drop_index(
        op.f("ix_approval_requests_requested_by_type"),
        table_name="approval_requests",
    )
    op.drop_index(
        op.f("ix_approval_requests_requested_by_id"),
        table_name="approval_requests",
    )
    op.drop_table("approval_requests")

    op.drop_index(
        op.f("ix_workflow_runs_workflow_type"), table_name="workflow_runs"
    )
    op.drop_index(
        op.f("ix_workflow_runs_triggered_by_type"), table_name="workflow_runs"
    )
    op.drop_index(
        op.f("ix_workflow_runs_triggered_by_id"), table_name="workflow_runs"
    )
    op.drop_index(op.f("ix_workflow_runs_task_id"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_status"), table_name="workflow_runs")
    op.drop_table("workflow_runs")
