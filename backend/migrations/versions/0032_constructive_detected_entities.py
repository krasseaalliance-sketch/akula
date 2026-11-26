"""Persist people and object candidates detected in ASmeT source messages."""

from alembic import op
import sqlalchemy as sa


revision = "0032_constructive_detected_entities"
down_revision = "0031_personal_master_level"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_detected_entities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id"), nullable=False),
        sa.Column("entity_type", sa.String(16), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("normalized_name", sa.String(255), nullable=False),
        sa.Column("source_chat_id", sa.String(200), nullable=False),
        sa.Column("sample_message_id", sa.String(200), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="PENDING"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "entity_type", "normalized_name", name="uq_constructive_detected_entity"),
    )
    op.create_index("ix_constructive_detected_entities_organization_id", "constructive_detected_entities", ["organization_id"])
    op.create_index("ix_constructive_detected_entities_entity_type", "constructive_detected_entities", ["entity_type"])
    op.create_index("ix_constructive_detected_entities_source_chat_id", "constructive_detected_entities", ["source_chat_id"])


def downgrade() -> None:
    op.drop_index("ix_constructive_detected_entities_source_chat_id", table_name="constructive_detected_entities")
    op.drop_index("ix_constructive_detected_entities_entity_type", table_name="constructive_detected_entities")
    op.drop_index("ix_constructive_detected_entities_organization_id", table_name="constructive_detected_entities")
    op.drop_table("constructive_detected_entities")
