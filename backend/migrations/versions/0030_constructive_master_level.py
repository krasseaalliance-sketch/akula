"""Add an explicit level marker for the single Master 0 designation."""

from alembic import op
import sqlalchemy as sa


revision = "0030_constructive_master_level"
down_revision = "0029_constructive_cabinet_order"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "constructive_cabinets",
        sa.Column("master_level", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("constructive_cabinets", "master_level")
