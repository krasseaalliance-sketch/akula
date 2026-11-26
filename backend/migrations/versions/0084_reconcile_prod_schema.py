"""Reconcile known production schema drift from the 0083 comparison.

This migration is intentionally limited to the observed production/staging
differences. It preserves existing rows and fails closed on a partially
present Yacht Booking branch rather than claiming to repair an unknown shape.
"""

import runpy
from pathlib import Path

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "0084_reconcile_prod_schema"
down_revision = "0083_core_vision_memory"
branch_labels = None
depends_on = None

YACHT_TABLES = {
    "yachts",
    "captains",
    "yacht_captain_assignments",
    "booking_requests",
    "booking_events",
    "booking_notifications",
    "booking_payment_records",
    "booking_action_tokens",
}


def _ensure_yacht_branch(bind) -> None:
    inspector = inspect(bind)
    present = set(inspector.get_table_names()) & YACHT_TABLES
    if not present:
        # Reuse the already-reviewed canonical DDL for this branch; the
        # production snapshot and current staging show respectively all
        # eight tables absent and all eight present.
        bootstrap = Path(__file__).with_name("0067_yacht_booking.py")
        runpy.run_path(str(bootstrap))["upgrade"]()
    elif present != YACHT_TABLES:
        absent = sorted(YACHT_TABLES - present)
        raise RuntimeError(
            "Refusing to guess at a partially present Yacht Booking schema; "
            f"missing tables: {', '.join(absent)}"
        )

    inspector = inspect(bind)
    columns = {
        column["name"]
        for column in inspector.get_columns("booking_requests")
    }
    if "prepayment_amount" not in columns:
        op.add_column(
            "booking_requests",
            sa.Column("prepayment_amount", sa.Numeric(12, 2), nullable=True),
        )
    if "prepayment_currency" not in columns:
        op.add_column(
            "booking_requests",
            sa.Column(
                "prepayment_currency",
                sa.String(8),
                nullable=False,
                server_default="RUB",
            ),
        )

    inspector = inspect(bind)
    payment_columns = {
        column["name"]
        for column in inspector.get_columns("booking_payment_records")
    }
    if "provider_payment_id" not in payment_columns:
        op.add_column(
            "booking_payment_records",
            sa.Column("provider_payment_id", sa.String(200), nullable=True),
        )
    payment_indexes = {
        index["name"]
        for index in inspect(bind).get_indexes("booking_payment_records")
    }
    if "ix_booking_payment_records_provider_payment_id" not in payment_indexes:
        op.create_index(
            "ix_booking_payment_records_provider_payment_id",
            "booking_payment_records",
            ["provider_payment_id"],
        )


def _ensure_postgresql_differences(bind) -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    present = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_constraint "
            "WHERE conname = 'ex_booking_requests_yacht_time'"
        )
    ).scalar_one_or_none()
    if present is None:
        op.execute(
            "ALTER TABLE booking_requests "
            "ADD CONSTRAINT ex_booking_requests_yacht_time "
            "EXCLUDE USING gist (yacht_id WITH =, "
            "tsrange(start_at, end_at, '[)') WITH &&) "
            "WHERE (status IN ('PENDING_CAPTAIN','CONFIRMED',"
            "'PAYMENT_PENDING','PAID','TRANSFER_PENDING'))"
        )

    for table, column, default in (
        ("asmet_vision_jobs", "status", sa.text("'PENDING'")),
        ("asmet_vision_jobs", "attempts", sa.text("0")),
    ):
        op.alter_column(table, column, server_default=default)

    for table, column in (
        ("telegram_message_records", "forwarded"),
        ("telegram_message_records", "service_message"),
        ("telegram_sync_batches", "sync_type"),
        ("telegram_sync_batches", "status"),
        ("telegram_sync_batches", "fetched"),
        ("telegram_sync_batches", "inserted"),
        ("telegram_sync_batches", "updated"),
        ("telegram_sync_batches", "duplicates"),
        ("telegram_sync_batches", "errors"),
    ):
        op.alter_column(table, column, server_default=None)

    table = "constructive_bank_bridge_instances"
    constraints = inspect(bind).get_unique_constraints(table)
    expected_constraint = "uq_constructive_bank_bridge_instance_key"
    if not any(item["name"] == expected_constraint for item in constraints):
        equivalent = [
            item
            for item in constraints
            if item.get("column_names") == ["instance_key_hash"]
        ]
        if len(equivalent) != 1:
            raise RuntimeError(
                "Cannot safely normalize bank bridge uniqueness constraint"
            )
        op.execute(
            f'ALTER TABLE "{table}" RENAME CONSTRAINT '
            f'"{equivalent[0]["name"]}" TO "{expected_constraint}"'
        )

    indexes = {item["name"]: item for item in inspect(bind).get_indexes(table)}
    index_name = "ix_constructive_bank_bridge_instance_key_hash"
    index = indexes.get(index_name)
    if index is not None and index.get("unique"):
        return
    if index is not None:
        if index.get("column_names") != ["instance_key_hash"]:
            raise RuntimeError("Cannot safely normalize bank bridge key index")
        op.drop_index(index_name, table_name=table)
    op.create_index(index_name, table, ["instance_key_hash"], unique=True)


def upgrade() -> None:
    bind = op.get_bind()
    _ensure_yacht_branch(bind)
    if bind.dialect.name == "postgresql":
        _ensure_postgresql_differences(bind)


def downgrade() -> None:
    raise RuntimeError(
        "0084 reconciles existing production schema; downgrade would risk "
        "data loss. Restore a verified database backup or use a forward fix."
    )
