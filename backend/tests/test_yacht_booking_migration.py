import runpy
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect

from app.models import Base
from app.yacht_booking_models import (
    BOOKING_ACTIVE_STATUSES,
    BOOKING_STATUSES,
)


def test_yacht_booking_tables_are_registered_on_core_metadata():
    expected = {
        "yachts",
        "captains",
        "yacht_captain_assignments",
        "booking_requests",
        "booking_events",
        "booking_notifications",
        "booking_payment_records",
        "booking_action_tokens",
    }

    assert expected.issubset(Base.metadata.tables)


def test_booking_statuses_distinguish_active_holds_from_terminal_states():
    assert BOOKING_STATUSES == {
        "PENDING_CAPTAIN",
        "CONFIRMED",
        "DECLINED",
        "EXPIRED",
        "CANCELLED",
        "PAYMENT_PENDING",
        "PAID",
        "PAYMENT_FAILED",
        "TRANSFER_PENDING",
    }
    assert BOOKING_ACTIVE_STATUSES == {
        "PENDING_CAPTAIN",
        "CONFIRMED",
        "PAYMENT_PENDING",
        "PAID",
        "TRANSFER_PENDING",
    }


def test_postgres_booking_overlap_uses_timestamp_range_for_naive_columns():
    migration = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "migrations/versions/0067_yacht_booking.py")
    )

    assert migration["BOOKING_OVERLAP_RANGE_EXPRESSION"] == "tsrange(start_at, end_at, '[)')"


def test_yacht_booking_migration_adds_tables_to_a_database_at_0066(tmp_path: Path):
    root = Path(__file__).resolve().parents[2]
    database_url = f"sqlite:///{(tmp_path / 'yacht-booking.sqlite3').as_posix()}"
    migration = runpy.run_path(str(root / "backend/migrations/versions/0067_yacht_booking.py"))
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                migration["upgrade"]()
        tables = set(inspect(engine).get_table_names())
        assert {
            "yachts",
            "captains",
            "booking_requests",
            "booking_events",
            "booking_notifications",
            "booking_payment_records",
            "booking_action_tokens",
        } <= tables
        with engine.begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                migration["downgrade"]()
        assert not (set(inspect(engine).get_table_names()) & {"yachts", "booking_requests"})
    finally:
        engine.dispose()
