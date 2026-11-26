"""Preserve explicit organization-scoped MAX bindings."""

revision = "0068_constructive_max_identity_backfill"
down_revision = "0067_asmet_business_event_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Neither a global profile ID nor a masked legacy audit proves that the
    # user completed pairing for a particular organization. Explicit bindings
    # created by the pairing flow remain authoritative.
    pass


def downgrade() -> None:
    # This revision does not own existing explicit bindings.
    pass
