"""Store the booking prepayment snapshot."""

from alembic import op
import sqlalchemy as sa


revision = "0068_yacht_booking_prepayment"
down_revision = "0067_yacht_booking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("booking_requests", sa.Column("prepayment_amount", sa.Numeric(12, 2), nullable=True))
    op.add_column("booking_requests", sa.Column("prepayment_currency", sa.String(8), nullable=False, server_default="RUB"))


def downgrade() -> None:
    op.drop_column("booking_requests", "prepayment_currency")
    op.drop_column("booking_requests", "prepayment_amount")
