"""Link human-reviewed work-hour entries to their source discrepancy."""

from alembic import op
import sqlalchemy as sa


revision = "0058_constructive_discrepancy_lineage"
down_revision = "0057_scout_dual_discovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("constructive_work_hour_entries") as batch_op:
        batch_op.add_column(sa.Column("source_discrepancy_id", sa.String(36), nullable=True))
        batch_op.create_foreign_key(
            "fk_constructive_work_hour_source_discrepancy",
            "constructive_asmet_replay_discrepancies",
            ["source_discrepancy_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_constructive_work_hour_entries_source_discrepancy_id",
            ["source_discrepancy_id"],
        )


def downgrade() -> None:
    connection = op.get_bind()
    linked_count = connection.execute(sa.text(
        "SELECT COUNT(*) FROM constructive_work_hour_entries WHERE source_discrepancy_id IS NOT NULL"
    )).scalar_one()
    if linked_count:
        raise RuntimeError("Refusing to drop discrepancy lineage while reviewed work-hour rows exist")
    with op.batch_alter_table("constructive_work_hour_entries") as batch_op:
        batch_op.drop_index("ix_constructive_work_hour_entries_source_discrepancy_id")
        batch_op.drop_constraint("fk_constructive_work_hour_source_discrepancy", type_="foreignkey")
        batch_op.drop_column("source_discrepancy_id")
