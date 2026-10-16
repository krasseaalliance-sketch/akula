import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.yacht_booking_models import BookingRequest
from app.yacht_booking_schemas import BookingCreate
from app.yacht_booking_service import BookingConflict, create_booking_request


@pytest.mark.skipif(
    not os.getenv("YACHT_BOOKING_TEST_DATABASE_URL"),
    reason="requires an isolated PostgreSQL database with migration 0067 applied",
)
def test_parallel_requests_for_one_interval_create_only_one_booking():
    engine = create_engine(os.environ["YACHT_BOOKING_TEST_DATABASE_URL"], pool_pre_ping=True)
    yacht_id = os.environ["YACHT_BOOKING_TEST_YACHT_ID"]

    def submit(key: str):
        with Session(engine) as db:
            try:
                booking = create_booking_request(
                    db,
                    BookingCreate(
                        yacht_id=yacht_id,
                        customer_name="Concurrent",
                        customer_phone="+79990000000",
                        start_at=datetime(2026, 10, 17, 14),
                        end_at=datetime(2026, 10, 17, 18),
                        idempotency_key=key,
                    ),
                )
                return booking.id
            except BookingConflict:
                return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(submit, ["parallel-a", "parallel-b"]))

    assert sum(result is not None for result in results) == 1
    with Session(engine) as db:
        assert db.query(BookingRequest).filter(BookingRequest.id.in_([r for r in results if r])).count() == 1
