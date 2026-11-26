"""Add the yacht booking domain tables and overlap protection."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0067_yacht_booking"
down_revision = "0066_asmet_vision_jobs"
branch_labels = None
depends_on = None


BOOKING_STATUS_SQL = (
    "'PENDING_CAPTAIN','CONFIRMED','DECLINED','EXPIRED','CANCELLED',"
    "'PAYMENT_PENDING','PAID','PAYMENT_FAILED','TRANSFER_PENDING'"
)
BOOKING_OVERLAP_RANGE_EXPRESSION = "tsrange(start_at, end_at, '[)')"


def _index(name: str, table: str, columns: list[str]) -> None:
    op.create_index(name, table, columns)


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(inspect(bind).get_table_names())
    if "yachts" in existing:
        return

    op.create_table(
        "yachts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=True),
        sa.Column("slug", sa.String(160), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.Column("boarding_location", sa.String(300), nullable=True),
        sa.Column("internal_cost_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("internal_cost_currency", sa.String(8), nullable=False, server_default="RUB"),
        sa.Column("public_price_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("public_price_currency", sa.String(8), nullable=False, server_default="RUB"),
        sa.Column("public_price_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Krasnoyarsk"),
        sa.Column("status", sa.String(32), nullable=False, server_default="ACTIVE"),
        sa.Column("public_data", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("slug", name="uq_yachts_slug"),
    )
    _index("ix_yachts_slug", "yachts", ["slug"])
    _index("ix_yachts_workspace_id", "yachts", ["workspace_id"])
    _index("ix_yachts_status", "yachts", ["status"])

    op.create_table(
        "captains",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("phone", sa.String(40), nullable=True),
        sa.Column("max_recipient_id", sa.String(200), nullable=True),
        sa.Column("preferred_channel", sa.String(32), nullable=False, server_default="SECURE_LINK"),
        sa.Column("status", sa.String(32), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    _index("ix_captains_max_recipient_id", "captains", ["max_recipient_id"])
    _index("ix_captains_status", "captains", ["status"])

    op.create_table(
        "yacht_captain_assignments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("yacht_id", sa.String(36), sa.ForeignKey("yachts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("captain_id", sa.String(36), sa.ForeignKey("captains.id", ondelete="CASCADE"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("yacht_id", "captain_id", name="uq_yacht_captain_assignment"),
    )
    _index("ix_yacht_captain_assignments_yacht_id", "yacht_captain_assignments", ["yacht_id"])
    _index("ix_yacht_captain_assignments_captain_id", "yacht_captain_assignments", ["captain_id"])
    _index("ix_yacht_captain_assignment_active", "yacht_captain_assignments", ["yacht_id", "active"])

    op.create_table(
        "booking_requests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("request_number", sa.String(32), nullable=False),
        sa.Column("yacht_id", sa.String(36), sa.ForeignKey("yachts.id"), nullable=False),
        sa.Column("captain_id", sa.String(36), sa.ForeignKey("captains.id"), nullable=True),
        sa.Column("source", sa.String(48), nullable=False, server_default="YACHT_SITE"),
        sa.Column("idempotency_key", sa.String(160), nullable=True),
        sa.Column("customer_name", sa.String(160), nullable=False),
        sa.Column("customer_phone", sa.String(40), nullable=False),
        sa.Column("customer_channel", sa.String(80), nullable=True),
        sa.Column("start_at", sa.DateTime(), nullable=False),
        sa.Column("end_at", sa.DateTime(), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Krasnoyarsk"),
        sa.Column("status", sa.String(32), nullable=False, server_default="PENDING_CAPTAIN"),
        sa.Column("hold_expires_at", sa.DateTime(), nullable=True),
        sa.Column("decision_expires_at", sa.DateTime(), nullable=True),
        sa.Column("public_price_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("public_price_currency", sa.String(8), nullable=False, server_default="RUB"),
        sa.Column("payment_status", sa.String(32), nullable=False, server_default="NOT_CONFIGURED"),
        sa.Column("payment_intent_id", sa.String(200), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("transfer_from_yacht_id", sa.String(36), sa.ForeignKey("yachts.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("request_number", name="uq_booking_requests_request_number"),
        sa.UniqueConstraint("source", "idempotency_key", name="uq_booking_requests_source_idempotency"),
        sa.CheckConstraint("end_at > start_at", name="ck_booking_requests_interval"),
        sa.CheckConstraint(f"status IN ({BOOKING_STATUS_SQL})", name="ck_booking_requests_status"),
    )
    _index("ix_booking_requests_request_number", "booking_requests", ["request_number"])
    _index("ix_booking_requests_yacht_id", "booking_requests", ["yacht_id"])
    _index("ix_booking_requests_captain_id", "booking_requests", ["captain_id"])
    _index("ix_booking_requests_source", "booking_requests", ["source"])
    _index("ix_booking_requests_start_at", "booking_requests", ["start_at"])
    _index("ix_booking_requests_end_at", "booking_requests", ["end_at"])
    _index("ix_booking_requests_status", "booking_requests", ["status"])
    _index("ix_booking_requests_hold_expiry", "booking_requests", ["status", "hold_expires_at"])
    _index("ix_booking_requests_payment_intent_id", "booking_requests", ["payment_intent_id"])

    op.create_table(
        "booking_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("booking_id", sa.String(36), sa.ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=True),
        sa.Column("actor_type", sa.String(32), nullable=False, server_default="SYSTEM"),
        sa.Column("actor_id", sa.String(160), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    _index("ix_booking_events_booking_id", "booking_events", ["booking_id"])
    _index("ix_booking_events_event_type", "booking_events", ["event_type"])
    _index("ix_booking_events_created_at", "booking_events", ["created_at"])
    _index("ix_booking_events_booking_created", "booking_events", ["booking_id", "created_at"])

    op.create_table(
        "booking_notifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("booking_id", sa.String(36), sa.ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=True),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("recipient_ref", sa.String(200), nullable=False),
        sa.Column("template", sa.String(80), nullable=False),
        sa.Column("idempotency_key", sa.String(200), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="PENDING"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(500), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("idempotency_key", name="uq_booking_notifications_idempotency"),
    )
    _index("ix_booking_notifications_booking_id", "booking_notifications", ["booking_id"])
    _index("ix_booking_notifications_status", "booking_notifications", ["status"])
    _index("ix_booking_notifications_next_attempt_at", "booking_notifications", ["next_attempt_at"])
    _index("ix_booking_notifications_retry", "booking_notifications", ["status", "next_attempt_at"])

    op.create_table(
        "booking_payment_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("booking_id", sa.String(36), sa.ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("provider_event_id", sa.String(200), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("provider", "provider_event_id", name="uq_booking_payment_provider_event"),
    )
    _index("ix_booking_payment_records_booking_id", "booking_payment_records", ["booking_id"])
    _index("ix_booking_payment_records_status", "booking_payment_records", ["status"])
    _index("ix_booking_payment_booking", "booking_payment_records", ["booking_id", "created_at"])

    op.create_table(
        "booking_action_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("booking_id", sa.String(36), sa.ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_booking_action_token_hash"),
    )
    _index("ix_booking_action_tokens_booking_id", "booking_action_tokens", ["booking_id"])
    _index("ix_booking_action_tokens_action", "booking_action_tokens", ["action"])
    _index("ix_booking_action_tokens_token_hash", "booking_action_tokens", ["token_hash"])
    _index("ix_booking_action_tokens_expires_at", "booking_action_tokens", ["expires_at"])
    _index("ix_booking_action_tokens_booking", "booking_action_tokens", ["booking_id", "action"])

    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        op.execute(
            f"""
            ALTER TABLE booking_requests
            ADD CONSTRAINT ex_booking_requests_yacht_time
            EXCLUDE USING gist (
                yacht_id WITH =,
                {BOOKING_OVERLAP_RANGE_EXPRESSION} WITH &&
            )
            WHERE (status IN ('PENDING_CAPTAIN','CONFIRMED','PAYMENT_PENDING','PAID','TRANSFER_PENDING'))
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE booking_requests DROP CONSTRAINT IF EXISTS ex_booking_requests_yacht_time")
    for table in (
        "booking_action_tokens",
        "booking_payment_records",
        "booking_notifications",
        "booking_events",
        "booking_requests",
        "yacht_captain_assignments",
        "captains",
        "yachts",
    ):
        op.drop_table(table)
