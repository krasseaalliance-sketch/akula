"""Add a separate auditable employee payment register."""

from alembic import op
import sqlalchemy as sa


revision = "0059_constructive_employee_payments"
down_revision = "0058_constructive_discrepancy_lineage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_employee_payments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("employee_id", sa.String(36), sa.ForeignKey("constructive_employees.id"), nullable=False),
        sa.Column("object_id", sa.String(36), sa.ForeignKey("constructive_objects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("source", sa.String(24), nullable=False, server_default="manual"),
        sa.Column("account", sa.String(160), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("source_reference", sa.String(500), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("voided_at", sa.DateTime(), nullable=True),
        sa.Column("voided_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("void_reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_constructive_employee_payments_positive_amount"),
    )
    op.create_index("ix_constructive_employee_payments_space_id", "constructive_employee_payments", ["space_id"])
    op.create_index("ix_constructive_employee_payments_employee_id", "constructive_employee_payments", ["employee_id"])
    op.create_index("ix_constructive_employee_payments_object_id", "constructive_employee_payments", ["object_id"])
    op.create_index("ix_constructive_employee_payments_paid_on", "constructive_employee_payments", ["paid_on"])
    op.create_index("ix_constructive_employee_payments_status", "constructive_employee_payments", ["status"])
    op.create_index("ix_constructive_employee_payments_created_by", "constructive_employee_payments", ["created_by"])
    op.create_index("ix_constructive_employee_payments_space_date", "constructive_employee_payments", ["space_id", "paid_on"])
    op.create_index("ix_constructive_employee_payments_space_employee", "constructive_employee_payments", ["space_id", "employee_id"])


def downgrade() -> None:
    count = op.get_bind().execute(sa.text("SELECT COUNT(*) FROM constructive_employee_payments")).scalar_one()
    if count:
        raise RuntimeError("Refusing to drop employee payments while financial facts exist")
    op.drop_table("constructive_employee_payments")
