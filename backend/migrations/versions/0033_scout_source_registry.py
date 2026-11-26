"""Add the versioned read-only Scout source catalog."""

from alembic import op
import sqlalchemy as sa


revision = "0033_scout_source_registry"
down_revision = "0032_constructive_detected_entities"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scout_source_registry_snapshots",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("version", sa.String(160), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("source_hash", sa.String(128), nullable=False),
        sa.Column("snapshot_date", sa.String(32)),
        sa.Column("source_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="IMPORTED"),
        sa.UniqueConstraint("version", name="uq_scout_source_registry_snapshot_version"),
        sa.UniqueConstraint("source_hash"),
    )
    op.create_index("ix_scout_source_registry_snapshots_version", "scout_source_registry_snapshots", ["version"])
    op.create_table(
        "scout_source_registry_entries",
        sa.Column("registry_id", sa.Integer(), primary_key=True),
        sa.Column("snapshot_id", sa.String(36), sa.ForeignKey("scout_source_registry_snapshots.id"), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("market", sa.String(160)),
        sa.Column("region", sa.String(200)),
        sa.Column("source_type", sa.String(300)),
        sa.Column("access", sa.Text()),
        sa.Column("legal_status", sa.Text()),
        sa.Column("priority", sa.String(40)),
        sa.Column("url", sa.String(1000)),
        sa.Column("source_class", sa.Text()),
        sa.Column("verification_status", sa.Text()),
        sa.Column("verified_on", sa.String(32)),
        sa.Column("comment", sa.Text()),
        sa.Column("source_level", sa.String(300)),
        sa.Column("territory", sa.String(200)),
        sa.Column("district", sa.String(200)),
        sa.Column("language", sa.String(200)),
        sa.Column("demand_signal", sa.Text()),
        sa.Column("connection_method", sa.Text()),
        sa.Column("relevant_pioneers", sa.JSON(), nullable=False),
        sa.Column("disposition", sa.String(120)),
        sa.Column("verification_url", sa.String(1000)),
        sa.Column("raw_row", sa.JSON(), nullable=False),
    )
    for column in ("snapshot_id", "market", "region", "priority", "disposition"):
        op.create_index(f"ix_scout_source_registry_entries_{column}", "scout_source_registry_entries", [column])


def downgrade() -> None:
    for column in ("snapshot_id", "market", "region", "priority", "disposition"):
        op.drop_index(f"ix_scout_source_registry_entries_{column}", table_name="scout_source_registry_entries")
    op.drop_table("scout_source_registry_entries")
    op.drop_index("ix_scout_source_registry_snapshots_version", table_name="scout_source_registry_snapshots")
    op.drop_table("scout_source_registry_snapshots")
