"""Store verified legal details for Constructive organizations."""

from alembic import op
import sqlalchemy as sa


revision = "0042_constructive_organization_details"
down_revision = "0041_product_cycle_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("constructive_organizations", sa.Column("legal_name", sa.String(300), nullable=True))
    op.add_column("constructive_organizations", sa.Column("inn", sa.String(12), nullable=True))
    op.add_column("constructive_organizations", sa.Column("registration_number", sa.String(15), nullable=True))
    op.add_column("constructive_organizations", sa.Column("legal_address", sa.String(300), nullable=True))
    op.add_column("constructive_organizations", sa.Column("director_name", sa.String(300), nullable=True))
    op.add_column("constructive_organizations", sa.Column("registry_source_url", sa.String(800), nullable=True))
    op.add_column("constructive_organizations", sa.Column("registry_checked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    for name in ("registry_checked_at", "registry_source_url", "director_name", "legal_address", "registration_number", "inn", "legal_name"):
        op.drop_column("constructive_organizations", name)
