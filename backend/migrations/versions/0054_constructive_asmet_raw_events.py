"""Capture MAX webhook envelopes before classification."""

from alembic import op
import sqlalchemy as sa

revision = "0054_constructive_asmet_raw_events"
down_revision = "0053_constructive_chat_work_hours"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_asmet_raw_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_fingerprint", sa.String(64), nullable=False),
        sa.Column("update_type", sa.String(80), nullable=False, server_default="unknown"),
        sa.Column("external_chat_id", sa.String(200), nullable=True),
        sa.Column("external_message_id", sa.String(200), nullable=True),
        sa.Column("external_sender_id", sa.String(200), nullable=True),
        sa.Column("external_sender_name", sa.String(255), nullable=True),
        sa.Column("external_sender_is_bot", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("reply_to_external_id", sa.String(200), nullable=True),
        sa.Column("attachments", sa.JSON(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("handling_status", sa.String(32), nullable=False, server_default="RECEIVED"),
        sa.Column("handling_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    for column in (
        "organization_id", "event_fingerprint", "update_type", "external_chat_id",
        "external_message_id", "external_sender_id", "handling_status",
    ):
        op.create_index(f"ix_constructive_asmet_raw_events_{column}", "constructive_asmet_raw_events", [column], unique=column == "event_fingerprint")


def downgrade() -> None:
    for column in (
        "handling_status", "external_sender_id", "external_message_id", "external_chat_id",
        "update_type", "event_fingerprint", "organization_id",
    ):
        op.drop_index(f"ix_constructive_asmet_raw_events_{column}", table_name="constructive_asmet_raw_events")
    op.drop_table("constructive_asmet_raw_events")
