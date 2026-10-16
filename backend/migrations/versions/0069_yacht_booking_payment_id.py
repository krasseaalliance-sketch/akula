"""Store the provider payment identifier separately from its callback event."""

from alembic import op
import sqlalchemy as sa


revision = "0069_yacht_booking_payment_id"
down_revision = "0068_yacht_booking_prepayment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("booking_payment_records", sa.Column("provider_payment_id", sa.String(200), nullable=True))
    op.create_index("ix_booking_payment_records_provider_payment_id", "booking_payment_records", ["provider_payment_id"])


def downgrade() -> None:
    op.drop_index("ix_booking_payment_records_provider_payment_id", table_name="booking_payment_records")
    op.drop_column("booking_payment_records", "provider_payment_id")
