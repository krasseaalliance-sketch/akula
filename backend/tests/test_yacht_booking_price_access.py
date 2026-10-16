from app.models import Base
from app.yacht_booking_models import BookingEvent, BookingRequest, Yacht
from app.yacht_booking_schemas import BookingResponse
from app.yacht_booking_schemas import BookingCreate
from app.yacht_booking_service import create_booking_request

from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.yacht_booking_models import Captain, YachtCaptainAssignment


def test_internal_cost_and_public_price_are_distinct_storage_fields():
    assert "internal_cost_amount" in Yacht.__table__.c
    assert "public_price_amount" in Yacht.__table__.c
    assert "price_amount" not in BookingRequest.__table__.c
    assert "public_price_amount" in BookingRequest.__table__.c
    assert "prepayment_amount" in BookingRequest.__table__.c


def test_public_booking_response_has_no_internal_cost_field():
    assert "internal_cost_amount" not in BookingResponse.model_fields
    assert "public_price_amount" in BookingResponse.model_fields
    assert "internal_cost_currency" not in BookingResponse.model_fields


def test_booking_snapshots_only_explicitly_enabled_public_price():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[Yacht.__table__, Captain.__table__, YachtCaptainAssignment.__table__, BookingRequest.__table__, BookingEvent.__table__],
    )
    with Session(engine) as db:
        yacht = Yacht(
            slug="price-check",
            name="Price Check",
            internal_cost_amount=50000,
            public_price_amount=90000,
            public_price_enabled=False,
        )
        db.add(yacht)
        db.commit()
        booking = create_booking_request(
            db,
            BookingCreate(
                yacht_id=yacht.id,
                customer_name="Иван",
                customer_phone="+79990000000",
                start_at=datetime(2026, 10, 17, 14),
                end_at=datetime(2026, 10, 17, 18),
                idempotency_key="price-check-1",
            ),
        )
        assert booking.public_price_amount is None
        assert booking.prepayment_amount is None


def test_booking_snapshots_enabled_public_price_without_internal_cost():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[Yacht.__table__, Captain.__table__, YachtCaptainAssignment.__table__, BookingRequest.__table__, BookingEvent.__table__],
    )
    with Session(engine) as db:
        yacht = Yacht(
            slug="price-enabled",
            name="Price Enabled",
            internal_cost_amount=50000,
            internal_cost_currency="RUB",
            public_price_amount=90000,
            public_price_currency="RUB",
            public_price_enabled=True,
        )
        db.add(yacht)
        db.commit()
        booking = create_booking_request(
            db,
            BookingCreate(
                yacht_id=yacht.id,
                customer_name="Иван",
                customer_phone="+79990000000",
                start_at=datetime(2026, 10, 17, 14),
                end_at=datetime(2026, 10, 17, 18),
                idempotency_key="price-enabled-1",
            ),
        )

        assert booking.public_price_amount == 90000
        assert booking.prepayment_amount == 27000
        assert not hasattr(booking, "internal_cost_amount")
