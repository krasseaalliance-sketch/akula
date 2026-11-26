"""Persist unresolved historical payment candidates for creator review."""
from alembic import op
import sqlalchemy as sa

revision = "0061_constructive_payment_review_queue"
down_revision = "0060_constructive_payment_import_trace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_employee_payment_import_reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("import_batch_id", sa.String(36), sa.ForeignKey("constructive_employee_payment_import_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_file", sa.String(512), nullable=False),
        sa.Column("source_file_sha256", sa.String(64), nullable=False),
        sa.Column("source_sheet", sa.String(120), nullable=False),
        sa.Column("source_row", sa.Integer(), nullable=False),
        sa.Column("source_status", sa.String(24), nullable=False),
        sa.Column("raw_data", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("payment_id", sa.String(36), sa.ForeignKey("constructive_employee_payments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decision", sa.JSON(), nullable=True),
        sa.Column("decided_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("space_id", "source_file_sha256", "source_sheet", "source_row", name="uq_constructive_payment_review_source_row"),
    )
    op.create_index("ix_constructive_employee_payment_import_reviews_space_id", "constructive_employee_payment_import_reviews", ["space_id"])
    op.create_index("ix_constructive_employee_payment_import_reviews_import_batch_id", "constructive_employee_payment_import_reviews", ["import_batch_id"])
    op.create_index("ix_constructive_employee_payment_import_reviews_status", "constructive_employee_payment_import_reviews", ["status"])
    op.create_index("ix_constructive_payment_review_status", "constructive_employee_payment_import_reviews", ["space_id", "status", "id"])


def downgrade() -> None:
    op.drop_index("ix_constructive_payment_review_status", table_name="constructive_employee_payment_import_reviews")
    op.drop_index("ix_constructive_employee_payment_import_reviews_status", table_name="constructive_employee_payment_import_reviews")
    op.drop_index("ix_constructive_employee_payment_import_reviews_import_batch_id", table_name="constructive_employee_payment_import_reviews")
    op.drop_index("ix_constructive_employee_payment_import_reviews_space_id", table_name="constructive_employee_payment_import_reviews")
    op.drop_table("constructive_employee_payment_import_reviews")
