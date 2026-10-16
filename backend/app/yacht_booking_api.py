from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api import current_user, require_perm
from .db import get_db
from .models import User
from .yacht_booking_models import BookingRequest, Captain, Yacht
from .yacht_booking_actions import ActionTokenError, consume_captain_action
from .yacht_booking_schemas import (
    AdminBookingResponse,
    AvailabilityResponse,
    BookingCreate,
    BookingResponse,
    CaptainBookingResponse,
    TransferBookingRequest,
    YachtPricingResponse,
    YachtPricingUpdate,
)
from .yacht_booking_service import (
    BookingConflict,
    BookingIdempotencyConflict,
    BookingNotFound,
    BookingStateError,
    create_booking_request,
    get_public_availability,
    transfer_confirmed_booking,
)
from .yacht_booking_payments import PaymentProviderNotConfigured, UnavailablePaymentProvider


router = APIRouter(prefix="/api/yacht-booking", tags=["yacht-booking"])

PUBLIC_FINANCIAL_STATUSES = {"CONFIRMED", "PAYMENT_PENDING", "PAID", "PAYMENT_FAILED"}


def _public_booking_response(booking: BookingRequest) -> BookingResponse:
    response = BookingResponse.model_validate(booking)
    if booking.status not in PUBLIC_FINANCIAL_STATUSES:
        return response.model_copy(
            update={
                "public_price_amount": None,
                "public_price_currency": None,
                "prepayment_amount": None,
                "prepayment_currency": None,
                "payment_status": "PENDING_CONFIRMATION",
            }
        )
    return response


def _booking_error(exc: Exception) -> HTTPException:
    if isinstance(exc, BookingNotFound):
        return HTTPException(status_code=404, detail="Yacht or booking not found")
    if isinstance(exc, (BookingConflict, BookingIdempotencyConflict)):
        return HTTPException(status_code=409, detail="Requested interval is unavailable")
    if isinstance(exc, BookingStateError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=500, detail="Booking operation failed")


@router.get("/public/availability", response_model=AvailabilityResponse)
def public_availability(
    yacht_id: str = Query(min_length=1, max_length=36),
    start_at: datetime = Query(),
    end_at: datetime = Query(),
    db: Session = Depends(get_db),
):
    try:
        return get_public_availability(
            db,
            yacht_id=yacht_id,
            start_at=start_at,
            end_at=end_at,
        )
    except (BookingNotFound, BookingStateError) as exc:
        raise _booking_error(exc) from exc


