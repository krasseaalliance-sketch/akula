from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from .yacht_booking_models import BookingNotification, BookingRequest, Yacht


class NotificationChannel(Protocol):
    def send(self, message: str, *, idempotency_key: str) -> None: ...


def _assert_public_notification_payload(payload: dict[str, Any] | None) -> None:
    if not payload:
        return
    forbidden = {"internal_cost_amount", "internal_cost_currency", "cost_amount", "cost_currency", "margin", "net_margin"}
    stack: list[Any] = [payload]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            if forbidden.intersection(str(key).lower() for key in current):
                raise ValueError("confidential booking field is not allowed in notifications")
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)


def enqueue_notification(
    db: Session,
    *,
    booking_id: str | None,
    channel: str,
    recipient_ref: str,
    template: str,
    idempotency_key: str,
    payload: dict[str, Any] | None = None,
) -> BookingNotification:
    _assert_public_notification_payload(payload)
    existing = db.scalar(
        select(BookingNotification).where(BookingNotification.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return existing
    notification = BookingNotification(
        booking_id=booking_id,
        channel=channel,
        recipient_ref=recipient_ref,
        template=template,
        idempotency_key=idempotency_key,
        status="PENDING",
        payload=payload,
    )
    db.add(notification)
    db.commit()
    return notification


def mark_notification_failed(
    db: Session,
    notification_id: str,
    *,
    error: str,
    now: datetime | None = None,
) -> BookingNotification:
    current_time = now or datetime.now(timezone.utc).replace(tzinfo=None)
    notification = db.scalar(
        select(BookingNotification).where(BookingNotification.id == notification_id).with_for_update()
    )
    if notification is None:
        raise LookupError("Notification not found")
    notification.attempts += 1
    notification.status = "RETRY"
    notification.next_attempt_at = current_time + timedelta(minutes=min(2 ** notification.attempts, 60))
    notification.last_error = error[:500]
    db.commit()
    return notification


def mark_notification_sent(
    db: Session,
    notification_id: str,
    *,
    now: datetime | None = None,
) -> BookingNotification:
    current_time = now or datetime.now(timezone.utc).replace(tzinfo=None)
    notification = db.scalar(select(BookingNotification).where(BookingNotification.id == notification_id).with_for_update())
    if notification is None:
        raise LookupError("Notification not found")
    notification.status = "SENT"
    notification.sent_at = current_time
    notification.next_attempt_at = None
    notification.last_error = None
    db.commit()
    return notification


def format_captain_message(booking: BookingRequest, yacht: Yacht, links: dict[str, str]) -> str:
    allowed = set()
    if isinstance(yacht.public_data, dict):
        configured = yacht.public_data.get("captain_allowed_fields")
        if isinstance(configured, list):
            allowed = {str(value) for value in configured}
    lines = [
        f"Поступила заявка #{booking.request_number}.",
        f"Яхта: «{yacht.name}»",
        f"Дата и время: {booking.start_at:%d.%m.%Y %H:%M}–{booking.end_at:%H:%M}",
    ]
    if "customer_name" in allowed:
        lines.append(f"Клиент: {booking.customer_name}")
    if "customer_phone" in allowed:
        lines.append(f"Телефон клиента: {booking.customer_phone}")
    if "customer_channel" in allowed and booking.customer_channel:
        lines.append(f"Канал связи: {booking.customer_channel}")
    lines.extend(("", f"Подтвердить: {links['confirm']}", f"Отклонить: {links['decline']}"))
    return "\n".join(lines)
