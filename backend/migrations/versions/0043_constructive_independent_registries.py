"""Allow Constructive directory entries without an organization assignment."""

from alembic import op
import sqlalchemy as sa


revision = "0043_constructive_independent_registries"
down_revision = "0042_constructive_organization_details"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("constructive_objects", "constructive_employees", "constructive_warehouses"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column("organization_id", existing_type=sa.String(36), nullable=True)

    op.add_column("constructive_objects", sa.Column("normalized_name", sa.String(200), nullable=True))
    op.add_column("constructive_objects", sa.Column("aliases", sa.JSON(), nullable=True))
    op.add_column("constructive_objects", sa.Column("source_chat_id", sa.String(200), nullable=True))
    op.add_column("constructive_objects", sa.Column("source_message_id", sa.String(200), nullable=True))
    with op.batch_alter_table("constructive_objects") as batch:
        batch.create_unique_constraint("uq_constructive_objects_normalized_name", ["normalized_name"])

    op.add_column("constructive_employees", sa.Column("source_roster_number", sa.Integer(), nullable=True))
    op.add_column("constructive_employees", sa.Column("aliases", sa.JSON(), nullable=True))
    with op.batch_alter_table("constructive_employees") as batch:
        batch.create_unique_constraint("uq_constructive_employees_source_roster_number", ["source_roster_number"])

    op.execute("UPDATE constructive_objects SET organization_id = NULL")


def downgrade() -> None:
    raise NotImplementedError("Directory organization assignments cannot be restored automatically")
