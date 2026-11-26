"""Store separate recovery contacts for user accounts."""

import sqlalchemy as sa
from alembic import op

revision = "0027_user_recovery_contacts"
down_revision = "0026_constructive_max_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("users")}
    if "recovery_email" not in columns:
        op.add_column("users", sa.Column("recovery_email", sa.String(255), nullable=True))
    if "recovery_phone" not in columns:
        op.add_column("users", sa.Column("recovery_phone", sa.String(40), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "recovery_phone")
    op.drop_column("users", "recovery_email")
