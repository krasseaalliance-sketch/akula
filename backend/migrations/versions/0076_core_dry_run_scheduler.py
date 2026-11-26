"""Add Creator-approved Core dry-run schedules and executions."""

import sqlalchemy as sa
from alembic import op


revision = "0076_core_dry_run_scheduler"
down_revision = "0075_core_business_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "core_schedules",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("schedule_key", sa.String(120), nullable=False),
        sa.Column("mission_id", sa.String(36), sa.ForeignKey("core_missions.id"), nullable=False),
        sa.Column("task_id", sa.String(36), sa.ForeignKey("core_tasks.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("core_agents.id"), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Krasnoyarsk"),
        sa.Column("cadence_type", sa.String(80), nullable=False),
        sa.Column("cadence_config", sa.JSON(), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False, server_default="DRY_RUN"),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("approved_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("workspace_id", "schedule_key", name="uq_core_schedules_workspace_key"),
        sa.CheckConstraint("status IN ('DRAFT', 'APPROVED', 'PAUSED', 'STOPPED')", name="ck_core_schedules_status"),
        sa.CheckConstraint("mode = 'DRY_RUN'", name="ck_core_schedules_mode"),
        sa.CheckConstraint("max_attempts BETWEEN 1 AND 5", name="ck_core_schedules_attempts"),
    )
    for column in ("workspace_id", "schedule_key", "mission_id", "task_id", "agent_id", "status"):
        op.create_index(f"ix_core_schedules_{column}", "core_schedules", [column])

    op.create_table(
        "core_schedule_executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("schedule_id", sa.String(36), sa.ForeignKey("core_schedules.id"), nullable=False),
        sa.Column("mission_id", sa.String(36), sa.ForeignKey("core_missions.id"), nullable=False),
        sa.Column("task_id", sa.String(36), sa.ForeignKey("core_tasks.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("core_agents.id"), nullable=False),
        sa.Column("idempotency_key", sa.String(160), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="RUNNING"),
        sa.Column("draft", sa.JSON(), nullable=True),
        sa.Column("error_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("workspace_id", "schedule_id", "idempotency_key", name="uq_core_schedule_execution_key"),
        sa.CheckConstraint("status IN ('RUNNING', 'DRAFTED', 'FAILED', 'SKIPPED', 'STOPPED')", name="ck_core_schedule_executions_status"),
    )
    for column in ("workspace_id", "schedule_id", "mission_id", "task_id", "agent_id", "status"):
        op.create_index(f"ix_core_schedule_executions_{column}", "core_schedule_executions", [column])


def downgrade() -> None:
    raise NotImplementedError("Core schedule history is append-oriented and must not be downgraded destructively")
