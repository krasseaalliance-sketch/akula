"""Add the minimal auditable material movement ledger for confirmed ASmeT events."""

from alembic import op
import sqlalchemy as sa


revision = "0071_constructive_material_movements"
down_revision = "0070_constructive_asmet_space_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_material_movements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("warehouse_id", sa.String(36), sa.ForeignKey("constructive_warehouses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("object_id", sa.String(36), sa.ForeignKey("constructive_objects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("material_name", sa.String(500), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3, asdecimal=True), nullable=False),
        sa.Column("unit", sa.String(80), nullable=False),
        sa.Column("movement_type", sa.String(24), nullable=False, server_default="RECEIPT"),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("source", sa.String(24), nullable=False, server_default="ASMET"),
        sa.Column("source_message_id", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_constructive_material_movement_quantity_positive"),
    )
    op.create_index("ix_constructive_material_movements_space_id", "constructive_material_movements", ["space_id"])
    op.create_index("ix_constructive_material_movements_warehouse_id", "constructive_material_movements", ["warehouse_id"])
    op.create_index("ix_constructive_material_movements_object_id", "constructive_material_movements", ["object_id"])
    op.create_index("ix_constructive_material_movements_space_date", "constructive_material_movements", ["space_id", "occurred_on"])
    op.create_index("ix_constructive_material_movements_space_object", "constructive_material_movements", ["space_id", "object_id"])
    op.create_index("ix_constructive_material_movements_source", "constructive_material_movements", ["space_id", "source_message_id"])
    op.create_index("ix_constructive_material_movements_material_name", "constructive_material_movements", ["material_name"])
    op.create_index("ix_constructive_material_movements_movement_type", "constructive_material_movements", ["movement_type"])
    op.create_index("ix_constructive_material_movements_occurred_on", "constructive_material_movements", ["occurred_on"])
    op.create_index("ix_constructive_material_movements_status", "constructive_material_movements", ["status"])
    op.create_index("ix_constructive_material_movements_created_by", "constructive_material_movements", ["created_by"])


def downgrade() -> None:
    op.drop_table("constructive_material_movements")
