from __future__ import annotations

import hmac
import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .max_integration import MaxApiError, MaxBotClient
from .models import (
    ConstructiveBankBridgeEvent,
    ConstructiveBankBridgeInstance,
    ConstructiveCabinet,
    ConstructiveMaxBinding,
    ConstructiveOrganization,
    ConstructiveSpace,
    User,
)


MAX_BRIDGE_BODY_BYTES = 16 * 1024


class LimitedBridgeRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def limited(request: Request):
            length = request.headers.get("content-length")
            if length is not None:
                if not length.isascii() or not length.isdecimal():
                    raise HTTPException(status_code=400, detail="Invalid Content-Length")
                # Compare as decimal strings before conversion, including long headers.
                length = length.lstrip("0") or "0"
                ceiling = str(MAX_BRIDGE_BODY_BYTES)
                if (len(length), length) > (len(ceiling), ceiling):
                    raise HTTPException(status_code=413, detail="Bridge request body too large")

            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BRIDGE_BODY_BYTES:
                    raise HTTPException(status_code=413, detail="Bridge request body too large")
                body.extend(chunk)

            replayed = False

            async def receive_body():
                nonlocal replayed
                if replayed:
                    return await request.receive()
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            return await handler(Request(request.scope, receive_body))

        return limited


router = APIRouter(
    prefix="/api/constructive/bank-bridge",
    tags=["constructive-bank-bridge"],
    route_class=LimitedBridgeRoute,
)
bearer = HTTPBearer(auto_error=False)
INSTANCE_KEY_HEADER = "x-bank-bridge-instance-key"


class BankBridgeEventIn(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    source_package: str = Field(min_length=1, max_length=255)
    is_test: bool = False
    kind: str = Field(pattern="^(DEBIT|REFUND|REVIEW)$")
    card_last4: str | None = Field(default=None, pattern=r"^\d{4}$")
    card_owner_name: str | None = Field(default=None, min_length=1, max_length=160)
    amount_minor: int | None = Field(default=None, ge=0)
    currency: str = Field(default="RUB", pattern="^RUB$")
    occurred_at_ms: int = Field(ge=0)

    @field_validator("event_id", "device_id", "source_package")
    @classmethod
    def no_control_chars(cls, value: str) -> str:
        if any(ord(char) < 32 for char in value):
            raise ValueError("control characters are not allowed")
        return value.strip()

    @field_validator("card_owner_name")
    @classmethod
    def clean_owner_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("invalid card owner name")
        return value


class BankBridgeHeartbeatIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=128)
    app_version: str = Field(min_length=1, max_length=32)

    @field_validator("device_id", "app_version")
    @classmethod
    def heartbeat_text(cls, value: str) -> str:
        if any(ord(char) < 32 for char in value):
            raise ValueError("control characters are not allowed")
        return value.strip()


class BankBridgeSupportIn(BaseModel):
    request_id: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("request_id", "device_id", "message")
    @classmethod
    def support_text(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(char) < 32 and char not in "\n\r\t" for char in value):
            raise ValueError("control characters are not allowed")
        return value


def _authorized(credentials: HTTPAuthorizationCredentials | None, payload: BankBridgeEventIn) -> bool:
    settings = get_settings()
    if payload.is_test and settings.bank_bridge_allow_test_mode:
        return True
    expected = (settings.asmet_bank_bridge_token or "").strip()
    supplied = credentials.credentials if credentials else ""
    return bool(expected and supplied and hmac.compare_digest(supplied.encode(), expected.encode()))


def _instance_key_hash(instance_key: str) -> str:
    return hashlib.sha256(instance_key.encode("utf-8")).hexdigest()


def register_bridge_instance(db: Session, *, instance_key: str, device_id: str) -> ConstructiveBankBridgeInstance:
    """Register or touch an installation without ever persisting its raw key."""
    normalized_key = instance_key.strip()
    if len(normalized_key) < 32 or len(normalized_key) > 256:
        raise HTTPException(status_code=401, detail="Bridge instance key required")
    key_hash = _instance_key_hash(normalized_key)
    instance = db.scalar(select(ConstructiveBankBridgeInstance).where(
        ConstructiveBankBridgeInstance.instance_key_hash == key_hash
    ))
    now = datetime.utcnow()
    if instance is None:
        instance = ConstructiveBankBridgeInstance(
            instance_key_hash=key_hash,
            device_id=device_id,
            status="ACTIVE",
            first_seen_at=now,
            last_seen_at=now,
        )
        db.add(instance)
        db.flush()
    elif instance.status != "ACTIVE":
        raise HTTPException(status_code=403, detail="BRIDGE_INSTANCE_REVOKED")
    else:
        if instance.device_id != device_id:
            raise HTTPException(status_code=403, detail="BRIDGE_INSTANCE_DEVICE_MISMATCH")
        instance.last_seen_at = now
    return instance


