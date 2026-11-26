"""Track ASmeT MAX image analysis and bot reply state."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0066_asmet_vision_jobs"
down_revision = "0065_constructive_work_hour_niche"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "asmet_vision_jobs" in inspect(bind).get_table_names():
        # Adopt the already-present production table used by the ASmeT vision queue.
        return
    op.create_table(
        "asmet_vision_jobs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.String(length=36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_chat_id", sa.String(length=200), nullable=False),
        sa.Column("external_message_id", sa.String(length=200), nullable=False),
        sa.Column("caption", sa.Text(), nullable=False),
        sa.Column("attachment_types", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=False),
        sa.Column("processing_started_at", sa.DateTime(), nullable=True),
        sa.Column("safe_error_code", sa.String(length=80), nullable=True),
        sa.Column("reply_message_id", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("organization_id", "external_chat_id", "external_message_id", name="uq_asmet_vision_jobs_message"),
    )
    for column in ("organization_id", "external_chat_id", "external_message_id", "status", "next_attempt_at"):
        op.create_index(f"ix_asmet_vision_jobs_{column}", "asmet_vision_jobs", [column])
    op.create_index("ix_asmet_vision_jobs_due", "asmet_vision_jobs", ["status", "next_attempt_at", "created_at"])


def downgrade() -> None:
    # The table may have predated this migration and contain production analyses.
    # Keep it on downgrade; removing vision history would be destructive.
    pass
