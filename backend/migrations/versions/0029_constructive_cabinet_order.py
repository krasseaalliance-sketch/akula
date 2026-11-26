"""Keep a creator's Constructive organizations in an explicit order."""

from alembic import op
import sqlalchemy as sa


revision = "0029_constructive_cabinet_order"
down_revision = "0028_user_password_setup_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "constructive_cabinets",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("constructive_cabinets", "sort_order")
