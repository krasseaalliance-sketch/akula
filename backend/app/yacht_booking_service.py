from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .yacht_booking_models import (
    BOOKING_ACTIVE_STATUSES,
    BookingEvent,
    BookingRequest,
    Captain,
    Yacht,
    YachtCaptainAssignment,
)
from .yacht_booking_schemas import AvailabilityResponse, BookingCreate


PREPAYMENT_RATE = Decimal("0.30")


def calculate_prepayment(price: Decimal | None) -> Decimal | None:
    if price is None:
        return None
    return (Decimal(price) * PREPAYMENT_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class BookingError(Exception):
    """Base error for domain-level booking failures."""


class BookingConflict(BookingError):
    pass


class BookingNotFound(BookingError):
    pass


class BookingStateError(BookingError):
    pass


class BookingIdempotencyConflict(BookingError):
    pass


TRANSITIONS: dict[str, set[str]] = {
    "PENDING_CAPTAIN": {"CONFIRMED", "DECLINED", "EXPIRED"},
    "CONFIRMED": {"PAYMENT_PENDING", "CANCELLED", "TRANSFER_PENDING"},
    "PAYMENT_PENDING": {"PAID", "PAYMENT_FAILED"},
    "TRANSFER_PENDING": {"CONFIRMED", "CANCELLED"},
}


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _now_naive(value: datetime | None) -> datetime:
    return _utc_naive(value or datetime.now(timezone.utc))


def _slot_is_active(now: datetime):
    return or_(
        BookingRequest.status != "PENDING_CAPTAIN",
        and_(
            BookingRequest.status == "PENDING_CAPTAIN",
            BookingRequest.hold_expires_at.is_not(None),
            BookingRequest.hold_expires_at > now,
        ),
    )


def _find_conflict(db: Session, payload: BookingCreate, now: datetime) -> BookingRequest | None:
    return db.scalar(
        select(BookingRequest)
        .where(
            BookingRequest.yacht_id == payload.yacht_id,
            BookingRequest.status.in_(BOOKING_ACTIVE_STATUSES),
            BookingRequest.start_at < _utc_naive(payload.end_at),
            BookingRequest.end_at > _utc_naive(payload.start_at),
            _slot_is_active(now),
        )
        .with_for_update()
    )


def _find_interval_conflict(
    db: Session,
    *,
    yacht_id: str,
    start_at: datetime,
    end_at: datetime,
    now: datetime,
    exclude_booking_id: str | None = None,
) -> BookingRequest | None:
    statement = select(BookingRequest).where(
        BookingRequest.yacht_id == yacht_id,
        BookingRequest.status.in_(BOOKING_ACTIVE_STATUSES),
        BookingRequest.start_at < end_at,
        BookingRequest.end_at > start_at,
        _slot_is_active(now),
    )
    if exclude_booking_id:
        statement = statement.where(BookingRequest.id != exclude_booking_id)
    return db.scalar(statement.with_for_update())


def get_public_availability(
    db: Session,
    *,
    yacht_id: str,
    start_at: datetime,
    end_at: datetime,
    now: datetime | None = None,
) -> AvailabilityResponse:
    current_time = _now_naive(now)
    start = _utc_naive(start_at)
    end = _utc_naive(end_at)
    if end <= start:
        raise BookingStateError("Booking interval must end after it starts")
    yacht = db.get(Yacht, yacht_id)
    if yacht is None or yacht.status != "ACTIVE":
        raise BookingNotFound("Yacht not found")
    conflict = db.scalar(
        select(BookingRequest.id)
        .where(
            BookingRequest.yacht_id == yacht_id,
            BookingRequest.status.in_(BOOKING_ACTIVE_STATUSES),
            BookingRequest.start_at < end,
            BookingRequest.end_at > start,
            _slot_is_active(current_time),
        )
        .limit(1)
    )
    return AvailabilityResponse(
        yacht_id=yacht_id,
        requested_start_at=start,
        requested_end_at=end,
        available=conflict is None,
    )


def _same_idempotent_request(existing: BookingRequest, payload: BookingCreate) -> bool:
    return (
        existing.yacht_id == payload.yacht_id
        and existing.customer_phone == payload.customer_phone
        and existing.start_at == _utc_naive(payload.start_at)
        and existing.end_at == _utc_naive(payload.end_at)
    )


def _request_number(now: datetime) -> str:
    return f"Y-{now:%Y%m%d}-{uuid4().hex[:6].upper()}"


def _record_event(
    db: Session,
    *,
    booking_id: str,
    event_type: str,
    from_status: str | None,
    to_status: str | None,
    actor_type: str,
    actor_id: str | None,
    reason: str | None,
    now: datetime,
) -> None:
    db.add(
        BookingEvent(
            booking_id=booking_id,
            event_type=event_type,
            from_status=from_status,
            to_status=to_status,
            actor_type=actor_type,
            actor_id=actor_id,
            reason=reason,
            payload=None,
            created_at=now,
        )
    )


def create_booking_request(
    db: Session,
    payload: BookingCreate,
    *,
    source: str = "YACHT_SITE",
    hold_minutes: int = 15,
    now: datetime | None = None,
) -> BookingRequest:
    current_time = _now_naive(now)
    start_at = _utc_naive(payload.start_at)
    end_at = _utc_naive(payload.end_at)
    if end_at <= start_at:
        raise BookingStateError("Booking interval must end after it starts")

    if payload.idempotency_key:
        existing = db.scalar(
            select(BookingRequest).where(
                BookingRequest.source == source,
                BookingRequest.idempotency_key == payload.idempotency_key,
            )
        )
        if existing is not None:
            if not _same_idempotent_request(existing, payload):
                raise BookingIdempotencyConflict("Idempotency key was already used for another request")
            return existing

    yacht = db.scalar(select(Yacht).where(Yacht.id == payload.yacht_id).with_for_update())
    if yacht is None or yacht.status != "ACTIVE":
        raise BookingNotFound("Yacht not found")

    conflict = _find_conflict(db, payload, current_time)
    if conflict is not None:
        raise BookingConflict("Requested yacht interval is unavailable")

    captain = db.scalar(
        select(Captain)
        .join(YachtCaptainAssignment, YachtCaptainAssignment.captain_id == Captain.id)
        .where(
            YachtCaptainAssignment.yacht_id == payload.yacht_id,
            YachtCaptainAssignment.active.is_(True),
            Captain.status == "ACTIVE",
        )
        .order_by(YachtCaptainAssignment.is_primary.desc())
    )
    hold_expires_at = current_time + timedelta(minutes=hold_minutes)
    booking = BookingRequest(
        request_number=_request_number(current_time),
        yacht_id=payload.yacht_id,
        captain_id=captain.id if captain else None,
        source=source,
        idempotency_key=payload.idempotency_key,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_channel=payload.customer_channel,
        start_at=start_at,
        end_at=end_at,
        timezone=payload.timezone,
        status="PENDING_CAPTAIN",
        hold_expires_at=hold_expires_at,
        decision_expires_at=hold_expires_at,
        public_price_amount=(yacht.public_price_amount if yacht.public_price_enabled else None),
        public_price_currency=yacht.public_price_currency,
        prepayment_amount=(calculate_prepayment(yacht.public_price_amount) if yacht.public_price_enabled else None),
        prepayment_currency=yacht.public_price_currency,
        payment_status="NOT_CONFIGURED",
    )
    db.add(booking)
    try:
        db.flush()
        _record_event(
            db,
            booking_id=booking.id,
            event_type="BOOKING_CREATED",
            from_status=None,
            to_status=booking.status,
            actor_type="CUSTOMER",
            actor_id=None,
            reason=None,
            now=current_time,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BookingConflict("Requested yacht interval is unavailable") from exc
    return booking


def transition_booking(
    db: Session,
    booking_id: str,
    *,
    expected_status: str,
    target_status: str,
    actor_type: str,
    actor_id: str | None = None,
    reason: str | None = None,
    now: datetime | None = None,
) -> BookingRequest:
    current_time = _now_naive(now)
    booking = db.scalar(select(BookingRequest).where(BookingRequest.id == booking_id).with_for_update())
    if booking is None:
        raise BookingNotFound("Booking not found")
    if booking.status == target_status:
        return booking
    if booking.status != expected_status:
        raise BookingStateError(f"Booking is already {booking.status}")
    if target_status not in TRANSITIONS.get(booking.status, set()):
        raise BookingStateError(f"Cannot move booking from {booking.status} to {target_status}")

    previous_status = booking.status
    booking.status = target_status
    booking.decided_at = current_time
    if target_status == "CONFIRMED":
        booking.confirmed_at = current_time
        booking.hold_expires_at = None
    elif target_status in {"DECLINED", "EXPIRED", "CANCELLED"}:
        booking.hold_expires_at = None
    _record_event(
        db,
        booking_id=booking.id,
        event_type="BOOKING_STATUS_CHANGED",
        from_status=previous_status,
        to_status=target_status,
        actor_type=actor_type,
        actor_id=actor_id,
        reason=reason,
        now=current_time,
    )
    db.commit()
    return booking


def transfer_confirmed_booking(
    db: Session,
    booking_id: str,
    *,
    target_yacht_id: str,
    actor_type: str,
    actor_id: str | None = None,
    reason: str | None = None,
    now: datetime | None = None,
) -> BookingRequest:
    current_time = _now_naive(now)
    booking = db.scalar(select(BookingRequest).where(BookingRequest.id == booking_id).with_for_update())
    if booking is None:
        raise BookingNotFound("Booking not found")
    if booking.status not in {"CONFIRMED", "PAYMENT_PENDING", "PAID"}:
        raise BookingStateError("Only a confirmed booking can be transferred")
    if booking.yacht_id == target_yacht_id:
        return booking

    target_yacht = db.scalar(select(Yacht).where(Yacht.id == target_yacht_id).with_for_update())
    if target_yacht is None or target_yacht.status != "ACTIVE":
        raise BookingNotFound("Target yacht not found")
    if _find_interval_conflict(
        db,
        yacht_id=target_yacht_id,
        start_at=booking.start_at,
        end_at=booking.end_at,
        now=current_time,
        exclude_booking_id=booking.id,
    ) is not None:
        raise BookingConflict("Target yacht interval is unavailable")

    target_captain = db.scalar(
        select(Captain)
        .join(YachtCaptainAssignment, YachtCaptainAssignment.captain_id == Captain.id)
        .where(
            YachtCaptainAssignment.yacht_id == target_yacht_id,
            YachtCaptainAssignment.active.is_(True),
            Captain.status == "ACTIVE",
        )
        .order_by(YachtCaptainAssignment.is_primary.desc())
    )
    source_yacht_id = booking.yacht_id
    previous_status = booking.status
    booking.transfer_from_yacht_id = source_yacht_id
    booking.yacht_id = target_yacht_id
    booking.captain_id = target_captain.id if target_captain else None
    _record_event(
        db,
        booking_id=booking.id,
        event_type="BOOKING_TRANSFERRED",
        from_status=previous_status,
        to_status=previous_status,
        actor_type=actor_type,
        actor_id=actor_id,
        reason=reason,
        now=current_time,
    )
    db.commit()
    return booking
