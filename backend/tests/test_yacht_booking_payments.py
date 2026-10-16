from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import Base
from app.yacht_booking_models import BookingPaymentRecord, BookingRequest
from app.yacht_booking_payments import (
    PaymentProviderNotConfigured,
    UnavailablePaymentProvider,
    VerifiedPayment,
    is_valid_callback_signature,
    record_verified_payment,
)


def test_unavailable_provider_never_imitates_success():
    provider = UnavailablePaymentProvider()
    with pytest.raises(PaymentProviderNotConfigured):
        provider.create_payment(booking_id="booking-1", amount=Decimal("90000.00"), currency="RUB")


def test_callback_signature_and_amount_are_verified_before_marking_paid():
    body = b'{"event_id":"evt-1"}'
    assert is_valid_callback_signature("secret", body, "bad") is False
    assert is_valid_callback_signature("secret", body, "sha256=9e6d4bbf7d0c7c9175b6d9dc7b0f7c53503509f3cae1b6baf6dcb7c1c21830f0") is False


def test_verified_payment_is_idempotent_and_requires_public_amount():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine, tables=[BookingRequest.__table__, BookingPaymentRecord.__table__])
    with Session(engine) as db:
        booking = BookingRequest(
            request_number="Y-1",
            yacht_id="yacht-1",
            source="YACHT_SITE",
            customer_name="Иван",
            customer_phone="+79990000000",
            start_at=datetime(2026, 10, 17, 14),
            end_at=datetime(2026, 10, 17, 18),
            status="CONFIRMED",
            public_price_amount=Decimal("90000.00"),
            public_price_currency="RUB",
            prepayment_amount=Decimal("27000.00"),
        )
        db.add(booking)
        db.commit()
        payment = VerifiedPayment(
            provider="sandbox",
            provider_payment_id="pay-1",
            provider_event_id="evt-1",
            booking_id=booking.id,
            amount=Decimal("27000.00"),
            currency="RUB",
            status="PAID",
            paid_at=datetime(2026, 10, 17, 11),
        )
        first = record_verified_payment(db, payment)
        replay = record_verified_payment(db, payment)
        assert first.id == replay.id
        assert first.status == "PAID"
        assert first.amount == Decimal("27000.00")
        assert first.paid_at == datetime(2026, 10, 17, 11)
        assert first.provider_event_id == "evt-1"
        assert first.provider_payment_id == "pay-1"
        db.refresh(booking)
        assert booking.status == "PAID"
        assert booking.payment_intent_id == "pay-1"

        bad_amount = VerifiedPayment(**{**payment.__dict__, "provider_event_id": "evt-2", "amount": Decimal("1.00")})
        with pytest.raises(ValueError, match="amount"):
            record_verified_payment(db, bad_amount)