@router.post("/public/requests", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
def public_create_booking(
    payload: BookingCreate,
    request: Request,
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    if payload.idempotency_key is None and idempotency_header:
        payload = payload.model_copy(update={"idempotency_key": idempotency_header})
    try:
        booking = create_booking_request(db, payload, source="YACHT_SITE")
    except (BookingConflict, BookingIdempotencyConflict, BookingNotFound, BookingStateError) as exc:
        raise _booking_error(exc) from exc
    return _public_booking_response(booking)


@router.get("/public/requests/{booking_id}", response_model=BookingResponse)
def public_get_booking(booking_id: str, db: Session = Depends(get_db)):
    booking = db.scalar(select(BookingRequest).where(BookingRequest.id == booking_id))
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return _public_booking_response(booking)


@router.post("/public/requests/{booking_id}/payment")
def public_create_payment(booking_id: str, db: Session = Depends(get_db)):
    booking = db.scalar(select(BookingRequest).where(BookingRequest.id == booking_id))
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.status not in {"CONFIRMED", "PAYMENT_PENDING"}:
        raise HTTPException(status_code=409, detail="Booking is not payable")
    if booking.prepayment_amount is None:
        raise HTTPException(status_code=409, detail="PUBLIC_PRICE_NOT_CONFIGURED")
    try:
        UnavailablePaymentProvider().create_payment(
            booking_id=booking.id,
            amount=booking.prepayment_amount,
            currency=booking.prepayment_currency,
        )
    except PaymentProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail="PAYMENT_NOT_CONFIGURED") from exc
    raise HTTPException(status_code=503, detail="PAYMENT_NOT_CONFIGURED")


@router.get("/captain/actions/{raw_token}", response_model=CaptainBookingResponse)
def captain_action(raw_token: str, db: Session = Depends(get_db)):
    try:
        booking = consume_captain_action(db, raw_token)
    except ActionTokenError as exc:
        raise HTTPException(status_code=410, detail="Action link is invalid or expired") from exc
    return CaptainBookingResponse.model_validate(booking)


def _admin_response(booking: BookingRequest, yacht: Yacht, captain: Captain | None) -> AdminBookingResponse:
    return AdminBookingResponse(
        booking_id=booking.id,
        request_number=booking.request_number,
        yacht_id=yacht.id,
        yacht_name=yacht.name,
        captain_id=captain.id if captain else None,
        captain_name=captain.name if captain else None,
        status=booking.status,
        customer_name=booking.customer_name,
        customer_phone=booking.customer_phone,
        start_at=booking.start_at,
        end_at=booking.end_at,
        source=booking.source,
        internal_cost_amount=yacht.internal_cost_amount,
        internal_cost_currency=yacht.internal_cost_currency,
        public_price_amount=booking.public_price_amount,
        public_price_currency=booking.public_price_currency,
        payment_status=booking.payment_status,
        transfer_from_yacht_id=booking.transfer_from_yacht_id,
    )


@router.get("/admin/requests", response_model=list[AdminBookingResponse])
def admin_list_bookings(
    workspace_id: str = Query(min_length=1, max_length=36),
    status_filter: str | None = Query(default=None, alias="status"),
    yacht_id: str | None = Query(default=None),
    captain_id: str | None = Query(default=None),
    from_at: datetime | None = Query(default=None),
    to_at: datetime | None = Query(default=None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_perm(db, user, workspace_id, "yacht.manage")
    statement = (
        select(BookingRequest, Yacht, Captain)
        .join(Yacht, Yacht.id == BookingRequest.yacht_id)
        .outerjoin(Captain, Captain.id == BookingRequest.captain_id)
        .where(Yacht.workspace_id == workspace_id)
        .order_by(BookingRequest.start_at.asc())
    )
    if status_filter:
        statement = statement.where(BookingRequest.status == status_filter)
    if yacht_id:
        statement = statement.where(BookingRequest.yacht_id == yacht_id)
    if captain_id:
        statement = statement.where(BookingRequest.captain_id == captain_id)
    if from_at:
        statement = statement.where(BookingRequest.end_at >= from_at)
    if to_at:
        statement = statement.where(BookingRequest.start_at <= to_at)
    rows = db.execute(statement).all()
    return [_admin_response(booking, yacht, captain) for booking, yacht, captain in rows]


@router.patch("/admin/yachts/{yacht_id}/pricing", response_model=YachtPricingResponse)
def admin_update_yacht_pricing(
    yacht_id: str,
    payload: YachtPricingUpdate,
    workspace_id: str = Query(min_length=1, max_length=36),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_perm(db, user, workspace_id, "yacht.manage")
    yacht = db.scalar(select(Yacht).where(Yacht.id == yacht_id, Yacht.workspace_id == workspace_id).with_for_update())
    if yacht is None:
        raise HTTPException(status_code=404, detail="Yacht not found")
    if payload.public_price_enabled and payload.public_price_amount is None:
        raise HTTPException(status_code=422, detail="PUBLIC_PRICE_AMOUNT_REQUIRED")
    yacht.internal_cost_amount = payload.internal_cost_amount
    yacht.internal_cost_currency = payload.internal_cost_currency.upper()
    yacht.public_price_amount = payload.public_price_amount
    yacht.public_price_currency = payload.public_price_currency.upper()
    yacht.public_price_enabled = payload.public_price_enabled
    db.commit()
    return {
        "yacht_id": yacht.id,
        "internal_cost_amount": yacht.internal_cost_amount,
        "internal_cost_currency": yacht.internal_cost_currency,
        "public_price_amount": yacht.public_price_amount,
        "public_price_currency": yacht.public_price_currency,
        "public_price_enabled": yacht.public_price_enabled,
    }


@router.post("/admin/requests/{booking_id}/transfer", response_model=AdminBookingResponse)
def admin_transfer_booking(
    booking_id: str,
    payload: TransferBookingRequest,
    workspace_id: str = Query(min_length=1, max_length=36),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_perm(db, user, workspace_id, "yacht.manage")
    row = db.execute(
        select(BookingRequest, Yacht).join(Yacht, Yacht.id == BookingRequest.yacht_id).where(
            BookingRequest.id == booking_id,
            Yacht.workspace_id == workspace_id,
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    target = db.get(Yacht, payload.target_yacht_id)
    if target is None or target.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Target yacht not found")
    try:
        booking = transfer_confirmed_booking(
            db,
            booking_id,
            target_yacht_id=payload.target_yacht_id,
            actor_type="OWNER_ADMIN",
            actor_id=user.id,
            reason=payload.reason,
        )
    except (BookingConflict, BookingNotFound, BookingStateError) as exc:
        raise _booking_error(exc) from exc
    yacht = db.get(Yacht, booking.yacht_id)
    captain = db.get(Captain, booking.captain_id) if booking.captain_id else None
    return _admin_response(booking, yacht, captain)
