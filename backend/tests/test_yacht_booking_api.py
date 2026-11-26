from datetime import datetime, timedelta
from urllib.parse import urlsplit

from app.db import get_db
from app.main import app
from app.models import Base
from app.yacht_booking_actions import issue_captain_action_tokens
from app.yacht_booking_models import (
    BookingActionToken,
    BookingEvent,
    BookingRequest,
    Captain,
    Yacht,
    YachtCaptainAssignment,
)
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def test_public_booking_endpoint_returns_safe_confirmation_and_rejects_conflict():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Yacht.__table__,
            Captain.__table__,
            YachtCaptainAssignment.__table__,
            BookingRequest.__table__,
            BookingEvent.__table__,
            BookingActionToken.__table__,
        ],
    )
    with Session(engine) as setup:
        yacht = Yacht(
            slug="api-azimut",
            name="Азимут",
            internal_cost_amount=50000,
            public_price_amount=90000,
            public_price_enabled=True,
        )
        captain = Captain(name="Михалыч")
        setup.add_all([yacht, captain])
        setup.flush()
        setup.add(YachtCaptainAssignment(yacht_id=yacht.id, captain_id=captain.id))
        setup.commit()
        yacht_id = yacht.id

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        booking_start = datetime.utcnow() + timedelta(days=1)
        booking_start = booking_start.replace(hour=14, minute=0, second=0, microsecond=0)
        payload = {
            "yacht_id": yacht_id,
            "customer_name": "Иван",
            "customer_phone": "+79990000000",
            "start_at": booking_start.isoformat(),
            "end_at": booking_start.replace(hour=18).isoformat(),
            "idempotency_key": "api-request-1",
        }
        first = client.post("/api/yacht-booking/public/requests", json=payload)
        with Session(engine) as action_db:
            booking = action_db.get(BookingRequest, first.json()["id"])
            booking_id = booking.id
            links = issue_captain_action_tokens(
                action_db,
                booking,
                base_url="https://xn--example.test",
                now=booking_start.replace(hour=10),
            )
        action_response = client.get(urlsplit(links["confirm"]).path)
        confirmed = client.get(f"/api/yacht-booking/public/requests/{booking_id}")
        conflict = client.post(
            "/api/yacht-booking/public/requests",
            json={**payload, "idempotency_key": "api-request-2", "start_at": booking_start.replace(hour=15).isoformat()},
        )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert first.status_code == 201
    assert action_response.status_code == 200
    assert action_response.json()["status"] == "CONFIRMED"
    assert "public_price_amount" not in action_response.json()
    assert "payment_status" not in action_response.json()
    assert first.json()["status"] == "PENDING_CAPTAIN"
    assert first.json()["public_price_amount"] is None
    assert first.json()["prepayment_amount"] is None
    assert confirmed.status_code == 200
    assert confirmed.json()["public_price_amount"] == "90000.00"
    assert confirmed.json()["prepayment_amount"] == "27000.00"
    assert "customer_name" not in first.json()
    assert "internal_cost_amount" not in first.json()
    assert conflict.status_code == 409
    assert "internal_cost_amount" not in conflict.json()
