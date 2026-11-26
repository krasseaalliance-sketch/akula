"""Store Scout Telegram report routing in the Creator organization."""

from alembic import op
import sqlalchemy as sa


revision = "0036_scout_telegram_reporting"
down_revision = "0035_scout_source_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("product_organizations", sa.Column("telegram_report_recipient", sa.String(160), nullable=True))
    op.add_column("product_organizations", sa.Column("telegram_report_profile_id", sa.String(36), nullable=True))


def downgrade() -> None:
    op.drop_column("product_organizations", "telegram_report_profile_id")
    op.drop_column("product_organizations", "telegram_report_recipient")
