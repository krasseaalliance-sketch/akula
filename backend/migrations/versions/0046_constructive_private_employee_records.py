"""Store encrypted employee profiles and separately encrypted documents."""

from alembic import op
import sqlalchemy as sa


revision = "0046_constructive_private_employee_records"
down_revision = "0045_constructive_manual_address"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_employee_private_profiles",
        sa.Column("employee_id", sa.String(length=36), nullable=False),
        sa.Column("encrypted_payload", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["constructive_employees.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("employee_id"),
    )
    op.create_table(
        "constructive_employee_private_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("employee_id", sa.String(length=36), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("encrypted_content", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["constructive_employees.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_constructive_employee_private_documents_employee_id", "constructive_employee_private_documents", ["employee_id"])


def downgrade() -> None:
    op.drop_index("ix_constructive_employee_private_documents_employee_id", table_name="constructive_employee_private_documents")
    op.drop_table("constructive_employee_private_documents")
    op.drop_table("constructive_employee_private_profiles")
