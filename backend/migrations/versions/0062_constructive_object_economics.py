"""Store auditable object economics facts without inventing allocations."""

from alembic import op
import sqlalchemy as sa


revision = "0062_constructive_object_economics"
down_revision = "0061_constructive_payment_review_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_object_finance_entries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("object_id", sa.String(36), sa.ForeignKey("constructive_objects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("entry_type", sa.String(24), nullable=False),
        sa.Column("category", sa.String(40), nullable=True),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("counterparty", sa.String(240), nullable=True),
        sa.Column("description", sa.String(2000), nullable=False),
        sa.Column("source", sa.String(24), nullable=False),
        sa.Column("source_reference", sa.String(500), nullable=True),
        sa.Column("source_message_id", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount >= 0", name="ck_constructive_object_finance_amount_nonnegative"),
    )
    op.create_index("ix_constructive_object_finance_entries_space_id", "constructive_object_finance_entries", ["space_id"])
    op.create_index("ix_constructive_object_finance_entries_object_id", "constructive_object_finance_entries", ["object_id"])
    op.create_index("ix_constructive_object_finance_entries_entry_type", "constructive_object_finance_entries", ["entry_type"])
    op.create_index("ix_constructive_object_finance_entries_occurred_on", "constructive_object_finance_entries", ["occurred_on"])
    op.create_index("ix_constructive_object_finance_entries_source_message_id", "constructive_object_finance_entries", ["source_message_id"])
    op.create_index("ix_constructive_object_finance_entries_status", "constructive_object_finance_entries", ["status"])
    op.create_index("ix_constructive_object_finance_entries_created_by", "constructive_object_finance_entries", ["created_by"])
    op.create_index("ix_constructive_object_finance_space_date", "constructive_object_finance_entries", ["space_id", "occurred_on"])
    op.create_index("ix_constructive_object_finance_space_object", "constructive_object_finance_entries", ["space_id", "object_id"])
    op.create_index("ix_constructive_object_finance_space_type", "constructive_object_finance_entries", ["space_id", "entry_type"])


def downgrade() -> None:
    op.drop_table("constructive_object_finance_entries")
