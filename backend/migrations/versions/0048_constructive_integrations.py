"""Keep Constructive source evidence and integration bindings independently."""

from uuid import uuid4

from alembic import op
import sqlalchemy as sa


revision = "0048_constructive_integrations"
down_revision = "0047_auth_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Task 1: preserve every detection source and scope accepted objects.
    op.create_table(
        "constructive_detected_entity_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("entity_id", sa.String(36), sa.ForeignKey("constructive_detected_entities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(16), nullable=False),
        sa.Column("source_chat_id", sa.String(200), nullable=False),
        sa.Column("source_message_id", sa.String(200), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("entity_id", "source_type", "source_chat_id", "source_message_id", name="uq_constructive_detected_entity_evidence_source"),
    )
    for column in ("entity_id", "organization_id", "source_type", "source_chat_id"):
        op.create_index(f"ix_constructive_detected_entity_evidence_{column}", "constructive_detected_entity_evidence", [column])

    connection = op.get_bind()
    legacy = sa.table(
        "constructive_detected_entities",
        sa.column("id", sa.String(36)),
        sa.column("organization_id", sa.String(36)),
        sa.column("source_chat_id", sa.String(200)),
        sa.column("sample_message_id", sa.String(200)),
        sa.column("first_seen_at", sa.DateTime()),
        sa.column("last_seen_at", sa.DateTime()),
    )
    evidence = sa.table(
        "constructive_detected_entity_evidence",
        sa.column("id", sa.String(36)),
        sa.column("entity_id", sa.String(36)),
        sa.column("organization_id", sa.String(36)),
        sa.column("source_type", sa.String(16)),
        sa.column("source_chat_id", sa.String(200)),
        sa.column("source_message_id", sa.String(200)),
        sa.column("first_seen_at", sa.DateTime()),
        sa.column("last_seen_at", sa.DateTime()),
    )
    # Before this migration candidates came from MAX; preserve their recorded sample.
    for row in connection.execute(sa.select(legacy)).mappings():
        connection.execute(evidence.insert().values(
            id=str(uuid4()), entity_id=row["id"], organization_id=row["organization_id"],
            source_type="MAX", source_chat_id=row["source_chat_id"], source_message_id=row["sample_message_id"],
            first_seen_at=row["first_seen_at"], last_seen_at=row["last_seen_at"],
        ))

    with op.batch_alter_table("constructive_objects") as batch:
        batch.drop_constraint("uq_constructive_objects_normalized_name", type_="unique")
        batch.create_unique_constraint("uq_constructive_objects_organization_normalized_name", ["organization_id", "normalized_name"])

    op.create_table(
        "constructive_max_link_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    for column in ("organization_id", "user_id", "expires_at"):
        op.create_index(f"ix_constructive_max_link_challenges_{column}", "constructive_max_link_challenges", [column])

    op.create_table(
        "constructive_max_bindings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("max_user_id", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_constructive_max_bindings_member"),
        sa.UniqueConstraint("organization_id", "max_user_id", name="uq_constructive_max_bindings_sender"),
    )
    for column in ("organization_id", "user_id"):
        op.create_index(f"ix_constructive_max_bindings_{column}", "constructive_max_bindings", [column])
    # Legacy audit contains only a masked MAX ID. Matching four trailing
    # digits cannot prove identity, so historical users must self-pair.


def downgrade() -> None:
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM constructive_max_bindings LIMIT 1")).first() is not None:
        raise RuntimeError("Cannot downgrade while Constructive MAX bindings exist; preserve or revoke them first")
    duplicate = connection.execute(sa.text(
        "SELECT normalized_name FROM constructive_objects WHERE normalized_name IS NOT NULL "
        "GROUP BY normalized_name HAVING COUNT(*) > 1 LIMIT 1"
    )).first()
    if duplicate is not None:
        raise RuntimeError("Cannot restore global object-name uniqueness while names repeat across organizations")
    for column in ("user_id", "organization_id"):
        op.drop_index(f"ix_constructive_max_bindings_{column}", table_name="constructive_max_bindings")
    op.drop_table("constructive_max_bindings")
    for column in ("expires_at", "user_id", "organization_id"):
        op.drop_index(f"ix_constructive_max_link_challenges_{column}", table_name="constructive_max_link_challenges")
    op.drop_table("constructive_max_link_challenges")
    with op.batch_alter_table("constructive_objects") as batch:
        batch.drop_constraint("uq_constructive_objects_organization_normalized_name", type_="unique")
        batch.create_unique_constraint("uq_constructive_objects_normalized_name", ["normalized_name"])
    for column in ("source_chat_id", "source_type", "organization_id", "entity_id"):
        op.drop_index(f"ix_constructive_detected_entity_evidence_{column}", table_name="constructive_detected_entity_evidence")
    op.drop_table("constructive_detected_entity_evidence")
