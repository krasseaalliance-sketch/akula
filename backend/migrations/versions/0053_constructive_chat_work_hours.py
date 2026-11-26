"""Store chat-derived timesheet rows independently from organizations."""

from alembic import op
import sqlalchemy as sa

revision = "0053_constructive_chat_work_hours"
down_revision = "0052_constructive_employee_rate_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_work_hour_entries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id"), nullable=False),
        sa.Column("source_chat_id", sa.String(200), nullable=False),
        sa.Column("source_message_id", sa.String(200), nullable=False),
        sa.Column("entry_index", sa.Integer(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("employee_id", sa.String(36), sa.ForeignKey("constructive_employees.id"), nullable=True),
        sa.Column("object_id", sa.String(36), sa.ForeignKey("constructive_objects.id"), nullable=True),
        sa.Column("hours", sa.Float(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="NEEDS_REVIEW"),
        sa.Column("review_reason", sa.String(160), nullable=True),
        sa.Column("raw_line", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("space_id", "source_chat_id", "source_message_id", "entry_index", name="uq_constructive_work_hour_source_entry"),
    )
    op.create_index("ix_constructive_work_hour_entries_space_id", "constructive_work_hour_entries", ["space_id"])
    op.create_index("ix_constructive_work_hour_entries_source_chat_id", "constructive_work_hour_entries", ["source_chat_id"])
    op.create_index("ix_constructive_work_hour_entries_source_message_id", "constructive_work_hour_entries", ["source_message_id"])
    op.create_index("ix_constructive_work_hour_entries_work_date", "constructive_work_hour_entries", ["work_date"])
    op.create_index("ix_constructive_work_hour_entries_employee_id", "constructive_work_hour_entries", ["employee_id"])
    op.create_index("ix_constructive_work_hour_entries_object_id", "constructive_work_hour_entries", ["object_id"])
    op.create_index("ix_constructive_work_hour_entries_status", "constructive_work_hour_entries", ["status"])
    op.create_index("ix_constructive_work_hour_space_date", "constructive_work_hour_entries", ["space_id", "work_date"])


def downgrade() -> None:
    op.drop_index("ix_constructive_work_hour_space_date", table_name="constructive_work_hour_entries")
    for name in ("status", "object_id", "employee_id", "work_date", "source_message_id", "source_chat_id", "space_id"):
        op.drop_index(f"ix_constructive_work_hour_entries_{name}", table_name="constructive_work_hour_entries")
    op.drop_table("constructive_work_hour_entries")
