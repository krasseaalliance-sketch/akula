"""Add ProMan report lifecycle and version lineage metadata."""

import sqlalchemy as sa
from alembic import op


revision = "0077_proman_report_versions"
down_revision = "0076_core_dry_run_scheduler"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Nullable report_key keeps historical messages readable when their
    # context is insufficient to identify a logical report safely.  The
    # unique index uses active_report_key, which is cleared when a correction
    # supersedes an accepted version; multiple historical NULLs are allowed.
    with op.batch_alter_table("constructive_asmet_messages", recreate="always") as batch_op:
        batch_op.add_column(sa.Column("report_key", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("active_report_key", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("report_version", sa.Integer(), nullable=False, server_default="1"))
        batch_op.add_column(sa.Column("supersedes_message_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("report_stage", sa.String(length=20), nullable=False, server_default="RECEIVED"))
        batch_op.add_column(sa.Column("is_active_version", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("normalized_rows", sa.JSON(), nullable=True))
        batch_op.create_index("ix_constructive_asmet_messages_report_key", ["report_key"])
        batch_op.create_index("ix_constructive_asmet_messages_supersedes_message_id", ["supersedes_message_id"])
        batch_op.create_index("ix_constructive_asmet_messages_report_stage", ["report_stage"])
        batch_op.create_index("ix_constructive_asmet_messages_is_active_version", ["is_active_version"])
        batch_op.create_index(
            "uq_constructive_asmet_active_report",
            ["organization_id", "external_chat_id", "active_report_key"],
            unique=True,
        )


def downgrade() -> None:
    raise NotImplementedError("ProMan report lineage is append-oriented and must not be downgraded destructively")
