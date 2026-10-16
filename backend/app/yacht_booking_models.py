from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base, Timestamped, new_id


BOOKING_STATUSES = {
    "PENDING_CAPTAIN",
    "CONFIRMED",
    "DECLINED",
    "EXPIRED",
    "CANCELLED",
    "PAYMENT_PENDING",
    "PAID",
    "PAYMENT_FAILED",
    "TRANSFER_PENDING",
}
BOOKING_ACTIVE_STATUSES = {
    "PENDING_CAPTAIN",
    "CONFIRMED",
    "PAYMENT_PENDING",
    "PAID",
    "TRANSFER_PENDING",
}
BOOKING_TERMINAL_STATUSES = {"DECLINED", "EXPIRED", "CANCELLED", "PAID", "PAYMENT_FAILED"}


class Yacht(Timestamped, Base):
    __tablename__ = "yachts"
    __table_args__ = (UniqueConstraint("slug", name="uq_yachts_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str | None] = mapped_column(ForeignKey("workspaces.id"), nullable=True, index=True)
    slug: Mapped[str] = mapped_column(String(160), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    boarding_location: Mapped[str | None] = mapped_column(String(300), nullable=True)
    internal_cost_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    internal_cost_currency: Mapped[str] = mapped_column(String(8), default="RUB")
    public_price_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    public_price_currency: Mapped[str] = mapped_column(String(8), default="RUB")
    public_price_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Krasnoyarsk")
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", index=True)
    public_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class Captain(Timestamped, Base):
    __tablename__ = "captains"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    max_recipient_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    preferred_channel: Mapped[str] = mapped_column(String(32), default="SECURE_LINK")
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", index=True)


class YachtCaptainAssignment(Base):
    __tablename__ = "yacht_captain_assignments"
    __table_args__ = (
        UniqueConstraint("yacht_id", "captain_id", name="uq_yacht_captain_assignment"),
        Index("ix_yacht_captain_assignment_active", "yacht_id", "active"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    yacht_id: Mapped[str] = mapped_column(ForeignKey("yachts.id", ondelete="CASCADE"), index=True)
    captain_id: Mapped[str] = mapped_column(ForeignKey("captains.id", ondelete="CASCADE"), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class BookingRequest(Timestamped, Base):
    __tablename__ = "booking_requests"
    __table_args__ = (
        UniqueConstraint("request_number", name="uq_booking_requests_request_number"),
        UniqueConstraint("source", "idempotency_key", name="uq_booking_requests_source_idempotency"),
        CheckConstraint("end_at > start_at", name="ck_booking_requests_interval"),
        CheckConstraint(
            "status IN ('PENDING_CAPTAIN','CONFIRMED','DECLINED','EXPIRED','CANCELLED','PAYMENT_PENDING','PAID','PAYMENT_FAILED','TRANSFER_PENDING')",
            name="ck_booking_requests_status",
        ),
        Index("ix_booking_requests_yacht_interval", "yacht_id", "start_at", "end_at"),
        Index("ix_booking_requests_hold_expiry", "status", "hold_expires_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    request_number: Mapped[str] = mapped_column(String(32), index=True)
    yacht_id: Mapped[str] = mapped_column(ForeignKey("yachts.id"), index=True)
    captain_id: Mapped[str | None] = mapped_column(ForeignKey("captains.id"), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(48), default="YACHT_SITE", index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(160))
    customer_phone: Mapped[str] = mapped_column(String(40))
    customer_channel: Mapped[str | None] = mapped_column(String(80), nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Krasnoyarsk")
    status: Mapped[str] = mapped_column(String(32), default="PENDING_CAPTAIN", index=True)
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    decision_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    public_price_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    public_price_currency: Mapped[str] = mapped_column(String(8), default="RUB")
    prepayment_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    prepayment_currency: Mapped[str] = mapped_column(String(8), default="RUB")
    payment_status: Mapped[str] = mapped_column(String(32), default="NOT_CONFIGURED")
    payment_intent_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    transfer_from_yacht_id: Mapped[str | None] = mapped_column(ForeignKey("yachts.id"), nullable=True)


class BookingEvent(Base):
    __tablename__ = "booking_events"
    __table_args__ = (Index("ix_booking_events_booking_created", "booking_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    booking_id: Mapped[str] = mapped_column(ForeignKey("booking_requests.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(32), default="SYSTEM")
    actor_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class BookingNotification(Timestamped, Base):
    __tablename__ = "booking_notifications"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_booking_notifications_idempotency"),
        Index("ix_booking_notifications_retry", "status", "next_attempt_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    booking_id: Mapped[str | None] = mapped_column(ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(32))
    recipient_ref: Mapped[str] = mapped_column(String(200))
    template: Mapped[str] = mapped_column(String(80))
    idempotency_key: Mapped[str] = mapped_column(String(200), index=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class BookingPaymentRecord(Timestamped, Base):
    __tablename__ = "booking_payment_records"
    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_booking_payment_provider_event"),
        Index("ix_booking_payment_booking", "booking_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    booking_id: Mapped[str] = mapped_column(ForeignKey("booking_requests.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(64))
    provider_payment_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    provider_event_id: Mapped[str] = mapped_column(String(200))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(32), index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class BookingActionToken(Base):
    __tablename__ = "booking_action_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_booking_action_token_hash"),
        Index("ix_booking_action_tokens_booking", "booking_id", "action"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    booking_id: Mapped[str] = mapped_column(ForeignKey("booking_requests.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(16))
    token_hash: Mapped[str] = mapped_column(String(128), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
