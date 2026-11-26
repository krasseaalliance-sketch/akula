"""Add auditable MAX replay batches, attempts, and discrepancies."""

from alembic import op
import sqlalchemy as sa


revision = "0056_constructive_asmet_safe_replay"
down_revision = "0055_constructive_object_coordinates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_asmet_replay_batches",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id"), nullable=False),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id"), nullable=False),
        sa.Column("initiated_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("preview_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("parser_version", sa.String(80), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="RUNNING"),
        sa.Column("messages_scanned", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("entries_created", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("entries_unchanged", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("discrepancies_created", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicates_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("hours_delta", sa.Float(), nullable=False, server_default="0"),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    for column in ("space_id", "organization_id", "initiated_by", "preview_hash", "status"):
        op.create_index(f"ix_constructive_asmet_replay_batches_{column}", "constructive_asmet_replay_batches", [column], unique=column == "preview_hash")

    op.create_table(
        "constructive_asmet_processing_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("replay_batch_id", sa.String(36), sa.ForeignKey("constructive_asmet_replay_batches.id", ondelete="SET NULL"), nullable=True),
        sa.Column("raw_event_id", sa.String(36), nullable=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id"), nullable=False),
        sa.Column("external_chat_id", sa.String(200), nullable=False),
        sa.Column("external_message_id", sa.String(200), nullable=False),
        sa.Column("parser_version", sa.String(80), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    for column in ("replay_batch_id", "raw_event_id", "organization_id", "external_chat_id", "external_message_id", "outcome"):
        op.create_index(f"ix_constructive_asmet_processing_attempts_{column}", "constructive_asmet_processing_attempts", [column])

    op.create_table(
        "constructive_asmet_replay_discrepancies",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("replay_batch_id", sa.String(36), sa.ForeignKey("constructive_asmet_replay_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id"), nullable=False),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id"), nullable=False),
        sa.Column("source_chat_id", sa.String(200), nullable=False),
        sa.Column("source_message_id", sa.String(200), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("discrepancy_type", sa.String(48), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("current_rows", sa.JSON(), nullable=False),
        sa.Column("proposed_rows", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(24), nullable=False, server_default="OPEN"),
        sa.Column("decision", sa.String(32), nullable=True),
        sa.Column("decided_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("source_chat_id", "source_message_id", "discrepancy_type", name="uq_constructive_asmet_replay_discrepancy_source_type"),
    )
    for column in ("replay_batch_id", "space_id", "organization_id", "source_chat_id", "source_message_id", "discrepancy_type", "severity", "review_status"):
        op.create_index(f"ix_constructive_asmet_replay_discrepancies_{column}", "constructive_asmet_replay_discrepancies", [column])

    with op.batch_alter_table("constructive_work_hour_entries") as batch:
        batch.add_column(sa.Column("replay_batch_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_constructive_work_hour_replay_batch", "constructive_asmet_replay_batches", ["replay_batch_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_constructive_work_hour_entries_replay_batch_id", ["replay_batch_id"])


def downgrade() -> None:
    with op.batch_alter_table("constructive_work_hour_entries") as batch:
        batch.drop_index("ix_constructive_work_hour_entries_replay_batch_id")
        batch.drop_constraint("fk_constructive_work_hour_replay_batch", type_="foreignkey")
        batch.drop_column("replay_batch_id")
    for column in ("review_status", "severity", "discrepancy_type", "source_message_id", "source_chat_id", "organization_id", "space_id", "replay_batch_id"):
        op.drop_index(f"ix_constructive_asmet_replay_discrepancies_{column}", table_name="constructive_asmet_replay_discrepancies")
    op.drop_table("constructive_asmet_replay_discrepancies")
    for column in ("outcome", "external_message_id", "external_chat_id", "organization_id", "raw_event_id", "replay_batch_id"):
        op.drop_index(f"ix_constructive_asmet_processing_attempts_{column}", table_name="constructive_asmet_processing_attempts")
    op.drop_table("constructive_asmet_processing_attempts")
    for column in ("status", "preview_hash", "initiated_by", "organization_id", "space_id"):
        op.drop_index(f"ix_constructive_asmet_replay_batches_{column}", table_name="constructive_asmet_replay_batches")
    op.drop_table("constructive_asmet_replay_batches")
