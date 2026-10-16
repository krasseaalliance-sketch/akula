from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import current_user
from app.db import get_db
from app.main import app
from app.models import Base, User, Workspace, WorkspaceMember
from app.yacht_booking_models import (
    BookingEvent,
    BookingRequest,
    Captain,
    Yacht,
    YachtCaptainAssignment,
)
from app.yacht_booking_schemas import BookingCreate
from app.yacht_booking_service import create_booking_request


def test_owner_admin_endpoint_can_see_internal_cost_but_public_cannot():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Workspace.__table__,
            WorkspaceMember.__table__,
            Yacht.__table__,
            Captain.__table__,
            YachtCaptainAssignment.__table__,
            BookingRequest.__table__,
            BookingEvent.__table__,
        ],
    )
    with Session(engine) as setup:
        owner = User(
            email="owner@example.test",
            name="Owner",
            password_hash="hash",
            status="ACTIVE",
        )
        setup.add(owner)
        setup.flush()
        workspace = Workspace(name="Yacht Owner", slug="yacht-owner", owner_id=owner.id)
        setup.add(workspace)
        setup.flush()
        setup.add(WorkspaceMember(workspace_id=workspace.id, user_id=owner.id, role="OWNER", status="ACTIVE"))
        yacht = Yacht(
            workspace_id=workspace.id,
            slug="admin-azimut",
            name="Азимут",
            internal_cost_amount=50000,
            public_price_amount=90000,
            public_price_enabled=True,
        )
        setup.add(yacht)
        setup.flush()
        booking = create_booking_request(
            setup,
            BookingCreate(
                yacht_id=yacht.id,
                customer_name="Иван",
                customer_phone="+79990000000",
                start_at=datetime(2026, 10, 17, 14),
                end_at=datetime(2026, 10, 17, 18),
                idempotency_key="admin-request-1",
            ),
        )
        owner_id = owner.id
        workspace_id = workspace.id
        booking_id = booking.id

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: Session(engine).get(User, owner_id)
    try:
        response = TestClient(app).get(
            f"/api/yacht-booking/admin/requests?workspace_id={workspace_id}"
        )
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(current_user, None)

    assert response.status_code == 200
    assert response.json()[0]["booking_id"] == booking_id
    assert response.json()[0]["internal_cost_amount"] == "50000.00"
    assert response.json()[0]["public_price_amount"] == "90000.00"


def test_owner_can_set_public_price_and_internal_cost_through_protected_endpoint():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[User.__table__, Workspace.__table__, WorkspaceMember.__table__, Yacht.__table__],
    )
    with Session(engine) as setup:
        owner = User(email="pricing-owner@example.test", name="Owner", password_hash="hash", status="ACTIVE")
        setup.add(owner)
        setup.flush()
        workspace = Workspace(name="Pricing Workspace", slug="pricing-workspace", owner_id=owner.id)
        setup.add(workspace)
        setup.flush()
        setup.add(WorkspaceMember(workspace_id=workspace.id, user_id=owner.id, role="OWNER", status="ACTIVE"))
        yacht = Yacht(workspace_id=workspace.id, slug="pricing-yacht", name="Pricing Yacht")
        setup.add(yacht)
        setup.commit()
        owner_id, workspace_id, yacht_id = owner.id, workspace.id, yacht.id

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: Session(engine).get(User, owner_id)
    try:
        response = TestClient(app).patch(
            f"/api/yacht-booking/admin/yachts/{yacht_id}/pricing?workspace_id={workspace_id}",
            json={
                "internal_cost_amount": "50000.00",
                "internal_cost_currency": "RUB",
                "public_price_amount": "90000.00",
                "public_price_currency": "RUB",
                "public_price_enabled": True,
            },
        )
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(current_user, None)

    assert response.status_code == 200
    assert response.json()["internal_cost_amount"] == "50000.00"
    assert response.json()["public_price_amount"] == "90000.00"
    assert response.json()["public_price_enabled"] is True
