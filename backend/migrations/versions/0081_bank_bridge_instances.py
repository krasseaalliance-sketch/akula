"""Track Bridge installations and support explicit remote revocation.

The raw instance key is never stored.  The application sends it over the
existing HTTPS bridge endpoint and the server stores only its SHA-256 digest.
"""

import sqlalchemy as sa
from alembic import op


revision = "0081_bank_bridge_instances"
down_revision = "0080_bank_bridge_card_owner"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_bank_bridge_instances",
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("instance_key_hash", sa.String(length=64), nullable=False),
        sa.Column("device_id", sa.String(length=128), nullable=False),
        sa.Column("download_audit_id", sa.String(length=36), nullable=True),
        sa.Column("organization_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("revoke_reason", sa.String(length=300), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["constructive_organizations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_key_hash", name="uq_constructive_bank_bridge_instance_key"),
    )
    op.create_index(
        "ix_constructive_bank_bridge_instance_key_hash",
        "constructive_bank_bridge_instances",
        ["instance_key_hash"],
        unique=True,
    )
    op.create_index(
        "ix_constructive_bank_bridge_instance_device",
        "constructive_bank_bridge_instances",
        ["device_id"],
    )
    op.create_index(
        "ix_constructive_bank_bridge_instance_status",
        "constructive_bank_bridge_instances",
        ["status"],
    )
    op.create_index(
        "ix_constructive_bank_bridge_instance_download_audit",
        "constructive_bank_bridge_instances",
        ["download_audit_id"],
    )
    op.create_index(
        "ix_constructive_bank_bridge_instance_organization",
        "constructive_bank_bridge_instances",
        ["organization_id"],
    )
    op.create_index(
        "ix_constructive_bank_bridge_instance_last_seen",
        "constructive_bank_bridge_instances",
        ["last_seen_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_constructive_bank_bridge_instance_last_seen", table_name="constructive_bank_bridge_instances")
    op.drop_index("ix_constructive_bank_bridge_instance_organization", table_name="constructive_bank_bridge_instances")
    op.drop_index("ix_constructive_bank_bridge_instance_download_audit", table_name="constructive_bank_bridge_instances")
    op.drop_index("ix_constructive_bank_bridge_instance_status", table_name="constructive_bank_bridge_instances")
    op.drop_index("ix_constructive_bank_bridge_instance_device", table_name="constructive_bank_bridge_instances")
    op.drop_index("ix_constructive_bank_bridge_instance_key_hash", table_name="constructive_bank_bridge_instances")
    op.drop_table("constructive_bank_bridge_instances")
