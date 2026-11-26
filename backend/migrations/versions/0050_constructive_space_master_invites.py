"""Make Master invitations belong to a Constructive space, not a company."""

from alembic import op
import sqlalchemy as sa


revision = "0050_constructive_space_master_invites"
down_revision = "0049_constructive_unbound_space"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("constructive_cabinet_invites") as batch:
        batch.alter_column("organization_id", existing_type=sa.String(length=36), nullable=True)
        batch.alter_column("expires_at", existing_type=sa.DateTime(), nullable=True)
    with op.batch_alter_table("constructive_asmet_messages") as batch:
        batch.alter_column("organization_id", existing_type=sa.String(length=36), nullable=True)

    bind = op.get_bind()
    bind.execute(sa.text(
        "UPDATE constructive_cabinet_invites "
        "SET organization_id = NULL, expires_at = NULL WHERE role = 'MASTER'"
    ))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text(
        "SELECT 1 FROM constructive_cabinet_invites "
        "WHERE organization_id IS NULL OR expires_at IS NULL LIMIT 1"
    )).first() is not None:
        raise RuntimeError("Cannot downgrade while space-level or non-expiring Master invites exist")
    if bind.execute(sa.text(
        "SELECT 1 FROM constructive_asmet_messages WHERE organization_id IS NULL LIMIT 1"
    )).first() is not None:
        raise RuntimeError("Cannot downgrade while space-level ASmeT messages exist")
    with op.batch_alter_table("constructive_asmet_messages") as batch:
        batch.alter_column("organization_id", existing_type=sa.String(length=36), nullable=False)
    with op.batch_alter_table("constructive_cabinet_invites") as batch:
        batch.alter_column("expires_at", existing_type=sa.DateTime(), nullable=False)
        batch.alter_column("organization_id", existing_type=sa.String(length=36), nullable=False)
