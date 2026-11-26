"""Store ProMan image analysis in Core."""

import sqlalchemy as sa
from alembic import op

revision = "0083_core_vision_memory"
down_revision = "0082_core_client_registry"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "core_vision_memory",
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("constructive_organizations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("fingerprint", sa.String(64), primary_key=True),
        sa.Column("analysis", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("core_vision_memory")
