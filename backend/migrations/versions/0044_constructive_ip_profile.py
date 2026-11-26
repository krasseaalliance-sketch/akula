"""Store public registration location and activity for Constructive sole proprietors."""

from alembic import op
import sqlalchemy as sa


revision = "0044_constructive_ip_profile"
down_revision = "0043_constructive_independent_registries"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("constructive_organizations", sa.Column("registration_location", sa.String(300), nullable=True))
    op.add_column("constructive_organizations", sa.Column("registration_date", sa.Date(), nullable=True))
    op.add_column("constructive_organizations", sa.Column("primary_activity", sa.String(500), nullable=True))
    op.add_column("constructive_organizations", sa.Column("primary_okved", sa.String(16), nullable=True))


def downgrade() -> None:
    for name in ("primary_okved", "primary_activity", "registration_date", "registration_location"):
        op.drop_column("constructive_organizations", name)
