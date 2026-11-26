"""Store Scout opportunity track and original evidence."""

from alembic import op
import sqlalchemy as sa


revision = "0057_scout_dual_discovery"
down_revision = "0056_constructive_asmet_safe_replay"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("product_opportunities") as batch_op:
        batch_op.add_column(
            sa.Column(
                "track",
                sa.String(length=32),
                server_default="ACTIVE_DEMAND",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("evidence_json", sa.JSON(), server_default="{}", nullable=False)
        )
        batch_op.add_column(
            sa.Column("enrichment_json", sa.JSON(), server_default="{}", nullable=False)
        )
        batch_op.create_check_constraint(
            "ck_product_opportunities_track",
            "track IN ('ACTIVE_DEMAND', 'PROSPECT_SIGNAL')",
        )


def downgrade() -> None:
    with op.batch_alter_table("product_opportunities") as batch_op:
        batch_op.drop_constraint("ck_product_opportunities_track", type_="check")
        batch_op.drop_column("enrichment_json")
        batch_op.drop_column("evidence_json")
        batch_op.drop_column("track")
