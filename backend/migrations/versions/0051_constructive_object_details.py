"""Store work types and images in shared object directory entries."""

from alembic import op
import sqlalchemy as sa


revision = "0051_constructive_object_details"
down_revision = "0050_constructive_space_master_invites"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("constructive_objects") as batch:
        batch.add_column(sa.Column("work_types", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("image_urls", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("constructive_objects") as batch:
        batch.drop_column("image_urls")
        batch.drop_column("work_types")
