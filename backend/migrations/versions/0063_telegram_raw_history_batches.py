"""Persist resumable Telegram RAW history batches and source metadata."""

from alembic import op
import sqlalchemy as sa


revision = "0063_telegram_raw_history_batches"
down_revision = "0062_constructive_object_economics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("telegram_message_records"):
        raise RuntimeError("Cannot add RAW_HISTORY metadata without telegram_message_records")

    if not inspector.has_table("telegram_sync_batches"):
        op.create_table(
            "telegram_sync_batches",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("integration_account_id", sa.String(36), sa.ForeignKey("integration_accounts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("dialog_id", sa.String(36), sa.ForeignKey("telegram_dialogs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("external_dialog_id", sa.String(200), nullable=False),
            sa.Column("sync_type", sa.String(32), nullable=False, server_default="RAW_HISTORY"),
            sa.Column("status", sa.String(24), nullable=False, server_default="RUNNING"),
            sa.Column("started_at", sa.DateTime(), nullable=False),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("first_message_at", sa.DateTime(), nullable=True),
            sa.Column("last_message_at", sa.DateTime(), nullable=True),
            sa.Column("fetched", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("inserted", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("updated", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duplicates", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("errors", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error_details", sa.JSON(), nullable=True),
            sa.Column("checkpoint_before_message_id", sa.String(200), nullable=True),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    sync_batch_indexes = (
        ("ix_telegram_sync_batches_workspace_id", "workspace_id"),
        ("ix_telegram_sync_batches_integration_account_id", "integration_account_id"),
        ("ix_telegram_sync_batches_dialog_id", "dialog_id"),
        ("ix_telegram_sync_batches_external_dialog_id", "external_dialog_id"),
        ("ix_telegram_sync_batches_status", "status"),
    )
    for index_name, column_name in sync_batch_indexes:
        inspector = sa.inspect(bind)
        existing_indexes = {index["name"] for index in inspector.get_indexes("telegram_sync_batches")}
        if index_name not in existing_indexes:
            op.create_index(index_name, "telegram_sync_batches", [column_name])

    message_columns = {column["name"] for column in sa.inspect(bind).get_columns("telegram_message_records")}
    message_additions = (
        sa.Column("forwarded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("forwarded_metadata", sa.JSON(), nullable=True),
        sa.Column("service_message", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("raw_metadata", sa.JSON(), nullable=True),
        sa.Column("sync_batch_id", sa.String(36), sa.ForeignKey("telegram_sync_batches.id", ondelete="SET NULL"), nullable=True),
    )
    for column in message_additions:
        if column.name not in message_columns:
            op.add_column("telegram_message_records", column)
            message_columns.add(column.name)

    existing_message_indexes = {
        index["name"] for index in sa.inspect(bind).get_indexes("telegram_message_records")
    }
    if "ix_telegram_message_records_sync_batch_id" not in existing_message_indexes:
        op.create_index("ix_telegram_message_records_sync_batch_id", "telegram_message_records", ["sync_batch_id"])


def downgrade() -> None:
    # This revision may adopt columns/tables created by earlier ORM-driven
    # schema creation. Their provenance cannot be distinguished reliably at
    # downgrade time, so dropping them could delete pre-existing data/schema.
    # Keep the additive schema; a later upgrade safely reuses it.
    pass
