from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .yacht_booking_models import BookingActionToken, BookingEvent, BookingRequest


class ActionTokenError(Exception):
    pass


def _now(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    return current.astimezone(timezone.utc).replace(tzinfo=None) if current.tzinfo else current


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_captain_action_tokens(
    db: Session,
    booking: BookingRequest,
    *,
    base_url: str,
    ttl_minutes: int = 15,
    now: datetime | None = None,
) -> dict[str, str]:
    if booking.status != "PENDING_CAPTAIN":
        raise ActionTokenError("Captain actions are only available for pending bookings")
    current_time = _now(now)
    expires_at = current_time + timedelta(minutes=ttl_minutes)
    links: dict[str, str] = {}
    for action in ("CONFIRM", "DECLINE"):
        raw_token = secrets.token_urlsafe(32)
        db.add(
            BookingActionToken(
                booking_id=booking.id,
                action=action,
                token_hash=_hash_token(raw_token),
                expires_at=expires_at,
            )
        )
        links[action.lower()] = f"{base_url.rstrip('/')}/api/yacht-booking/captain/actions/{raw_token}"
    db.commit()
    return links


def consume_captain_action(
    db: Session,
    raw_token: str,
    *,
    now: datetime | None = None,
) -> BookingRequest:
    current_time = _now(now)
    token = db.scalar(
        select(BookingActionToken)
        .where(BookingActionToken.token_hash == _hash_token(raw_token))
        .with_for_update()
    )
    if token is None or token.consumed_at is not None or token.expires_at <= current_time:
        raise ActionTokenError("Action link is invalid or expired")
    booking = db.scalar(select(BookingRequest).where(BookingRequest.id == token.booking_id).with_for_update())
    if booking is None or booking.status != "PENDING_CAPTAIN":
        raise ActionTokenError("Booking is no longer awaiting a captain decision")

    previous_status = booking.status
    target_status = "CONFIRMED" if token.action == "CONFIRM" else "DECLINED"
    booking.status = target_status
    booking.decided_at = current_time
    booking.hold_expires_at = None
    if target_status == "CONFIRMED":
        booking.confirmed_at = current_time
    token.consumed_at = current_time
    db.add(
        BookingEvent(
            booking_id=booking.id,
            event_type="BOOKING_STATUS_CHANGED",
            from_status=previous_status,
            to_status=target_status,
            actor_type="CAPTAIN_LINK",
            actor_id=None,
            reason=None,
            payload=None,
            created_at=current_time,
        )
    )
    db.commit()
    return booking
