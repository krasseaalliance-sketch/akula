"""Store a separately supplied address without treating it as registry data."""

from alembic import op
import sqlalchemy as sa


revision = "0045_constructive_manual_address"
down_revision = "0044_constructive_ip_profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("constructive_organizations", sa.Column("manual_address", sa.String(300), nullable=True))


def downgrade() -> None:
    op.drop_column("constructive_organizations", "manual_address")
