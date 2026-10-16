from datetime import datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
import pytest

from app.models import Base
from app.yacht_booking_models import BookingNotification, BookingRequest, Yacht
from app.yacht_booking_notifications import (
    enqueue_notification,
    format_captain_message,
    mark_notification_failed,
    mark_notification_sent,
)


def test_notification_outbox_is_idempotent_and_retryable():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine, tables=[BookingNotification.__table__])
    with Session(engine) as db:
        first = enqueue_notification(
            db,
            booking_id="booking-1",
            channel="MAX",
            recipient_ref="captain-1",
            template="CAPTAIN_BOOKING_REQUEST",
            idempotency_key="booking-1-captain",
            payload={"request_number": "Y-1"},
        )
        replay = enqueue_notification(
            db,
            booking_id="booking-1",
            channel="MAX",
            recipient_ref="captain-1",
            template="CAPTAIN_BOOKING_REQUEST",
            idempotency_key="booking-1-captain",
            payload={"request_number": "Y-1"},
        )
        assert first.id == replay.id
        failed = mark_notification_failed(db, first.id, error="temporary provider failure", now=datetime(2026, 10, 17, 10))
        assert failed.status == "RETRY"
        sent = mark_notification_sent(db, first.id, now=datetime(2026, 10, 17, 10, 1))
        assert sent.status == "SENT"
        assert db.scalar(select(BookingNotification).where(BookingNotification.id == first.id)).attempts == 1


def test_notification_payload_rejects_internal_cost_fields():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine, tables=[BookingNotification.__table__])
    with Session(engine) as db:
        with pytest.raises(ValueError, match="confidential"):
            enqueue_notification(
                db,
                booking_id="booking-2",
                channel="MAX",
                recipient_ref="captain-1",
                template="CAPTAIN_BOOKING_REQUEST",
                idempotency_key="booking-2-captain",
                payload={"text": "safe", "internal_cost_amount": "50000"},
            )


def test_captain_message_only_includes_owner_allowed_customer_fields():
    booking = BookingRequest(
        request_number="Y-20261017-ABC123",
        yacht_id="yacht-1",
        customer_name="Иван Клиент",
        customer_phone="+79990000000",
        start_at=datetime(2026, 10, 20, 12),
        end_at=datetime(2026, 10, 20, 15),
    )
    yacht = Yacht(
        name="Акула",
        slug="akula",
        internal_cost_amount=50000,
        public_price_amount=90000,
        public_price_enabled=True,
        public_data={"captain_allowed_fields": ["customer_name"]},
    )
    message = format_captain_message(booking, yacht, {"confirm": "confirm-link", "decline": "decline-link"})
    assert "Иван Клиент" in message
    assert "+79990000000" not in message
    assert "50000" not in message
    assert "90000" not in message

    yacht.public_data = None
    safe_message = format_captain_message(booking, yacht, {"confirm": "confirm-link", "decline": "decline-link"})
    assert "Иван Клиент" not in safe_message
    assert "+79990000000" not in safe_message
