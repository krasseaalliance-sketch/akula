"""Add Scout Pioneer/Client access roles and daily reports."""

from alembic import op
import sqlalchemy as sa


revision = "0034_scout_pioneer_cabinet"
down_revision = "0033_scout_source_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_daily_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("product_organizations.id"), nullable=False),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("product_campaigns.id"), nullable=False),
        sa.Column("pioneer_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("report_date", sa.String(10), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("campaign_id", "report_date"),
    )
    for column in ("organization_id", "campaign_id", "pioneer_user_id", "report_date"):
        op.create_index(f"ix_product_daily_reports_{column}", "product_daily_reports", [column])

    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        op.execute('ALTER TABLE "workspace_members" DROP CONSTRAINT IF EXISTS "ck_workspace_members_role"')
        op.execute(
            'ALTER TABLE "workspace_members" ADD CONSTRAINT "ck_workspace_members_role" '
            "CHECK (role IN ('OWNER','ADMIN','MANAGER','OPERATOR','ANALYST','VIEWER','PIONEER','CLIENT'))"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        op.execute('ALTER TABLE "workspace_members" DROP CONSTRAINT IF EXISTS "ck_workspace_members_role"')
        op.execute(
            'ALTER TABLE "workspace_members" ADD CONSTRAINT "ck_workspace_members_role" '
            "CHECK (role IN ('OWNER','ADMIN','MANAGER','OPERATOR','ANALYST','VIEWER'))"
        )
    for column in ("organization_id", "campaign_id", "pioneer_user_id", "report_date"):
        op.drop_index(f"ix_product_daily_reports_{column}", table_name="product_daily_reports")
    op.drop_table("product_daily_reports")
