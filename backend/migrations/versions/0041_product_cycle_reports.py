"""Persist complete structured Scout reports for every scan cycle."""

from alembic import op
import sqlalchemy as sa


revision = "0041_product_cycle_reports"
down_revision = "0040_product_opportunity_contact_url"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_cycle_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("product_organizations.id"), nullable=False),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("product_campaigns.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("cycle_number", sa.Integer(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.UniqueConstraint("campaign_id", "user_id", "cycle_number"),
    )
    op.create_index("ix_product_cycle_reports_organization_id", "product_cycle_reports", ["organization_id"])
    op.create_index("ix_product_cycle_reports_campaign_id", "product_cycle_reports", ["campaign_id"])
    op.create_index("ix_product_cycle_reports_user_id", "product_cycle_reports", ["user_id"])
    op.create_index("ix_product_cycle_reports_cycle_number", "product_cycle_reports", ["cycle_number"])
    op.create_index("ix_product_cycle_reports_completed_at", "product_cycle_reports", ["completed_at"])


def downgrade() -> None:
    op.drop_index("ix_product_cycle_reports_completed_at", table_name="product_cycle_reports")
    op.drop_index("ix_product_cycle_reports_cycle_number", table_name="product_cycle_reports")
    op.drop_index("ix_product_cycle_reports_user_id", table_name="product_cycle_reports")
    op.drop_index("ix_product_cycle_reports_campaign_id", table_name="product_cycle_reports")
    op.drop_index("ix_product_cycle_reports_organization_id", table_name="product_cycle_reports")
    op.drop_table("product_cycle_reports")
