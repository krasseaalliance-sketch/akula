"""Separate payment method and preserve historical import provenance."""

from alembic import op
import sqlalchemy as sa


revision = "0060_constructive_payment_import_trace"
down_revision = "0059_constructive_employee_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "constructive_employee_payment_import_batches",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.String(36), sa.ForeignKey("constructive_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_file", sa.String(512), nullable=False),
        sa.Column("source_file_sha256", sa.String(64), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="PREVIEW"),
        sa.Column("records_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("review", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("space_id", "source_file_sha256", name="uq_constructive_payment_import_file"),
    )
    op.create_index(
        "ix_constructive_employee_payment_import_batches_space_id",
        "constructive_employee_payment_import_batches", ["space_id"],
    )
    op.create_index(
        "ix_constructive_employee_payment_import_batches_actor_id",
        "constructive_employee_payment_import_batches", ["actor_id"],
    )
    op.create_index(
        "ix_constructive_payment_import_batch_space",
        "constructive_employee_payment_import_batches", ["space_id", "started_at"],
    )

    with op.batch_alter_table("constructive_employee_payments") as batch:
        batch.add_column(sa.Column("payment_method", sa.String(16), nullable=False, server_default="unknown"))
        batch.add_column(sa.Column("source_file", sa.String(512), nullable=True))
        batch.add_column(sa.Column("source_file_sha256", sa.String(64), nullable=True))
        batch.add_column(sa.Column("source_sheet", sa.String(120), nullable=True))
        batch.add_column(sa.Column("source_row", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("original_employee_name", sa.String(200), nullable=True))
        batch.add_column(sa.Column("source_object_name", sa.String(200), nullable=True))
        batch.add_column(sa.Column("import_batch_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_constructive_employee_payments_import_batch_id",
            "constructive_employee_payment_import_batches", ["import_batch_id"], ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_constructive_employee_payments_import_batch_id", ["import_batch_id"])
        batch.create_unique_constraint(
            "uq_constructive_payment_source_row",
            ["space_id", "source_file_sha256", "source_sheet", "source_row"],
        )
    op.execute(sa.text(
        "UPDATE constructive_employee_payments "
        "SET payment_method = source, source = 'other' "
        "WHERE source IN ('cash', 'bank')"
    ))


def downgrade() -> None:
    count = op.get_bind().execute(sa.text("SELECT COUNT(*) FROM constructive_employee_payments")).scalar_one()
    if count:
        raise RuntimeError("Refusing to remove payment provenance while payment facts exist")
    with op.batch_alter_table("constructive_employee_payments") as batch:
        batch.drop_constraint("uq_constructive_payment_source_row", type_="unique")
        batch.drop_index("ix_constructive_employee_payments_import_batch_id")
        batch.drop_constraint("fk_constructive_employee_payments_import_batch_id", type_="foreignkey")
        batch.drop_column("import_batch_id")
        batch.drop_column("original_employee_name")
        batch.drop_column("source_object_name")
        batch.drop_column("source_row")
        batch.drop_column("source_sheet")
        batch.drop_column("source_file_sha256")
        batch.drop_column("source_file")
        batch.drop_column("payment_method")
    op.drop_index("ix_constructive_payment_import_batch_space", table_name="constructive_employee_payment_import_batches")
    op.drop_index("ix_constructive_employee_payment_import_batches_actor_id", table_name="constructive_employee_payment_import_batches")
    op.drop_index("ix_constructive_employee_payment_import_batches_space_id", table_name="constructive_employee_payment_import_batches")
    op.drop_table("constructive_employee_payment_import_batches")
