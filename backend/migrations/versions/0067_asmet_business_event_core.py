"""Add the ASmeT business event store linked to existing MAX envelopes."""

from alembic import op
import sqlalchemy as sa


revision = "0067_asmet_business_event_core"
down_revision = "0066_asmet_vision_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "asmet_source_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("platform", sa.String(24), nullable=False, server_default="MAX"),
        sa.Column("raw_event_id", sa.String(36), sa.ForeignKey("constructive_asmet_raw_events.id", ondelete="SET NULL"), nullable=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chat_id", sa.String(200), nullable=False),
        sa.Column("message_id", sa.String(200), nullable=False),
        sa.Column("sender_id", sa.String(200), nullable=True),
        sa.Column("source_created_at", sa.DateTime(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("platform", "chat_id", "message_id", name="uq_asmet_source_event_identity"),
        sa.UniqueConstraint("raw_event_id", name="uq_asmet_source_event_raw_event"),
    )
    op.create_index("ix_asmet_source_events_organization_id", "asmet_source_events", ["organization_id"])

    op.create_table(
        "asmet_event_extractions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_event_id", sa.String(36), sa.ForeignKey("asmet_source_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_event_id", sa.String(36), sa.ForeignKey("constructive_asmet_raw_events.id", ondelete="SET NULL"), nullable=True),
        sa.Column("extractor_version", sa.String(80), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("extracted_entities_json", sa.JSON(), nullable=False),
        sa.Column("llm_metadata", sa.JSON(), nullable=True),
        sa.Column("validation_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("source_event_id", "extractor_version", "revision", name="uq_asmet_extraction_source_version"),
    )
    op.create_index("ix_asmet_event_extractions_source_event_id", "asmet_event_extractions", ["source_event_id"])
    op.create_index("ix_asmet_event_extractions_raw_event_id", "asmet_event_extractions", ["raw_event_id"])
    op.create_index("ix_asmet_event_extractions_event_type", "asmet_event_extractions", ["event_type"])

    op.create_table(
        "asmet_business_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_event_id", sa.String(36), sa.ForeignKey("asmet_source_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_id", sa.String(36), sa.ForeignKey("asmet_event_extractions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("event_date_source", sa.String(24), nullable=False, server_default="UNKNOWN"),
        sa.Column("status", sa.String(24), nullable=False, server_default="EXTRACTED"),
        sa.Column("review_reason", sa.String(120), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("extraction_id", "event_index", name="uq_asmet_business_event_extraction_index"),
    )
    for column in ("source_event_id", "extraction_id", "event_type", "event_date", "status"):
        op.create_index(f"ix_asmet_business_events_{column}", "asmet_business_events", [column])

    op.create_table(
        "asmet_business_event_entities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("business_event_id", sa.String(36), sa.ForeignKey("asmet_business_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("raw_value", sa.String(500), nullable=False),
        sa.Column("resolved_id", sa.String(36), nullable=True),
        sa.Column("candidate_ids", sa.JSON(), nullable=False),
        sa.Column("resolution_status", sa.String(24), nullable=False, server_default="UNRESOLVED"),
        sa.Column("resolution_method", sa.String(80), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("business_event_id", "entity_type", "entity_index", name="uq_asmet_event_entity_position"),
    )
    for column in ("business_event_id", "entity_type", "resolution_status"):
        op.create_index(f"ix_asmet_business_event_entities_{column}", "asmet_business_event_entities", [column])

    op.create_table(
        "asmet_event_resolution_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("business_event_id", sa.String(36), sa.ForeignKey("asmet_business_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("raw_value", sa.String(500), nullable=False),
        sa.Column("candidate_id", sa.String(36), nullable=True),
        sa.Column("method", sa.String(80), nullable=False),
        sa.Column("score", sa.Numeric(6, 5), nullable=True),
        sa.Column("result", sa.String(24), nullable=False),
        sa.Column("resolver_version", sa.String(80), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    for column in ("business_event_id", "entity_type", "candidate_id", "result"):
        op.create_index(f"ix_asmet_event_resolution_attempts_{column}", "asmet_event_resolution_attempts", [column])

    op.create_table(
        "asmet_event_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("business_event_id", sa.String(36), sa.ForeignKey("asmet_business_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("previous_status", sa.String(24), nullable=False),
        sa.Column("new_status", sa.String(24), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    for column in ("business_event_id", "actor_user_id"):
        op.create_index(f"ix_asmet_event_decisions_{column}", "asmet_event_decisions", [column])

    op.create_table(
        "asmet_business_facts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("business_event_id", sa.String(36), sa.ForeignKey("asmet_business_events.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("fact_type", sa.String(40), nullable=False),
        sa.Column("target_type", sa.String(80), nullable=False),
        sa.Column("target_id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("business_event_id", "fact_type", "target_type", "target_id", name="uq_asmet_business_fact_target"),
    )
    for column in ("business_event_id", "fact_type"):
        op.create_index(f"ix_asmet_business_facts_{column}", "asmet_business_facts", [column])


def downgrade() -> None:
    bind = op.get_bind()
    for table in (
        "asmet_source_events",
        "asmet_event_extractions",
        "asmet_business_events",
        "asmet_business_event_entities",
        "asmet_event_resolution_attempts",
        "asmet_event_decisions",
        "asmet_business_facts",
    ):
        if bind.scalar(sa.text(f"SELECT COUNT(*) FROM {table}")):
            raise RuntimeError("ASMET_EVENT_STORE_NOT_EMPTY")
    for table, columns in (
        ("asmet_business_facts", ("fact_type", "business_event_id")),
        ("asmet_event_decisions", ("actor_user_id", "business_event_id")),
        ("asmet_event_resolution_attempts", ("result", "candidate_id", "entity_type", "business_event_id")),
        ("asmet_business_event_entities", ("resolution_status", "entity_type", "business_event_id")),
        ("asmet_business_events", ("status", "event_date", "event_type", "extraction_id", "source_event_id")),
        ("asmet_event_extractions", ("event_type", "raw_event_id", "source_event_id")),
    ):
        for column in columns:
            op.drop_index(f"ix_{table}_{column}", table_name=table)
    op.drop_index("ix_asmet_source_events_organization_id", table_name="asmet_source_events")
    for table in (
        "asmet_business_facts",
        "asmet_event_decisions",
        "asmet_event_resolution_attempts",
        "asmet_business_event_entities",
        "asmet_business_events",
        "asmet_event_extractions",
        "asmet_source_events",
    ):
        op.drop_table(table)
