from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base
from app.yacht_booking_models import BookingEvent, BookingRequest, Yacht


def test_payment_endpoint_reports_not_configured_instead_of_fake_success():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[Yacht.__table__, BookingRequest.__table__, BookingEvent.__table__])
    with Session(engine) as db:
        yacht = Yacht(slug="payment", name="Payment")
        db.add(yacht)
        db.flush()
        booking = BookingRequest(
            request_number="Y-PAY",
            yacht_id=yacht.id,
            source="YACHT_SITE",
            customer_name="Иван",
            customer_phone="+79990000000",
            start_at=datetime(2026, 10, 17, 14),
            end_at=datetime(2026, 10, 17, 18),
            status="CONFIRMED",
            public_price_amount=90000,
            public_price_currency="RUB",
            prepayment_amount=27000,
        )
        db.add(booking)
        db.commit()
        booking_id = booking.id

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).post(f"/api/yacht-booking/public/requests/{booking_id}/payment")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert response.json() == {"detail": "PAYMENT_NOT_CONFIGURED"}
