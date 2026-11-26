"""Persist ProMan outbound MAX delivery results separately from webhook facts."""

import sqlalchemy as sa
from alembic import op


revision = "0078_proman_max_delivery_audit"
down_revision = "0077_proman_report_versions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_max_deliveries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="SET NULL"), nullable=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_message_id", sa.String(200), nullable=True),
        sa.Column("channel", sa.String(24), nullable=False),
        sa.Column("recipient", sa.String(200), nullable=False),
        sa.Column("correlation_id", sa.String(200), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("max_message_id", sa.String(200), nullable=True),
        sa.Column("error_code", sa.String(120), nullable=True),
        sa.Column("attempted_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "correlation_id", name="uq_constructive_max_delivery_correlation"),
    )
    op.create_index("ix_constructive_max_deliveries_space_id", "constructive_max_deliveries", ["space_id"])
    op.create_index("ix_constructive_max_deliveries_organization_id", "constructive_max_deliveries", ["organization_id"])
    op.create_index("ix_constructive_max_deliveries_source_message_id", "constructive_max_deliveries", ["source_message_id"])
    op.create_index("ix_constructive_max_deliveries_status", "constructive_max_deliveries", ["status"])
    op.create_index("ix_constructive_max_delivery_source", "constructive_max_deliveries", ["organization_id", "source_message_id"])
    op.create_index("ix_constructive_max_delivery_status", "constructive_max_deliveries", ["organization_id", "status", "created_at"])


def downgrade() -> None:
    raise NotImplementedError("ProMan delivery audit is append-oriented and must not be downgraded destructively")
