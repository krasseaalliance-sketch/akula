"""Store a buyer account link separately from the source location."""

from alembic import op
import sqlalchemy as sa


revision = "0040_product_opportunity_contact_url"
down_revision = "0039_pioneer_telegram_recipient"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("product_opportunities", sa.Column("contact_url", sa.String(800), nullable=True))


def downgrade() -> None:
    op.drop_column("product_opportunities", "contact_url")
