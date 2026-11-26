"""Add money, document, tool and constructive task targets for Event Core."""

from alembic import op
import sqlalchemy as sa

revision = "0072_event_core_business_contours"
down_revision = "0071_constructive_material_movements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("constructive_object_documents", sa.Column("status", sa.String(24), nullable=False, server_default="RECEIVED"))
    op.add_column("constructive_object_documents", sa.Column("counterparty", sa.String(240), nullable=True))
    op.create_index("ix_constructive_object_documents_status", "constructive_object_documents", ["status"])
    op.add_column("core_tasks", sa.Column("constructive_object_id", sa.String(36), nullable=True))
    op.add_column("core_tasks", sa.Column("constructive_employee_id", sa.String(36), nullable=True))
    op.add_column("core_tasks", sa.Column("constructive_source_message_id", sa.String(200), nullable=True))
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("core_tasks", recreate="always") as batch:
            batch.create_foreign_key("fk_core_tasks_constructive_object", "constructive_objects", ["constructive_object_id"], ["id"], ondelete="SET NULL")
            batch.create_foreign_key("fk_core_tasks_constructive_employee", "constructive_employees", ["constructive_employee_id"], ["id"], ondelete="SET NULL")
            batch.drop_constraint("ck_core_tasks_status", type_="check")
            batch.create_check_constraint("ck_core_tasks_status", "status IN ('DRAFT', 'PLANNED', 'IN_PROGRESS', 'IN_REVIEW', 'ACCEPTED', 'COMPLETED', 'RETURNED', 'BLOCKED', 'CANCELLED', 'OPEN')")
    else:
        op.create_foreign_key("fk_core_tasks_constructive_object", "core_tasks", "constructive_objects", ["constructive_object_id"], ["id"], ondelete="SET NULL")
        op.create_foreign_key("fk_core_tasks_constructive_employee", "core_tasks", "constructive_employees", ["constructive_employee_id"], ["id"], ondelete="SET NULL")
        op.drop_constraint("ck_core_tasks_status", "core_tasks", type_="check")
        op.create_check_constraint("ck_core_tasks_status", "core_tasks", "status IN ('DRAFT', 'PLANNED', 'IN_PROGRESS', 'IN_REVIEW', 'ACCEPTED', 'COMPLETED', 'RETURNED', 'BLOCKED', 'CANCELLED', 'OPEN')")
    op.create_index("ix_core_tasks_constructive_object_id", "core_tasks", ["constructive_object_id"])
    op.create_index("ix_core_tasks_constructive_employee_id", "core_tasks", ["constructive_employee_id"])
    op.create_index("ix_core_tasks_constructive_source_message_id", "core_tasks", ["constructive_source_message_id"])
    op.create_table(
        "constructive_tool_movements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("warehouse_id", sa.String(36), sa.ForeignKey("constructive_warehouses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("object_id", sa.String(36), sa.ForeignKey("constructive_objects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("employee_id", sa.String(36), sa.ForeignKey("constructive_employees.id"), nullable=False),
        sa.Column("tool_name", sa.String(500), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3, asdecimal=True), nullable=False),
        sa.Column("movement_type", sa.String(16), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("source", sa.String(24), nullable=False, server_default="ASMET"),
        sa.Column("source_message_id", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_constructive_tool_movement_quantity_positive"),
    )
    op.create_index("ix_constructive_tool_movements_space_id", "constructive_tool_movements", ["space_id"])
    op.create_index("ix_constructive_tool_movements_warehouse_id", "constructive_tool_movements", ["warehouse_id"])
    op.create_index("ix_constructive_tool_movements_object_id", "constructive_tool_movements", ["object_id"])
    op.create_index("ix_constructive_tool_movements_employee_id", "constructive_tool_movements", ["employee_id"])
    op.create_index("ix_constructive_tool_movements_space_source", "constructive_tool_movements", ["space_id", "source_message_id"])
    op.create_index("ix_constructive_tool_movements_status", "constructive_tool_movements", ["status"])


def downgrade() -> None:
    op.drop_table("constructive_tool_movements")
    for name in ("ix_core_tasks_constructive_source_message_id", "ix_core_tasks_constructive_employee_id", "ix_core_tasks_constructive_object_id"):
        op.drop_index(name, table_name="core_tasks")
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("core_tasks", recreate="always") as batch:
            batch.drop_constraint("ck_core_tasks_status", type_="check")
            batch.create_check_constraint("ck_core_tasks_status", "status IN ('DRAFT', 'PLANNED', 'IN_PROGRESS', 'IN_REVIEW', 'ACCEPTED', 'RETURNED', 'BLOCKED', 'CANCELLED')")
            batch.drop_constraint("fk_core_tasks_constructive_employee", type_="foreignkey")
            batch.drop_constraint("fk_core_tasks_constructive_object", type_="foreignkey")
            batch.drop_column("constructive_source_message_id")
            batch.drop_column("constructive_employee_id")
            batch.drop_column("constructive_object_id")
    else:
        op.drop_constraint("ck_core_tasks_status", "core_tasks", type_="check")
        op.create_check_constraint("ck_core_tasks_status", "core_tasks", "status IN ('DRAFT', 'PLANNED', 'IN_PROGRESS', 'IN_REVIEW', 'ACCEPTED', 'RETURNED', 'BLOCKED', 'CANCELLED')")
        op.drop_constraint("fk_core_tasks_constructive_employee", "core_tasks", type_="foreignkey")
        op.drop_constraint("fk_core_tasks_constructive_object", "core_tasks", type_="foreignkey")
        op.drop_column("core_tasks", "constructive_source_message_id")
        op.drop_column("core_tasks", "constructive_employee_id")
        op.drop_column("core_tasks", "constructive_object_id")
    op.drop_index("ix_constructive_object_documents_status", table_name="constructive_object_documents")
    op.drop_column("constructive_object_documents", "counterparty")
    op.drop_column("constructive_object_documents", "status")
