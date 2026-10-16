from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Base
from app.yacht_booking_models import (
    BookingEvent,
    BookingRequest,
    Captain,
    Yacht,
    YachtCaptainAssignment,
)
from app.yacht_booking_schemas import BookingCreate
from app.yacht_booking_service import (
    BookingConflict,
    create_booking_request,
    transition_booking,
    transfer_confirmed_booking,
)


@pytest.fixture
def booking_db():
    engine = create_engine("sqlite:///:memory:")
    tables = [
        Yacht.__table__,
        Captain.__table__,
        YachtCaptainAssignment.__table__,
        BookingRequest.__table__,
        BookingEvent.__table__,
    ]
    Base.metadata.create_all(engine, tables=tables)
    with Session(engine) as db:
        yacht = Yacht(slug="azimut", name="Азимут")
        captain = Captain(name="Михалыч")
        db.add_all([yacht, captain])
        db.flush()
        db.add(YachtCaptainAssignment(yacht_id=yacht.id, captain_id=captain.id))
        db.commit()
        yield db, yacht, captain


def _payload(yacht_id: str, *, key: str = "request-1", start_hour: int = 14) -> BookingCreate:
    start = datetime(2026, 10, 17, start_hour, 0)
    return BookingCreate(
        yacht_id=yacht_id,
        customer_name="Иван",
        customer_phone="+79990000000",
        start_at=start,
        end_at=start + timedelta(hours=4),
        idempotency_key=key,
    )


def test_create_booking_holds_slot_and_replays_same_idempotency_key(booking_db):
    db, yacht, _ = booking_db
    first = create_booking_request(db, _payload(yacht.id), now=datetime(2026, 10, 17, 10, 0))
    replay = create_booking_request(db, _payload(yacht.id), now=datetime(2026, 10, 17, 10, 1))

    assert first.id == replay.id
    assert first.status == "PENDING_CAPTAIN"
    assert first.hold_expires_at == datetime(2026, 10, 17, 10, 15)


def test_create_booking_rejects_overlapping_active_slot(booking_db):
    db, yacht, _ = booking_db
    create_booking_request(db, _payload(yacht.id), now=datetime(2026, 10, 17, 10, 0))

    with pytest.raises(BookingConflict):
        create_booking_request(
            db,
            _payload(yacht.id, key="request-2", start_hour=15),
            now=datetime(2026, 10, 17, 10, 1),
        )


def test_confirm_transition_is_idempotent_and_audited(booking_db):
    db, yacht, captain = booking_db
    booking = create_booking_request(db, _payload(yacht.id), now=datetime(2026, 10, 17, 10, 0))

    confirmed = transition_booking(
        db,
        booking.id,
        expected_status="PENDING_CAPTAIN",
        target_status="CONFIRMED",
        actor_type="CAPTAIN",
        actor_id=captain.id,
        reason="Captain accepted",
        now=datetime(2026, 10, 17, 10, 3),
    )
    replay = transition_booking(
        db,
        booking.id,
        expected_status="PENDING_CAPTAIN",
        target_status="CONFIRMED",
        actor_type="CAPTAIN",
        actor_id=captain.id,
        reason="Duplicate callback",
        now=datetime(2026, 10, 17, 10, 4),
    )

    events = db.scalars(select(BookingEvent).where(BookingEvent.booking_id == booking.id)).all()
    assert confirmed.status == replay.status == "CONFIRMED"
    assert len([event for event in events if event.to_status == "CONFIRMED"]) == 1


def test_transfer_confirmed_booking_rechecks_target_availability(booking_db):
    db, yacht, captain = booking_db
    target = Yacht(slug="target", name="Target")
    db.add(target)
    db.commit()
    booking = create_booking_request(db, _payload(yacht.id), now=datetime(2026, 10, 17, 10, 0))
    transition_booking(
        db,
        booking.id,
        expected_status="PENDING_CAPTAIN",
        target_status="CONFIRMED",
        actor_type="CAPTAIN",
        actor_id=captain.id,
        now=datetime(2026, 10, 17, 10, 3),
    )

    transferred = transfer_confirmed_booking(
        db,
        booking.id,
        target_yacht_id=target.id,
        actor_type="OWNER",
        actor_id="owner-1",
        now=datetime(2026, 10, 17, 10, 5),
    )

    assert transferred.yacht_id == target.id
    assert transferred.transfer_from_yacht_id == yacht.id
    assert transferred.status == "CONFIRMED"
