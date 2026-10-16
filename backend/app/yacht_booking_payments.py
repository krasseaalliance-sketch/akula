from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import hashlib
import hmac
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from .yacht_booking_models import BookingPaymentRecord, BookingRequest


class PaymentProviderNotConfigured(RuntimeError):
    pass


class PaymentProvider(Protocol):
    def create_payment(self, *, booking_id: str, amount: Decimal, currency: str) -> "PaymentIntent": ...

    def verify_callback(self, *, headers: dict[str, str], body: bytes) -> "VerifiedPayment": ...


@dataclass(frozen=True)
class PaymentIntent:
    provider: str
    provider_payment_id: str
    checkout_url: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class VerifiedPayment:
    provider: str
    provider_event_id: str
    booking_id: str
    amount: Decimal
    currency: str
    status: str
    provider_payment_id: str | None = None
    paid_at: datetime | None = None


class UnavailablePaymentProvider:
    def create_payment(self, *, booking_id: str, amount: Decimal, currency: str) -> PaymentIntent:
        raise PaymentProviderNotConfigured("PAYMENT_NOT_CONFIGURED")

    def verify_callback(self, *, headers: dict[str, str], body: bytes) -> VerifiedPayment:
        raise PaymentProviderNotConfigured("PAYMENT_NOT_CONFIGURED")


def is_valid_callback_signature(secret: str, body: bytes, signature: str) -> bool:
    if not secret or not signature.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.removeprefix("sha256="))


def record_verified_payment(db: Session, payment: VerifiedPayment) -> BookingPaymentRecord:
    existing = db.scalar(
        select(BookingPaymentRecord).where(
            BookingPaymentRecord.provider == payment.provider,
            BookingPaymentRecord.provider_event_id == payment.provider_event_id,
        )
    )
    if existing is not None:
        return existing
    booking = db.scalar(select(BookingRequest).where(BookingRequest.id == payment.booking_id).with_for_update())
    if booking is None:
        raise ValueError("booking not found")
    if booking.prepayment_amount is None:
        raise ValueError("public price is not configured")
    if booking.prepayment_currency != payment.currency or booking.prepayment_amount != payment.amount:
        raise ValueError("payment amount or currency mismatch")
    if booking.status not in {"CONFIRMED", "PAYMENT_PENDING"}:
        raise ValueError("booking is not payable")
    if payment.status not in {"PAID", "FAILED"}:
        raise ValueError("unsupported payment status")
    record = BookingPaymentRecord(
        booking_id=booking.id,
        provider=payment.provider,
        provider_payment_id=payment.provider_payment_id or payment.provider_event_id,
        provider_event_id=payment.provider_event_id,
        amount=payment.amount,
        currency=payment.currency,
        status=payment.status,
        paid_at=payment.paid_at,
    )
    db.add(record)
    if payment.status == "PAID":
        booking.status = "PAID"
        booking.payment_status = "PAID"
    else:
        booking.status = "PAYMENT_FAILED"
        booking.payment_status = "FAILED"
    booking.payment_intent_id = payment.provider_payment_id or payment.provider_event_id
    db.commit()
    return record
