"""Store the explicit card-owner label sent by BANK BRIDGE."""

import sqlalchemy as sa
from alembic import op


revision = "0080_bank_bridge_card_owner"
down_revision = "0079_constructive_bank_bridge_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "constructive_bank_bridge_events",
        sa.Column("card_owner_name", sa.String(160), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("constructive_bank_bridge_events", "card_owner_name")
