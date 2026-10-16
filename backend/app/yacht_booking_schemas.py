from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BookingCreate(BaseModel):
    yacht_id: str = Field(min_length=1, max_length=36)
    customer_name: str = Field(min_length=2, max_length=160)
    customer_phone: str = Field(min_length=7, max_length=40)
    customer_channel: str | None = Field(default=None, max_length=80)
    start_at: datetime
    end_at: datetime
    timezone: str = Field(default="Asia/Krasnoyarsk", max_length=64)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=160)

    @field_validator("customer_name", "customer_phone")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("value must not be blank")
        return normalized

    @field_validator("end_at")
    @classmethod
    def validate_interval(cls, value: datetime, info):
        start = info.data.get("start_at")
        if start is not None and value <= start:
            raise ValueError("end_at must be after start_at")
        return value


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    request_number: str
    yacht_id: str
    status: str
    start_at: datetime
    end_at: datetime
    hold_expires_at: datetime | None = None
    public_price_amount: Decimal | None = None
    public_price_currency: str | None = None
    prepayment_amount: Decimal | None = None
    prepayment_currency: str | None = None
    payment_status: str | None = None


class CaptainBookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    request_number: str
    yacht_id: str
    status: str
    start_at: datetime
    end_at: datetime
    hold_expires_at: datetime | None = None


class AvailabilityResponse(BaseModel):
    yacht_id: str
    requested_start_at: datetime
    requested_end_at: datetime
    available: bool
    alternatives: list[dict[str, datetime]] = Field(default_factory=list)


class AdminBookingResponse(BaseModel):
    booking_id: str
    request_number: str
    yacht_id: str
    yacht_name: str
    captain_id: str | None = None
    captain_name: str | None = None
    status: str
    customer_name: str
    customer_phone: str
    start_at: datetime
    end_at: datetime
    source: str
    internal_cost_amount: Decimal | None = None
    internal_cost_currency: str | None = None
    public_price_amount: Decimal | None = None
    public_price_currency: str | None = None
    payment_status: str
    transfer_from_yacht_id: str | None = None


class TransferBookingRequest(BaseModel):
    target_yacht_id: str = Field(min_length=1, max_length=36)
    reason: str | None = Field(default=None, max_length=500)


class YachtPricingUpdate(BaseModel):
    internal_cost_amount: Decimal | None = Field(default=None, ge=0)
    internal_cost_currency: str = Field(default="RUB", min_length=3, max_length=8)
    public_price_amount: Decimal | None = Field(default=None, ge=0)
    public_price_currency: str = Field(default="RUB", min_length=3, max_length=8)
    public_price_enabled: bool = False


class YachtPricingResponse(BaseModel):
    yacht_id: str
    internal_cost_amount: Decimal | None = None
    internal_cost_currency: str
    public_price_amount: Decimal | None = None
    public_price_currency: str
    public_price_enabled: bool
