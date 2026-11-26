"""Store idempotent ASmeT Android bank bridge events."""

import sqlalchemy as sa
from alembic import op


revision = "0079_constructive_bank_bridge_events"
down_revision = "0078_proman_max_delivery_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_bank_bridge_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("event_id", sa.String(128), nullable=False),
        sa.Column("device_id", sa.String(128), nullable=False),
        sa.Column("source_package", sa.String(255), nullable=False),
        sa.Column("is_test", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("card_last4", sa.String(4), nullable=True),
        sa.Column("amount_minor", sa.Integer(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="RUB"),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("event_id", name="uq_constructive_bank_bridge_event_id"),
    )
    op.create_index("ix_constructive_bank_bridge_events_event_id", "constructive_bank_bridge_events", ["event_id"])
    op.create_index("ix_constructive_bank_bridge_events_device_id", "constructive_bank_bridge_events", ["device_id"])
    op.create_index("ix_constructive_bank_bridge_events_occurred_at", "constructive_bank_bridge_events", ["occurred_at"])
    op.create_index("ix_constructive_bank_bridge_events_received_at", "constructive_bank_bridge_events", ["received_at"])
    op.create_index("ix_constructive_bank_bridge_device_received", "constructive_bank_bridge_events", ["device_id", "received_at"])


def downgrade() -> None:
    op.drop_index("ix_constructive_bank_bridge_device_received", table_name="constructive_bank_bridge_events")
    op.drop_index("ix_constructive_bank_bridge_events_received_at", table_name="constructive_bank_bridge_events")
    op.drop_index("ix_constructive_bank_bridge_events_occurred_at", table_name="constructive_bank_bridge_events")
    op.drop_index("ix_constructive_bank_bridge_events_device_id", table_name="constructive_bank_bridge_events")
    op.drop_index("ix_constructive_bank_bridge_events_event_id", table_name="constructive_bank_bridge_events")
    op.drop_table("constructive_bank_bridge_events")
