"""Add Core client registry, manual payment state and Bridge ownership."""

import sqlalchemy as sa
from alembic import op


revision = "0082_core_client_registry"
down_revision = "0081_bank_bridge_instances"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "core_clients",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("constructive_organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("client_key", sa.String(120), nullable=False),
        sa.Column("display_name", sa.String(240), nullable=False),
        sa.Column("tariff_name", sa.String(160), nullable=True),
        sa.Column("tariff_amount_minor", sa.Integer(), nullable=True),
        sa.Column("tariff_currency", sa.String(3), nullable=False, server_default="RUB"),
        sa.Column("card_limit", sa.Integer(), nullable=True),
        sa.Column("card_limit_set_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("payment_status", sa.String(20), nullable=False, server_default="UNKNOWN"),
        sa.Column("suspended_at", sa.DateTime(), nullable=True),
        sa.Column("suspension_reason", sa.Text(), nullable=True),
        sa.Column("payment_recorded_at", sa.DateTime(), nullable=True),
        sa.Column("payment_recorded_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("payment_note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("workspace_id", "client_key", name="uq_core_clients_workspace_key"),
        sa.CheckConstraint("status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')", name="ck_core_clients_status"),
        sa.CheckConstraint("payment_status IN ('UNKNOWN', 'PAID', 'PAST_DUE', 'UNPAID')", name="ck_core_clients_payment_status"),
    )
    for column in ("workspace_id", "organization_id", "client_key", "status", "payment_status"):
        op.create_index(f"ix_core_clients_{column}", "core_clients", [column])

    op.create_table(
        "core_client_instructions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("client_id", sa.String(36), sa.ForeignKey("core_clients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("source_ref", sa.String(1000), nullable=True),
        sa.Column("supersedes_id", sa.String(36), sa.ForeignKey("core_client_instructions.id"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approved_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("client_id", "version", name="uq_core_client_instruction_version"),
        sa.CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')", name="ck_core_client_instructions_status"),
    )
    for column in ("workspace_id", "client_id", "version", "status"):
        op.create_index(f"ix_core_client_instructions_{column}", "core_client_instructions", [column])

    with op.batch_alter_table("constructive_bank_bridge_instances") as batch_op:
        batch_op.add_column(sa.Column("client_id", sa.String(36), nullable=True))
        batch_op.create_foreign_key(
            "fk_constructive_bank_bridge_instance_client",
            "core_clients",
            ["client_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index(
        "ix_constructive_bank_bridge_instance_client",
        "constructive_bank_bridge_instances",
        ["client_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_constructive_bank_bridge_instance_client", table_name="constructive_bank_bridge_instances")
    with op.batch_alter_table("constructive_bank_bridge_instances") as batch_op:
        batch_op.drop_constraint("fk_constructive_bank_bridge_instance_client", type_="foreignkey")
        batch_op.drop_column("client_id")
    for column in ("status", "version", "client_id", "workspace_id"):
        op.drop_index(f"ix_core_client_instructions_{column}", table_name="core_client_instructions")
    op.drop_table("core_client_instructions")
    for column in ("payment_status", "status", "client_key", "organization_id", "workspace_id"):
        op.drop_index(f"ix_core_clients_{column}", table_name="core_clients")
    op.drop_table("core_clients")
