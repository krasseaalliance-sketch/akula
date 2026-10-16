from datetime import datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Base
from app.yacht_booking_models import (
    BookingActionToken,
    BookingEvent,
    BookingNotification,
    BookingRequest,
    Captain,
    Yacht,
    YachtCaptainAssignment,
)
from app.yacht_booking_schemas import BookingCreate
from app.yacht_booking_service import create_booking_request
from app.yacht_booking_actions import (
    ActionTokenError,
    consume_captain_action,
    issue_captain_action_tokens,
)


@pytest.fixture
def action_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Yacht.__table__,
            Captain.__table__,
            YachtCaptainAssignment.__table__,
            BookingRequest.__table__,
            BookingEvent.__table__,
            BookingActionToken.__table__,
            BookingNotification.__table__,
        ],
    )
    with Session(engine) as db:
        yacht = Yacht(slug="actions", name="Actions")
        captain = Captain(name="Михалыч")
        db.add_all([yacht, captain])
        db.flush()
        db.add(YachtCaptainAssignment(yacht_id=yacht.id, captain_id=captain.id))
        db.commit()
        booking = create_booking_request(
            db,
            BookingCreate(
                yacht_id=yacht.id,
                customer_name="Иван",
                customer_phone="+79990000000",
                start_at=datetime(2026, 10, 17, 14),
                end_at=datetime(2026, 10, 17, 18),
                idempotency_key="actions-1",
            ),
        )
        yield db, booking


def test_captain_action_is_one_time_and_stored_only_as_hash(action_db):
    db, booking = action_db
    links = issue_captain_action_tokens(
        db,
        booking,
        base_url="https://xn--example.test",
        now=datetime(2026, 10, 17, 10),
    )
    raw_confirm = links["confirm"].rsplit("/", 1)[-1]
    token = db.scalar(select(BookingActionToken).where(BookingActionToken.action == "CONFIRM"))

    assert raw_confirm not in token.token_hash
    confirmed = consume_captain_action(
        db,
        raw_confirm,
        now=datetime(2026, 10, 17, 10, 3),
    )
    assert confirmed.status == "CONFIRMED"

    with pytest.raises(ActionTokenError):
        consume_captain_action(db, raw_confirm, now=datetime(2026, 10, 17, 10, 4))


def test_captain_message_has_no_financial_fields(action_db):
    db, booking = action_db
    links = issue_captain_action_tokens(
        db,
        booking,
        base_url="https://xn--example.test",
        now=datetime(2026, 10, 17, 10),
    )
    from app.yacht_booking_notifications import format_captain_message

    message = format_captain_message(booking, Yacht(name="Азимут"), links)
    assert "Азимут" in message
    assert "Подтвердить" in message
    assert "Отклонить" in message
    assert "руб" not in message.lower()
    assert "стоимость" not in message.lower()