def _creator_support_binding(db: Session, organization_id: str):
    organization = db.get(ConstructiveOrganization, organization_id)
    if organization is None or organization.status != "ACTIVE":
        raise HTTPException(status_code=503, detail="Constructive organization is not available")

    owner_id = None
    if organization.space_id:
        space = db.get(ConstructiveSpace, organization.space_id)
        if space is not None:
            owner_id = space.owner_id
    if owner_id is None:
        cabinet = db.scalar(select(ConstructiveCabinet).where(
            ConstructiveCabinet.organization_id == organization.id,
            ConstructiveCabinet.role == "CREATOR",
            ConstructiveCabinet.status == "ACTIVE",
        ).order_by(ConstructiveCabinet.created_at.asc()))
        owner_id = cabinet.user_id if cabinet is not None else None

    creator = db.get(User, owner_id) if owner_id else None
    if creator is None or creator.status != "ACTIVE":
        raise HTTPException(status_code=503, detail="Constructive creator is not available")
    binding = db.scalar(select(ConstructiveMaxBinding).where(
        ConstructiveMaxBinding.organization_id == organization.id,
        ConstructiveMaxBinding.user_id == creator.id,
    ))
    if binding is None or not str(binding.max_user_id).strip():
        raise HTTPException(status_code=503, detail="Constructive creator MAX account is not linked")
    return organization, binding


@router.post("/heartbeat")
def receive_heartbeat(
    payload: BankBridgeHeartbeatIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """Keep the remote-control path alive even when no bank event is pending."""
    instance_key = request.headers.get(INSTANCE_KEY_HEADER, "")
    instance = register_bridge_instance(db, instance_key=instance_key, device_id=payload.device_id)
    db.commit()
    return {
        "status": instance.status,
        "instance_id": instance.id,
        "poll_after_seconds": 900,
        "commands": [],
    }


@router.post("/events", status_code=202)
def receive_event(
    payload: BankBridgeEventIn,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if not _authorized(credentials, payload):
        raise HTTPException(status_code=401, detail="Bridge authentication required")

    instance_key = request.headers.get(INSTANCE_KEY_HEADER, "")
    register_bridge_instance(db, instance_key=instance_key, device_id=payload.device_id)

    existing = db.scalar(select(ConstructiveBankBridgeEvent).where(ConstructiveBankBridgeEvent.event_id == payload.event_id))
    if existing is not None:
        return {"accepted": True, "duplicate": True}

    occurred_at = datetime.fromtimestamp(payload.occurred_at_ms / 1000, tz=timezone.utc).replace(tzinfo=None)
    db.add(ConstructiveBankBridgeEvent(
        event_id=payload.event_id,
        device_id=payload.device_id,
        source_package=payload.source_package,
        is_test=payload.is_test,
        kind=payload.kind,
        card_last4=payload.card_last4,
        card_owner_name=payload.card_owner_name,
        amount_minor=payload.amount_minor,
        currency=payload.currency,
        occurred_at=occurred_at,
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(ConstructiveBankBridgeEvent).where(ConstructiveBankBridgeEvent.event_id == payload.event_id)) is not None:
            return {"accepted": True, "duplicate": True}
        raise
    return {"accepted": True, "duplicate": False}


@router.post("/support", status_code=202)
def send_support_message(
    payload: BankBridgeSupportIn,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    """Deliver Bridge support requests only to the configured Creator in ProMan."""
    settings = get_settings()
    expected = (settings.asmet_bank_bridge_token or "").strip()
    supplied = credentials.credentials if credentials else ""
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Bridge authentication required")

    instance_key = request.headers.get(INSTANCE_KEY_HEADER, "")
    instance = register_bridge_instance(db, instance_key=instance_key, device_id=payload.device_id)
    organization_id = (settings.max_asmet_organization_id or "").strip()
    if not organization_id or not settings.max_asmet_access_token:
        raise HTTPException(status_code=503, detail="MAX integration is not configured")
    organization, binding = _creator_support_binding(db, organization_id)
    if instance.organization_id not in (None, organization.id):
        raise HTTPException(status_code=403, detail="Bridge organization mismatch")
    instance.organization_id = organization.id
    db.commit()

    text = f"Техподдержка BANK BRIDGE\nУстройство: {payload.device_id}\n\n{payload.message}"
    idempotency_key = f"bank-bridge-support:{payload.device_id}:{payload.request_id}"
    try:
        message_id = MaxBotClient(
            settings.max_asmet_access_token,
            base_url=settings.max_api_base_url,
        ).send_message_to_user(
            binding.max_user_id,
            text,
            idempotency_key=idempotency_key,
        )
    except MaxApiError as exc:
        raise HTTPException(status_code=502, detail="Support delivery failed") from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=502, detail="Support delivery failed") from exc
    return {
        "accepted": True,
        "delivered": True,
        "status": "SENT",
        "request_id": payload.request_id,
    }
