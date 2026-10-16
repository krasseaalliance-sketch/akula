from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from .yacht_booking_models import BookingEvent, BookingNotification, BookingRequest
from .yacht_booking_notifications import NotificationChannel, mark_notification_failed, mark_notification_sent


@dataclass(frozen=True)
class WorkerReport:
    expired: int = 0
    sent: int = 0
    failed: int = 0


def _now(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    return current.astimezone(timezone.utc).replace(tzinfo=None) if current.tzinfo else current


def expire_pending_bookings(db: Session, *, now: datetime | None = None) -> WorkerReport:
    current_time = _now(now)
    bookings = db.scalars(
        select(BookingRequest)
        .where(
            BookingRequest.status == "PENDING_CAPTAIN",
            BookingRequest.hold_expires_at.is_not(None),
            BookingRequest.hold_expires_at <= current_time,
        )
        .with_for_update()
    ).all()
    for booking in bookings:
        booking.status = "EXPIRED"
        booking.decided_at = current_time
        booking.hold_expires_at = None
        db.add(
            BookingEvent(
                booking_id=booking.id,
                event_type="BOOKING_EXPIRED",
                from_status="PENDING_CAPTAIN",
                to_status="EXPIRED",
                actor_type="SYSTEM",
                actor_id=None,
                reason="Captain response window expired",
                payload=None,
                created_at=current_time,
            )
        )
    db.commit()
    return WorkerReport(expired=len(bookings))


def process_yacht_booking_notifications(
    db: Session,
    *,
    channels: dict[str, NotificationChannel],
    now: datetime | None = None,
) -> WorkerReport:
    current_time = _now(now)
    notifications = db.scalars(
        select(BookingNotification)
        .where(
            BookingNotification.status.in_({"PENDING", "RETRY"}),
            or_(
                BookingNotification.next_attempt_at.is_(None),
                BookingNotification.next_attempt_at <= current_time,
            ),
        )
        .order_by(BookingNotification.created_at.asc())
        .with_for_update()
    ).all()
    sent = failed = 0
    for notification in notifications:
        channel = channels.get(notification.channel)
        payload: Any = notification.payload or {}
        message = payload.get("text") if isinstance(payload, dict) else None
        if channel is None:
            mark_notification_failed(db, notification.id, error="CHANNEL_NOT_CONFIGURED", now=current_time)
            failed += 1
            continue
        if not isinstance(message, str) or not message.strip():
            mark_notification_failed(db, notification.id, error="NOTIFICATION_PAYLOAD_INVALID", now=current_time)
            failed += 1
            continue
        try:
            channel.send(message, idempotency_key=notification.idempotency_key)
        except Exception:
            mark_notification_failed(db, notification.id, error="CHANNEL_DELIVERY_FAILED", now=current_time)
            failed += 1
        else:
            mark_notification_sent(db, notification.id, now=current_time)
            sent += 1
    return WorkerReport(sent=sent, failed=failed)
