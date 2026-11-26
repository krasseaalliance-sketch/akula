import runpy
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


def _migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "0084_reconcile_prod_schema.py"
    )
    return runpy.run_path(str(migration_path))


def test_0084_repairs_missing_yacht_branch_and_is_repeatable(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'prod-schema.sqlite3').as_posix()}")
    migration = _migration()
    try:
        with engine.begin() as connection, Operations.context(
            MigrationContext.configure(connection)
        ):
            migration["upgrade"]()
        with engine.begin() as connection, Operations.context(
            MigrationContext.configure(connection)
        ):
            migration["upgrade"]()

        tables = set(inspect(engine).get_table_names())
        assert {
            "yachts",
            "captains",
            "yacht_captain_assignments",
            "booking_requests",
            "booking_events",
            "booking_notifications",
            "booking_payment_records",
            "booking_action_tokens",
        } <= tables
        assert {"prepayment_amount", "prepayment_currency"} <= {
            column["name"] for column in inspect(engine).get_columns("booking_requests")
        }
        assert "provider_payment_id" in {
            column["name"] for column in inspect(engine).get_columns("booking_payment_records")
        }
        assert "ix_booking_payment_records_provider_payment_id" in {
            index["name"] for index in inspect(engine).get_indexes("booking_payment_records")
        }
    finally:
        engine.dispose()


def test_0084_refuses_to_guess_at_a_partial_yacht_branch(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'partial.sqlite3').as_posix()}")
    migration = _migration()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE yachts (id VARCHAR(36) PRIMARY KEY)")
        with engine.begin() as connection, Operations.context(
            MigrationContext.configure(connection)
        ), pytest.raises(RuntimeError, match="partially present Yacht Booking schema"):
            migration["upgrade"]()
    finally:
        engine.dispose()
