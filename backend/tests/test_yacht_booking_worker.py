from datetime import datetime, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Base
from app.yacht_booking_models import BookingEvent, BookingNotification, BookingRequest, Yacht
from app.yacht_booking_worker import expire_pending_bookings, process_yacht_booking_notifications


class FakeChannel:
    def __init__(self):
        self.messages = []

    def send(self, message: str, *, idempotency_key: str) -> None:
        self.messages.append((message, idempotency_key))


def test_worker_expires_holds_and_retries_outbox_messages():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[Yacht.__table__, BookingRequest.__table__, BookingEvent.__table__, BookingNotification.__table__],
    )
    with Session(engine) as db:
        yacht = Yacht(slug="worker", name="Worker")
        db.add(yacht)
        db.flush()
        booking = BookingRequest(
            request_number="Y-WORKER",
            yacht_id=yacht.id,
            source="YACHT_SITE",
            customer_name="Иван",
            customer_phone="+79990000000",
            start_at=datetime(2026, 10, 17, 14),
            end_at=datetime(2026, 10, 17, 18),
            status="PENDING_CAPTAIN",
            hold_expires_at=datetime(2026, 10, 17, 10),
        )
        db.add(booking)
        db.flush()
        notification = BookingNotification(
            booking_id=booking.id,
            channel="TEST",
            recipient_ref="captain-1",
            template="CAPTAIN_BOOKING_REQUEST",
            idempotency_key="worker-1",
            status="PENDING",
            payload={"text": "safe booking message"},
        )
        db.add(notification)
        db.commit()
        report = expire_pending_bookings(db, now=datetime(2026, 10, 17, 10, 1))
        channel = FakeChannel()
        delivered = process_yacht_booking_notifications(
            db,
            channels={"TEST": channel},
            now=datetime(2026, 10, 17, 10, 2),
        )
        refreshed = db.get(BookingRequest, booking.id)
        saved_notification = db.get(BookingNotification, notification.id)

    assert report.expired == 1
    assert refreshed.status == "EXPIRED"
    assert delivered.sent == 1
    assert saved_notification.status == "SENT"
    assert channel.messages == [("safe booking message", "worker-1")]
