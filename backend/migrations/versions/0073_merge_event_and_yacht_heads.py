"""Merge the Constructive Event Core and yacht booking migration heads."""

from alembic import op


revision = "0073_merge_event_and_yacht_heads"
down_revision = ("0072_event_core_business_contours", "0069_yacht_booking_payment_id")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
