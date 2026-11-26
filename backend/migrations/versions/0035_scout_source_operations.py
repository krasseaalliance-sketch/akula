"""Add the durable public Scout source-operation layer."""

from alembic import op
import sqlalchemy as sa


revision = "0035_scout_source_operations"
down_revision = "0034_scout_pioneer_cabinet"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scout_source_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("platform", sa.String(32), nullable=False),
        sa.Column("object_kind", sa.String(40), nullable=False),
        sa.Column("canonical_url", sa.String(1000), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("registry_entry_id", sa.Integer(), sa.ForeignKey("scout_source_registry_entries.registry_id")),
        sa.Column("market", sa.String(160)), sa.Column("region", sa.String(200)),
        sa.Column("territory", sa.String(200)), sa.Column("language", sa.String(200)),
        sa.Column("category", sa.String(160)),
        sa.Column("status", sa.String(40), nullable=False, server_default="UNVERIFIED"),
        sa.Column("access_status", sa.String(40), nullable=False, server_default="PUBLIC_REVIEW"),
        sa.Column("requires_permission", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("permission_ref", sa.String(300)),
        sa.Column("activity_status", sa.String(32), nullable=False, server_default="UNKNOWN"),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("risk", sa.String(20), nullable=False, server_default="UNKNOWN"),
        sa.Column("score_breakdown", sa.JSON(), nullable=False),
        sa.Column("first_observed_at", sa.DateTime()), sa.Column("last_observed_at", sa.DateTime()),
        sa.Column("last_publication_at", sa.DateTime()), sa.Column("evidence", sa.Text()),
        sa.Column("evidence_url", sa.String(1000)), sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint("platform", "object_kind", "canonical_url", name="uq_scout_source_identity"),
    )
    op.create_table(
        "scout_source_aliases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_id", sa.String(36), sa.ForeignKey("scout_source_records.id"), nullable=False),
        sa.Column("platform", sa.String(32), nullable=False),
        sa.Column("normalized_url", sa.String(1000), nullable=False),
        sa.Column("original_url", sa.String(1000), nullable=False),
        sa.UniqueConstraint("platform", "normalized_url", name="uq_scout_source_alias"),
    )
    op.create_table(
        "scout_source_discovery_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id")),
        sa.Column("status", sa.String(32), nullable=False, server_default="RUNNING"),
        sa.Column("providers", sa.JSON(), nullable=False), sa.Column("counters", sa.JSON(), nullable=False),
        sa.Column("errors", sa.JSON(), nullable=False), sa.Column("report", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime()),
    )
    op.create_table(
        "scout_source_observations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_id", sa.String(36), sa.ForeignKey("scout_source_records.id"), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("scout_source_discovery_runs.id"), nullable=False),
        sa.Column("publication_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("commercial_request_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_publication_at", sa.DateTime()), sa.Column("activity_status", sa.String(32), nullable=False, server_default="UNKNOWN"),
        sa.Column("public_metrics", sa.JSON(), nullable=False), sa.Column("evidence", sa.Text()),
        sa.Column("evidence_url", sa.String(1000)), sa.Column("error_code", sa.String(80)),
        sa.Column("observed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("source_id", "run_id", name="uq_scout_source_observation"),
    )
    op.create_table(
        "scout_source_candidates",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("scout_source_discovery_runs.id"), nullable=False),
        sa.Column("source_id", sa.String(36), sa.ForeignKey("scout_source_records.id")),
        sa.Column("platform", sa.String(32), nullable=False), sa.Column("object_kind", sa.String(40), nullable=False, server_default="SEARCH_RESULT"),
        sa.Column("original_url", sa.String(1000), nullable=False), sa.Column("normalized_url", sa.String(1000), nullable=False),
        sa.Column("title", sa.String(300), nullable=False), sa.Column("provider", sa.String(80), nullable=False),
        sa.Column("query", sa.String(500)), sa.Column("status", sa.String(40), nullable=False, server_default="UNVERIFIED"),
        sa.Column("evidence", sa.Text()), sa.Column("evidence_url", sa.String(1000)), sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint("platform", "normalized_url", name="uq_scout_source_candidate"),
    )
    op.create_table(
        "product_campaign_source_matches",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("product_campaigns.id"), nullable=False),
        sa.Column("source_id", sa.String(36), sa.ForeignKey("scout_source_records.id"), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("scout_source_discovery_runs.id")),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"), sa.Column("lead_probability", sa.Float(), nullable=False, server_default="0"),
        sa.Column("recommendation", sa.String(32), nullable=False, server_default="REVIEW"), sa.Column("reasons", sa.JSON(), nullable=False),
        sa.UniqueConstraint("campaign_id", "source_id", name="uq_product_campaign_source_match"),
    )
    for table, columns in {
        "scout_source_records": ("platform", "status", "activity_status", "registry_entry_id"),
        "scout_source_aliases": ("source_id",),
        "scout_source_discovery_runs": ("workspace_id", "status"),
        "scout_source_observations": ("source_id", "run_id"),
        "scout_source_candidates": ("run_id", "source_id", "status"),
        "product_campaign_source_matches": ("campaign_id", "source_id", "run_id"),
    }.items():
        for column in columns:
            op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade() -> None:
    for table, columns in {
        "product_campaign_source_matches": ("campaign_id", "source_id", "run_id"),
        "scout_source_candidates": ("run_id", "source_id", "status"),
        "scout_source_observations": ("source_id", "run_id"),
        "scout_source_discovery_runs": ("workspace_id", "status"),
        "scout_source_aliases": ("source_id",),
        "scout_source_records": ("platform", "status", "activity_status", "registry_entry_id"),
    }.items():
        for column in columns:
            op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_table(table)
