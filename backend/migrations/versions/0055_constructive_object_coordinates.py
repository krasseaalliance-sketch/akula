"""Add optional coordinates to Constructive objects."""

from alembic import op
import sqlalchemy as sa


revision = "0055_constructive_object_coordinates"
down_revision = "0054_constructive_asmet_raw_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("constructive_objects") as batch:
        batch.add_column(sa.Column("latitude", sa.Float(), nullable=True))
        batch.add_column(sa.Column("longitude", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("constructive_objects") as batch:
        batch.drop_column("longitude")
        batch.drop_column("latitude")
