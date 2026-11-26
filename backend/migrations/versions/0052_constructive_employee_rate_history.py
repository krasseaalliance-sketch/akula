"""Store employee pay histories independently from organizations."""

from alembic import op
import sqlalchemy as sa


revision = "0052_constructive_employee_rate_history"
down_revision = "0051_constructive_object_details"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_employee_rate_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("space_id", sa.String(length=36), nullable=False),
        sa.Column("employee_id", sa.String(length=36), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False, server_default="час"),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("valid_from", sa.DateTime(), nullable=True),
        sa.Column("valid_to", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["constructive_employees.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["space_id"], ["constructive_spaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_constructive_employee_rate_history_space_id", "constructive_employee_rate_history", ["space_id"])
    op.create_index("ix_constructive_employee_rate_history_employee_id", "constructive_employee_rate_history", ["employee_id"])
    op.create_index("ix_constructive_employee_rate_history_space_employee", "constructive_employee_rate_history", ["space_id", "employee_id"])


def downgrade() -> None:
    op.drop_index("ix_constructive_employee_rate_history_space_employee", table_name="constructive_employee_rate_history")
    op.drop_index("ix_constructive_employee_rate_history_employee_id", table_name="constructive_employee_rate_history")
    op.drop_index("ix_constructive_employee_rate_history_space_id", table_name="constructive_employee_rate_history")
    op.drop_table("constructive_employee_rate_history")
