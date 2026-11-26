"""Stage 4 customer-facing commercial boundary.

The module deliberately presents business language and keeps Hunter's internal
source, score, and model machinery behind a small product API.
"""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar, Literal, Protocol
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api import current_user
from .auth_sessions import issue_tokens, revoke_user_sessions
from .db import get_db
from .hunter.universal import BusinessInput, BusinessUnderstandingEngine
from .models import (
    ProductAuditEvent,
    ProductBillingAgreement,
    ProductCampaign,
    ProductCompany,
    ProductCycleReport,
    ProductEntitlement,
    ProductFounderOverride,
    ProductNotification,
    ProductOpportunity,
    ProductOrganization,
    ProductPayment,
    ProductTeamInvitation,
    ProductTeamMember,
    ScoutSourceRecord,
    TelegramAccountProfile,
    TelegramDialog,
    User,
    Workspace,
    WorkspaceMember,
)
from .scout_campaign_profiles import launch_check_for_campaign, source_plan_for_campaign
from .scout_reporting import (
    campaign_approval_text,
    cycle_track_blocks,
    format_cycle_report,
    format_prelaunch_lead_report,
    normalize_source_coverage,
    normalize_telegram_recipient,
    pioneer_welcome_text,
)
from .security import hash_password

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PricingPlan:
    code: str
    label: str
    amount: int
    days: int
    commercial_class: str = "STANDARD"


class PricingPolicyV1:
    version: ClassVar[str] = "pricing-policy-v1"
    plans: ClassVar[dict[str, PricingPlan]] = {
        "PIONEER_SETUP": PricingPlan("PIONEER_SETUP", "Настройка Пионера и 14 дней работы", 12_500, 14, "PIONEER"),
        "PIONEER_MONTHLY": PricingPlan("PIONEER_MONTHLY", "Полная подписка Пионера на месяц", 20_000, 30, "PIONEER"),
        "CLIENT_SETUP": PricingPlan("CLIENT_SETUP", "Настройка Клиента и 14 дней работы", 25_000, 14, "CLIENT"),
        "CLIENT_MONTHLY": PricingPlan("CLIENT_MONTHLY", "Полная подписка Клиента на месяц", 40_000, 30, "CLIENT"),
        "PAID_TRIAL": PricingPlan("PAID_TRIAL", "Платный пробный период", 25_000, 14),
        "STANDARD_30": PricingPlan("STANDARD_30", "Стандарт · 30 дней", 50_000, 30),
        "STANDARD_90": PricingPlan("STANDARD_90", "Стандарт · 90 дней", 135_000, 90),
        "STANDARD_180": PricingPlan("STANDARD_180", "Стандарт · 180 дней", 255_000, 180),
        "STANDARD_365": PricingPlan("STANDARD_365", "Стандарт · 365 дней", 480_000, 365),
    }
    additional_company_onboarding: ClassVar[int] = 15_000

    @classmethod
    def plan(cls, code: str) -> PricingPlan:
        try:
            return cls.plans[code]
        except KeyError:
            raise ValueError(f"unknown plan: {code}") from None

    @classmethod
    def validate_free_days(cls, days: int) -> None:
        if days < 0 or days > 30:
            raise ValueError("promotional free access is limited to 30 days")


class PaymentProvider(Protocol):
    name: str

    def create_payment(self, amount: int, reference: str) -> str: ...


class ManualPaymentProvider:
    name = "MANUAL_PAYMENT"

    def create_payment(self, amount: int, reference: str) -> str:
        return f"manual:{reference}:{amount}"


PAYMENT_STATES = {"PENDING", "CONFIRMED", "FAILED", "REFUNDED", "CANCELED"}


class RegisterIn(BaseModel):
    email: str
    name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=8, max_length=200)
    organization_name: str = Field(min_length=1, max_length=200)


class PioneerRegisterIn(BaseModel):
    login: str = Field(min_length=3, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    telegram_recipient: str = Field(min_length=5, max_length=160)
    # Creator controls the password policy for Pioneer accounts.
    # Keep it non-empty, but do not impose a fixed minimum length here.
    password: str = Field(min_length=1, max_length=200)

    @field_validator("telegram_recipient")
    @classmethod
    def normalize_telegram(cls, value: str) -> str:
        try:
            return normalize_telegram_recipient(value)
        except ValueError as exc:
            raise ValueError("Введите Telegram username в формате @username") from exc


class PioneerQAIn(BaseModel):
    login: str = Field(min_length=3, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=8, max_length=200)


class AccessResetIn(BaseModel):
    user_id: str


class OnboardingIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website: str | None = None
    social_url: str | None = None
    description: str = Field(min_length=10, max_length=4000)
    country: str = Field(min_length=2, max_length=80)
    region: str | None = None
    demand: str = Field(min_length=2, max_length=2000)
    commercial_task: str | None = None
    minimum_value: float | None = Field(default=None, ge=0)

    @field_validator("minimum_value", mode="before")
    @classmethod
    def normalize_minimum_value(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        if isinstance(value, str):
            value = value.replace("\u00a0", "").replace(" ", "").replace(",", ".")
        return value


class CampaignEditIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    commercial_task: str | None = Field(default=None, min_length=2, max_length=2000)
    geography: str | None = Field(default=None, min_length=2, max_length=200)
    minimum_value: float | None = Field(default=None, ge=0)

    @field_validator("minimum_value", mode="before")
    @classmethod
    def normalize_minimum_value(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        if isinstance(value, str):
            value = value.replace("\u00a0", "").replace(" ", "").replace(",", ".")
        return value


class PaymentIn(BaseModel):
    plan_code: str


class OpportunityIn(BaseModel):
    title: str
    summary: str
    need: str
    location: str | None = None
    budget: str | None = None
    appeared_at: datetime
    why_matches: str
    source_url: str | None = None
    contact_url: str | None = None
    dedupe_key: str


class FeedbackIn(BaseModel):
    action: str
    reason: str | None = None


class InviteIn(BaseModel):
    email: str
    role: str = "MEMBER"


class OverrideIn(BaseModel):
    reason: str = Field(min_length=3)
    custom_price: float | None = Field(default=None, ge=0)
    discount_percent: float | None = Field(default=None, ge=0, le=100)
    free_days: int = Field(default=0, ge=0, le=30)
    special_duration_days: int | None = Field(default=None, ge=1)
    commercial_class: str | None = None
    expires_at: datetime


class TelegramReportingIn(BaseModel):
    recipient: str = Field(min_length=5, max_length=160)
    profile_id: str | None = None


def _now() -> datetime:
    return datetime.utcnow()


def _today_utc_bounds() -> tuple[datetime, datetime]:
    local_now = datetime.now(UTC).astimezone(ZoneInfo("Asia/Krasnoyarsk"))
    local_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    next_local_start = local_start + timedelta(days=1)
    return (
        local_start.astimezone(UTC).replace(tzinfo=None),
        next_local_start.astimezone(UTC).replace(tzinfo=None),
    )


def _record(db: Session, org_id: str, actor_id: str | None, action: str, entity_type: str, entity_id: str, **details: Any) -> None:
    db.add(ProductAuditEvent(organization_id=org_id, actor_id=actor_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details or None))


def _org(db: Session, user: User) -> ProductOrganization:
    owned_workspace = db.scalar(select(Workspace).where(Workspace.owner_id == user.id).order_by(Workspace.created_at))
    if owned_workspace is not None:
        organization = db.scalar(select(ProductOrganization).where(ProductOrganization.workspace_id == owned_workspace.id))
        if organization is not None:
            return organization

    team_organization = db.scalar(
        select(ProductOrganization)
        .join(ProductTeamMember, ProductTeamMember.organization_id == ProductOrganization.id)
        .where(ProductTeamMember.user_id == user.id, ProductTeamMember.status == "ACTIVE")
        .order_by(ProductTeamMember.created_at.desc())
    )
    if team_organization is not None:
        return team_organization

    organization = db.scalar(select(ProductOrganization).where(ProductOrganization.workspace_id.in_(select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user.id, WorkspaceMember.status == "ACTIVE"))))
    if organization is None:
        workspace = owned_workspace
        if workspace is None:
            workspace = Workspace(name=f"{user.name} workspace", slug=f"customer-{user.id[:8]}", owner_id=user.id)
            db.add(workspace)
            db.flush()
            db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="OWNER", joined_at=_now()))
        organization = ProductOrganization(workspace_id=workspace.id, name=workspace.name)
        db.add(organization)
        db.flush()
        _record(db, organization.id, user.id, "organization.created", "Organization", organization.id)
    return organization


def customer_role(db: Session, user: User, workspace_id: str) -> str:
    workspace = db.get(Workspace, workspace_id)
    if workspace is not None and workspace.owner_id == user.id:
        return "CREATOR"
    member = db.scalar(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user.id, WorkspaceMember.status == "ACTIVE"))
    if member and member.role == "PIONEER" and user.created_at <= _now() - timedelta(days=365):
        member.role = "CLIENT"
        _record(db, _org(db, user).id, user.id, "pioneer.converted_to_client", "User", user.id)
        db.flush()
        return "CLIENT"
    if member and member.role in {"PIONEER", "CLIENT"}:
        return member.role
    team_role = db.scalar(
        select(ProductTeamMember.role)
        .join(ProductOrganization, ProductOrganization.id == ProductTeamMember.organization_id)
        .where(
            ProductOrganization.workspace_id == workspace_id,
            ProductTeamMember.user_id == user.id,
            ProductTeamMember.status == "ACTIVE",
            ProductTeamMember.role.in_(("PIONEER", "CLIENT")),
        )
        .order_by(ProductTeamMember.created_at.desc())
    )
    if team_role:
        return team_role
    return "MEMBER"


def _workspace_for_pioneer(db: Session) -> tuple[Workspace, ProductOrganization] | None:
    rows = list(db.execute(
        select(Workspace, ProductOrganization)
        .join(ProductOrganization, ProductOrganization.workspace_id == Workspace.id)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(
            Workspace.owner_id == WorkspaceMember.user_id,
            WorkspaceMember.role == "OWNER",
            WorkspaceMember.status == "ACTIVE",
        )
        .order_by(Workspace.created_at)
    ).all())
    if not rows:
        return None
    return max(
        rows,
        key=lambda row: (
            row[1].telegram_report_recipient is not None,
            row[1].name.casefold() == "scout",
            row[0].created_at,
        ),
    )


def register_pioneer(db: Session, payload: PioneerRegisterIn) -> dict[str, Any]:
    login = payload.login.strip().lower()
    if db.scalar(select(User).where(User.email == login)) is not None:
        raise HTTPException(status_code=409, detail="Login already exists")
    target = _workspace_for_pioneer(db)
    if target is None:
        raise HTTPException(status_code=503, detail="Creator workspace is not ready")
    workspace, organization = target
    user = User(email=login, name=payload.name.strip(), telegram_recipient=payload.telegram_recipient, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="PIONEER", status="ACTIVE", joined_at=_now()))
    _record(db, organization.id, user.id, "pioneer.registered", "User", user.id, login=login)
    pair = issue_tokens(db, user_id=user.id, product="scout")
    db.commit()
    _send_pioneer_welcome(db, organization, user)
    return {
        "access_token": pair.access_token,
        "refresh_token": pair.refresh_token,
        "user": {"id": user.id, "email": user.email, "name": user.name, "status": user.status},
        "role": "PIONEER",
    }


def register_pioneer_qa(db: Session, actor: User, payload: PioneerQAIn) -> dict[str, Any]:
    """Create a Creator-authorized QA Pioneer account without any outbound action."""
    organization = db.scalar(
        select(ProductOrganization)
        .join(Workspace, Workspace.id == ProductOrganization.workspace_id)
        .where(
            Workspace.owner_id == actor.id,
            Workspace.status == "ACTIVE",
            ProductOrganization.status == "ACTIVE",
        )
    )
    if organization is None:
        raise HTTPException(status_code=403, detail="Creator access required")
    login = payload.login.strip().lower()
    if db.scalar(select(User).where(User.email == login)) is not None:
        raise HTTPException(status_code=409, detail="Login already exists")
    workspace = db.get(Workspace, organization.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=503, detail="Creator workspace is not ready")
    user = User(
        email=login,
        name=payload.name.strip(),
        telegram_recipient=None,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="PIONEER", status="ACTIVE", joined_at=_now()))
    _record(db, organization.id, actor.id, "pioneer.qa_registered", "User", user.id, login=login, telegram_suppressed=True)
    db.commit()
    return {"user_id": user.id, "login": login, "role": "PIONEER", "telegram_suppressed": True}


def _reporting_profile(db: Session, organization: ProductOrganization) -> TelegramAccountProfile | None:
    query = select(TelegramAccountProfile).where(
        TelegramAccountProfile.workspace_id == organization.workspace_id,
        TelegramAccountProfile.authorization_status == "AUTHORIZED",
    )
    if organization.telegram_report_profile_id:
        selected = db.scalar(query.where(TelegramAccountProfile.id == organization.telegram_report_profile_id))
        if selected is not None:
            return selected
    return db.scalar(query.order_by(TelegramAccountProfile.created_at.desc()))


def _split_telegram_recipients(value: str | None) -> tuple[str, ...]:
    recipients: list[str] = []
    for raw in re.split(r"[,;\n]+", value or ""):
        if not raw.strip():
            continue
        try:
            recipient = normalize_telegram_recipient(raw)
        except ValueError:
            continue
        if recipient not in recipients:
            recipients.append(recipient)
    return tuple(recipients)


def _creator_reporting_destinations(db: Session, organization: ProductOrganization) -> tuple[tuple[str, ...], TelegramAccountProfile | None]:
    """Resolve all Creator Telegram destinations across duplicate workspaces."""
    workspace = db.get(Workspace, organization.workspace_id)
    if workspace is None:
        return (), None
    candidates = list(db.execute(
        select(ProductOrganization)
        .join(Workspace, Workspace.id == ProductOrganization.workspace_id)
        .where(
            Workspace.owner_id == workspace.owner_id,
            ProductOrganization.telegram_report_recipient.is_not(None),
            ProductOrganization.telegram_report_recipient != "",
        )
        .order_by(ProductOrganization.created_at.desc())
    ).scalars().all())
    for candidate in candidates:
        recipients = _split_telegram_recipients(candidate.telegram_report_recipient)
        profile = _reporting_profile(db, candidate)
        if recipients and profile is not None:
            return recipients, profile
    return (), None


def _creator_reporting_destination(db: Session, organization: ProductOrganization) -> tuple[str | None, TelegramAccountProfile | None]:
    recipients, profile = _creator_reporting_destinations(db, organization)
    return (recipients[0] if recipients else None), profile


def request_creator_source_access(
    db: Session,
    campaign: ProductCampaign,
    sources: list[dict[str, str]],
) -> int:
    """Tell only the Creator when a public source needs an explicit action.

    Pioneer and Client Telegram recipients are deliberately excluded.  The
    radar may read public sources without joining; only unresolved sources are
    reported here so the Creator can decide whether an explicit join is worth
    doing from the authorized Creator account.
    """
    if not sources:
        return 0
    organization = db.get(ProductOrganization, campaign.organization_id)
    if organization is None:
        return 0
    workspace = db.get(Workspace, organization.workspace_id)
    if workspace is None:
        return 0
    recipient, profile = _creator_reporting_destination(db, organization)
    already_requested = {
        str((event.details or {}).get("source_url"))
        for event in db.scalars(select(ProductAuditEvent).where(
            ProductAuditEvent.organization_id == organization.id,
            ProductAuditEvent.action == "telegram.source_access_requested",
            ProductAuditEvent.entity_id == campaign.id,
        )).all()
    }
    pending = [item for item in sources if item.get("url") and item["url"] not in already_requested]
    if not pending:
        return 0
    body = "Scout: источники требуют решения Создателя\n"
    body += "Кампания: " + (campaign.name or campaign.id) + "\n"
    body += "Можно продолжить чтение публичных сообщений без вступления. Если нужно вступить, проверьте источники:\n"
    body += "\n".join(f"— {item.get('url')}" for item in pending[:10])
    body += "\nОтветьте в этот чат: ВСТУПИТЬ <ссылка> или ПРОПУСТИТЬ <ссылка>"
    external_id = None
    if recipient and profile is not None:
        try:
            from .telegram_engine.engine import TelegramEngineService

            external_id = TelegramEngineService().send_operator_notification(
                profile=profile,
                content=body,
                target=recipient,
                idempotency_key=f"scout:source-access:{campaign.id}:" + ",".join(item["url"] for item in pending),
            )
        except Exception:  # noqa: BLE001 - keep notification transport failures out of campaign flow
            external_id = None
    for item in pending:
        db.add(ProductAuditEvent(
            organization_id=organization.id,
            actor_id=workspace.owner_id,
            action="telegram.source_access_requested",
            entity_type="Campaign",
            entity_id=campaign.id,
            details={"source_url": item["url"], "recipient": recipient, "sent": bool(external_id)},
        ))
    db.add(ProductNotification(
        organization_id=organization.id,
        campaign_id=campaign.id,
        user_id=workspace.owner_id,
        kind="TELEGRAM_SOURCE_ACCESS",
        title="Нужна проверка источников Scout",
        body=body,
    ))
    db.commit()
    return len(pending) if external_id else 0


def _is_pioneer_campaign(db: Session, campaign_id: str) -> bool:
    return db.scalar(select(ProductTeamMember.id).where(
        ProductTeamMember.campaign_id == campaign_id,
        ProductTeamMember.role == "PIONEER",
        ProductTeamMember.status == "ACTIVE",
    )) is not None


def _requires_creator_approval(db: Session, campaign_id: str) -> bool:
    return db.scalar(select(ProductTeamMember.id).where(
        ProductTeamMember.campaign_id == campaign_id,
        ProductTeamMember.role.in_(("PIONEER", "CLIENT")),
        ProductTeamMember.status == "ACTIVE",
    )) is not None


def request_creator_approval(db: Session, campaign: ProductCampaign) -> bool:
    # The API and the 15-minute radar tick can observe the same pending
    # campaign at the same time.  Serialize the decision and re-read the row
    # so only one of them can send the approval request.
    locked_campaign = db.scalar(
        select(ProductCampaign)
        .where(ProductCampaign.id == campaign.id)
        .with_for_update()
    )
    if locked_campaign is not None:
        campaign = locked_campaign
    organization = db.get(ProductOrganization, campaign.organization_id)
    company = db.get(ProductCompany, campaign.company_id)
    if organization is None or company is None or not _requires_creator_approval(db, campaign.id):
        return False
    recipient, profile = _creator_reporting_destination(db, organization)
    feedback = campaign.feedback or {}
    if feedback.get("approval_status") == "PENDING" and feedback.get("approval_message_id"):
        return True
    if feedback.get("approval_status") is None and campaign.status == "ACTIVE":
        campaign.status = "DRAFT"
    if not recipient or profile is None:
        campaign.feedback = {**feedback, "approval_status": "PENDING"}
        db.commit()
        return False
    body = campaign_approval_text(
        campaign_id=campaign.id,
        name=campaign.name,
        task=campaign.commercial_task,
        geography=campaign.geography,
        minimum_value=campaign.minimum_value,
    )
    try:
        from .telegram_engine.engine import TelegramEngineService

        external_id = TelegramEngineService().send_operator_notification(
            profile=profile,
            content=body,
            target=recipient,
            idempotency_key=f"scout:campaign-approval:{campaign.id}",
        )
    except Exception:  # noqa: BLE001 - keep notification transport failures out of campaign flow
        external_id = None
    campaign.feedback = {
        **feedback,
        "approval_status": "PENDING",
        "approval_requested_at": _now().isoformat(),
        "approval_requested_to": recipient,
        "approval_message_id": external_id,
    }
    _record(db, organization.id, None, "campaign.approval_requested", "Campaign", campaign.id, recipient=recipient, sent=bool(external_id))
    db.commit()
    return bool(external_id)


def retry_pending_creator_approvals(db: Session, *, max_campaigns: int = 20) -> dict[str, int]:
    """Retry undelivered customer campaign approvals from the background radar tick."""
    campaigns = list(db.scalars(
        select(ProductCampaign)
        .where(ProductCampaign.status != "CLOSED")
        .order_by(ProductCampaign.created_at)
        .limit(max_campaigns)
    ).all())
    attempted = 0
    sent = 0
    for campaign in campaigns:
        feedback = campaign.feedback or {}
        if not _requires_creator_approval(db, campaign.id):
            continue
        if feedback.get("approval_status") not in {None, "PENDING"}:
            continue
        if feedback.get("approval_status") == "PENDING" and feedback.get("approval_message_id"):
            continue
        attempted += 1
        sent += int(request_creator_approval(db, campaign))
    return {"attempted": attempted, "sent": sent}


def _send_pioneer_welcome(db: Session, organization: ProductOrganization, user: User) -> bool:
    _creator_recipient, profile = _creator_reporting_destination(db, organization)
    if profile is None or not user.telegram_recipient:
        return False
    try:
        from .telegram_engine.engine import TelegramEngineService

        external_id = TelegramEngineService().send_operator_notification(
            profile=profile,
            content=pioneer_welcome_text(user.name),
            target=user.telegram_recipient,
            idempotency_key=f"scout:pioneer-welcome:{user.id}",
        )
    except Exception:  # noqa: BLE001 - keep notification transport failures out of account creation
        external_id = None
    if external_id:
        _record(db, organization.id, user.id, "pioneer.welcome_sent", "User", user.id, telegram_recipient=user.telegram_recipient)
        db.commit()
    return bool(external_id)


def send_cycle_reports(
    db: Session,
    campaign: ProductCampaign,
    *,
    cycle_number: int,
    opportunities: list[dict[str, Any]],
    new_opportunities: list[dict[str, Any]] | None = None,
    radar_candidates: list[dict[str, Any]] | None = None,
    source_coverage: list[dict[str, Any]] | None = None,
    source_summary: dict[str, Any] | None = None,
    source_plan: list[dict[str, Any]] | None = None,
    pipeline_stats: dict[str, Any] | None = None,
) -> dict[str, int]:
    """Send one report to every active campaign member after each 15-minute cycle."""
    organization = db.get(ProductOrganization, campaign.organization_id)
    if organization is None:
        return {"sent": 0, "queued": 0}
    members = list(db.scalars(select(ProductTeamMember).where(
        ProductTeamMember.campaign_id == campaign.id,
        ProductTeamMember.status == "ACTIVE",
    )).all())
    creator_recipients, creator_profile = _creator_reporting_destinations(db, organization)
    sent = 0
    queued = 0
    has_new_opportunities = bool(new_opportunities if new_opportunities is not None else opportunities)
    structured_payload = _build_cycle_report_payload(
        db,
        cycle_number=cycle_number,
        opportunities=opportunities,
        new_opportunities=new_opportunities if new_opportunities is not None else opportunities,
        radar_candidates=radar_candidates or [],
        source_coverage=source_coverage or [],
        source_summary=source_summary or {},
        source_plan=source_plan or [],
        pipeline_stats=pipeline_stats or {},
    )
    for member in members:
        recipient_user = db.get(User, member.user_id)
        if recipient_user is None:
            continue
        role = member.role if member.role in {"CREATOR", "PIONEER", "CLIENT"} else customer_role(db, recipient_user, organization.workspace_id)
        recipient = None if role == "CREATOR" else recipient_user.telegram_recipient
        track_blocks = cycle_track_blocks(
            opportunities=opportunities,
            new_opportunities=new_opportunities if new_opportunities is not None else opportunities,
        )
        payload = {"cycle_number": cycle_number, "new": len(new_opportunities if new_opportunities is not None else opportunities), "qualified": len(opportunities), "opportunities": opportunities, "track_blocks": track_blocks, "source_summary": source_summary or {}, "radar_candidates": radar_candidates or [], "pipeline_stats": pipeline_stats or {}}
        body = format_cycle_report(payload, role=role)
        existing_report = db.scalar(select(ProductCycleReport.id).where(
            ProductCycleReport.campaign_id == campaign.id,
            ProductCycleReport.user_id == recipient_user.id,
            ProductCycleReport.cycle_number == cycle_number,
        ))
        if existing_report is None:
            db.add(ProductCycleReport(
                organization_id=organization.id,
                campaign_id=campaign.id,
                user_id=recipient_user.id,
                cycle_number=cycle_number,
                completed_at=_now(),
                payload=structured_payload,
            ))
        else:
            # A replay must not enqueue or send the same cycle a second time.
            continue
        if not has_new_opportunities:
            continue
        db.add(ProductNotification(
            organization_id=organization.id,
            campaign_id=campaign.id,
            user_id=recipient_user.id,
            kind="TELEGRAM_CYCLE",
            title="Отчёт цикла Scout",
            body=body,
        ))
        queued += 1
        profile = creator_profile if role == "CREATOR" else _reporting_profile(db, organization)
        if profile is None or not recipient:
            continue
        try:
            from .telegram_engine.engine import TelegramEngineService

            external_id = TelegramEngineService().send_operator_notification(
                profile=profile,
                content=body,
                target=recipient,
                idempotency_key=f"scout:cycle:{campaign.id}:{cycle_number}:{member.user_id}",
            )
        except Exception:  # noqa: BLE001 - report delivery must not abort cycle persistence
            external_id = None
        if external_id:
            sent += 1
    # The Creator receives every cycle report in the configured operator chat,
    # even when the Creator is not a team member of the customer's campaign.
    workspace = db.get(Workspace, organization.workspace_id)
    creator_user = db.get(User, workspace.owner_id) if workspace is not None else None
    if has_new_opportunities and creator_user is not None and creator_recipients and creator_profile:
        creator_body = format_cycle_report(
            {"cycle_number": cycle_number, "new": len(new_opportunities if new_opportunities is not None else opportunities), "qualified": len(opportunities), "opportunities": opportunities, "radar_candidates": radar_candidates or [], "pipeline_stats": pipeline_stats or {}},
            role="CREATOR",
        )
        existing_creator_notification = db.scalar(select(ProductNotification.id).where(
            ProductNotification.campaign_id == campaign.id,
            ProductNotification.user_id == creator_user.id,
            ProductNotification.kind == "TELEGRAM_CYCLE_CREATOR",
            ProductNotification.body == creator_body,
        ))
        if existing_creator_notification is None:
            db.add(ProductNotification(
                organization_id=organization.id,
                campaign_id=campaign.id,
                user_id=creator_user.id,
                kind="TELEGRAM_CYCLE_CREATOR",
                title="Отчёт цикла Scout для Создателя",
                body=creator_body,
            ))
            for recipient in creator_recipients:
                queued += 1
                try:
                    from .telegram_engine.engine import TelegramEngineService

                    external_id = TelegramEngineService().send_operator_notification(
                        profile=creator_profile,
                        content=creator_body,
                        target=recipient,
                        idempotency_key=f"scout:cycle:{campaign.id}:{cycle_number}:creator:{creator_user.id}:{recipient}",
                    )
                except Exception:  # noqa: BLE001 - isolate each configured Creator destination
                    external_id = None
                if external_id:
                    sent += 1
    db.commit()
    return {"sent": sent, "queued": queued}


def send_prelaunch_lead_reports(
    db: Session,
    campaign: ProductCampaign,
    *,
    opportunities: list[dict[str, Any]],
) -> dict[str, int]:
    """Send qualified leads found during preparation without starting a cycle."""
    if not opportunities:
        return {"sent": 0, "queued": 0}
    organization = db.get(ProductOrganization, campaign.organization_id)
    if organization is None:
        return {"sent": 0, "queued": 0}
    creator_recipient, creator_profile = _creator_reporting_destination(db, organization)
    members = list(db.scalars(select(ProductTeamMember).where(
        ProductTeamMember.campaign_id == campaign.id,
        ProductTeamMember.status == "ACTIVE",
    )).all())
    recipients: dict[str, tuple[User, str, str | None, TelegramAccountProfile | None]] = {}
    for member in members:
        recipient_user = db.get(User, member.user_id)
        if recipient_user is None:
            continue
        role = member.role if member.role in {"CREATOR", "PIONEER", "CLIENT"} else customer_role(db, recipient_user, organization.workspace_id)
        if role == "CREATOR":
            recipients[recipient_user.id] = (recipient_user, role, creator_recipient, creator_profile)
        else:
            recipients[recipient_user.id] = (recipient_user, role, recipient_user.telegram_recipient, _reporting_profile(db, organization))
    workspace = db.get(Workspace, organization.workspace_id)
    creator_user = db.get(User, workspace.owner_id) if workspace is not None else None
    if creator_user is not None and creator_user.id not in recipients:
        recipients[creator_user.id] = (creator_user, "CREATOR", creator_recipient, creator_profile)
    lead_key = hashlib.sha256("|".join(sorted(str(item.get("id")) for item in opportunities)).encode()).hexdigest()[:24]
    sent = 0
    queued = 0
    for recipient_user, role, recipient, profile in recipients.values():
        body = format_prelaunch_lead_report({"new": len(opportunities), "opportunities": opportunities}, role=role)
        db.add(ProductNotification(
            organization_id=organization.id,
            campaign_id=campaign.id,
            user_id=recipient_user.id,
            kind="TELEGRAM_PRELAUNCH_LEAD",
            title="Новые лиды Scout до запуска",
            body=body,
        ))
        queued += 1
        if profile is None or not recipient:
            continue
        try:
            from .telegram_engine.engine import TelegramEngineService

            external_id = TelegramEngineService().send_operator_notification(
                profile=profile,
                content=body,
                target=recipient,
                idempotency_key=f"scout:prelaunch:{campaign.id}:{lead_key}:{recipient_user.id}",
            )
        except Exception:  # noqa: BLE001 - report delivery must not abort lead persistence
            external_id = None
        if external_id:
            sent += 1
    db.commit()
    return {"sent": sent, "queued": queued}


def _source_report_view(db: Session, source_url: str | None) -> dict[str, Any]:
    if not source_url:
        return {"url": None, "title": "Источник не указан", "platform": None, "object_kind": None, "status": None, "activity_status": None}
    source = db.scalar(select(ScoutSourceRecord).where(ScoutSourceRecord.canonical_url == source_url))
    if source is None:
        return {"url": source_url, "title": source_url, "platform": None, "object_kind": None, "status": "NOT_IN_REGISTRY", "activity_status": None}
    return {
        "url": source.canonical_url,
        "title": source.title,
        "platform": source.platform,
        "object_kind": source.object_kind,
        "status": source.status,
        "activity_status": source.activity_status,
        "evidence_url": source.evidence_url,
    }


def _coverage_source_views(db: Session, source_coverage: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expose every source processed by a cycle, including sources with no leads."""
    sources: dict[str, dict[str, Any]] = {}
    for coverage in source_coverage:
        adapter = str(coverage.get("adapter") or "public_source")
        for item in coverage.get("sources", []) or []:
            url = str(item.get("url") or "").strip() or None
            query = str(item.get("query") or "").strip() or None
            title = str(item.get("title") or "").strip() or query or adapter
            source_key = url or f"{adapter}:{query or item.get('id') or title}"
            if url:
                source = _source_report_view(db, url)
            else:
                source = {
                    "url": None,
                    "title": title,
                    "platform": adapter.split("_")[0].upper(),
                    "object_kind": "PUBLIC_SEARCH",
                    "status": item.get("status"),
                    "activity_status": None,
                }
            source["adapter"] = adapter
            source["scan_status"] = item.get("status")
            source["scan_error"] = item.get("error")
            if query:
                source["query"] = query
            if "results" in item:
                source["results"] = item.get("results")
            for metric in ("read_messages", "new_messages", "checked_at", "access_mode", "community_type"):
                if metric in item:
                    source[metric] = item[metric]
            sources[source_key] = source
    return list(sources.values())


def _build_cycle_report_payload(
    db: Session,
    *,
    cycle_number: int,
    opportunities: list[dict[str, Any]],
    new_opportunities: list[dict[str, Any]] | None = None,
    radar_candidates: list[dict[str, Any]] | None = None,
    source_coverage: list[dict[str, Any]] | None = None,
    source_summary: dict[str, Any] | None = None,
    source_plan: list[dict[str, Any]] | None = None,
    pipeline_stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    leads: list[dict[str, Any]] = []
    track_blocks = cycle_track_blocks(
        opportunities=opportunities,
        new_opportunities=new_opportunities if new_opportunities is not None else opportunities,
    )
    sources: dict[str, dict[str, Any]] = {}
    for item in opportunities:
        source = _source_report_view(db, item.get("source_url"))
        source_key = str(source.get("url") or f"missing:{item.get('title', '')}")
        sources[source_key] = source
        lead = {key: value for key, value in item.items() if key != "source_url"}
        lead["source"] = source
        leads.append(lead)
    normalized_coverage = normalize_source_coverage(source_coverage or [])
    for source in _coverage_source_views(db, normalized_coverage):
        source_key = str(source.get("url") or f"{source.get('adapter')}:{source.get('query') or source.get('title')}")
        sources.setdefault(source_key, source)
    source_rows = [source for coverage in normalized_coverage for source in coverage.get("sources", [])]
    normalized_summary = dict(source_summary or {})
    normalized_summary.update({
        "read_sources": sum(source.get("read_status") in {"READ", "READ_WITH_NEW_RECORDS"} for source in source_rows),
        "fresh_sources": sum(source.get("read_status") == "READ_WITH_NEW_RECORDS" for source in source_rows),
        "read_messages": sum(int(source.get("records_read", 0) or 0) for source in source_rows),
        "fresh_messages": sum(int(source.get("new_records", 0) or 0) for source in source_rows),
        "coverage_outcome": "OBSERVED" if any(
            source.get("coverage_status") in {"CONNECTED", "EMPTY_VERIFIED"} for source in source_rows
        ) else "INCONCLUSIVE",
    })
    return {
        "cycle_number": cycle_number,
        "leads": leads,
        "opportunity_ids": [item["id"] for item in opportunities if item.get("id")],
        "new_opportunity_ids": [item["id"] for item in (new_opportunities if new_opportunities is not None else opportunities) if item.get("id")],
        "new_count": len(new_opportunities if new_opportunities is not None else opportunities),
        "qualified_count": len(opportunities),
        "radar_candidates": radar_candidates or [],
        "radar_candidate_count": len(radar_candidates or []),
        "sources": list(sources.values()),
        "source_coverage": normalized_coverage,
        "source_summary": normalized_summary,
        "source_plan": source_plan or [],
        "pipeline_stats": pipeline_stats or {},
        "track_blocks": track_blocks,
    }


def _cycle_outcome_counts(leads: list[dict[str, Any]], pipeline_stats: dict[str, Any]) -> dict[str, int | None]:
    """Count verified outcomes from explicit signal evidence, never row presence alone."""
    verified = 0
    review_rows = 0
    actionable = 0
    for item in leads:
        evidence = item.get("evidence_json") or {}
        signal = evidence.get("signal") if isinstance(evidence, dict) else None
        signal = signal if isinstance(signal, dict) else {}
        visibility = signal.get("task_visibility")
        verification_status = str(signal.get("verification_status") or "").upper()
        is_verified = (
            signal.get("qualification_status") == "VERIFIED_BUYER_REQUEST"
            and signal.get("evidence_kind") == "BUYER_REQUEST"
            and bool(signal.get("source_url"))
            and bool(signal.get("published_at"))
            and verification_status != "PUBLIC_TASK_PREMIUM_RESTRICTED"
            and (visibility is None or str(visibility).upper() == "PUBLIC_LISTING")
        )
        if not is_verified:
            review_rows += 1
            continue
        verified += 1
        if str(signal.get("actionable_now") or "UNKNOWN").upper() == "YES" and (
            item.get("contact_url") or signal.get("contact_url")
        ):
            actionable += 1
    metrics = pipeline_stats.get("metrics") or {}
    fresh_candidates = (
        max(0, int(metrics.get("fresh_demand") or 0))
        if "fresh_demand" in metrics else None
    )
    has_review_metrics = "needs_review" in pipeline_stats or "manual_review_count" in pipeline_stats
    pipeline_review = max(
        0,
        int(pipeline_stats.get("needs_review", 0) or 0),
        int(pipeline_stats.get("manual_review_count", 0) or 0),
    ) if has_review_metrics else None
    return {
        "fresh_candidates": fresh_candidates,
        "needs_review": pipeline_review,
        "manual_review": pipeline_review,
        "unverified_saved_opportunities": review_rows,
        "verified_commercial_leads": verified,
        "actionable_leads": actionable,
        "stored_opportunities": len(leads),
    }


_CONTACTED_FEEDBACK = {"CONTACTED", "REPLIED", "DISCUSSION", "WON"}
_INTERESTING_FEEDBACK = {"INTERESTING", "GOOD_LEAD", "CONTACTED", "REPLIED", "DISCUSSION", "WON"}


def _cycle_report_view(db: Session, report: ProductCycleReport, campaign: ProductCampaign) -> dict[str, Any]:
    payload = report.payload or {}
    current_opportunities = {
        item.id: item
        for item in db.scalars(select(ProductOpportunity).where(ProductOpportunity.id.in_(payload.get("opportunity_ids", [])))).all()
    }
    leads: list[dict[str, Any]] = []
    for snapshot in payload.get("leads", []):
        opportunity = current_opportunities.get(snapshot.get("id"))
        if opportunity is not None and opportunity.status == "INVALID_EXCLUDED":
            continue
        leads.append({
            **snapshot,
            "status": opportunity.status if opportunity is not None else snapshot.get("status", "NEW"),
            "feedback_reason": opportunity.feedback_reason if opportunity is not None else snapshot.get("feedback_reason"),
            "contact_url": opportunity.contact_url if opportunity is not None else snapshot.get("contact_url"),
            "track": opportunity.track if opportunity is not None else snapshot.get("track", "ACTIVE_DEMAND"),
            "evidence_json": opportunity.evidence_json if opportunity is not None else snapshot.get("evidence_json", {}),
            "enrichment_json": opportunity.enrichment_json if opportunity is not None else snapshot.get("enrichment_json", {}),
        })
    contacted = sum(1 for item in leads if item.get("status") == "CONTACT" or str(item.get("feedback_reason") or "").upper() in _CONTACTED_FEEDBACK)
    interesting = sum(1 for item in leads if item.get("status") == "TAKEN" or str(item.get("feedback_reason") or "").upper() in _INTERESTING_FEEDBACK)
    source_coverage = normalize_source_coverage(payload.get("source_coverage", []))
    track_blocks = payload.get("track_blocks") or cycle_track_blocks(
        opportunities=leads,
        new_opportunities=[item for item in leads if item.get("id") in set(payload.get("new_opportunity_ids", []))],
    )
    sources_by_key: dict[str, dict[str, Any]] = {}
    for source in payload.get("sources", []) or []:
        source_key = str(source.get("url") or f"{source.get('adapter')}:{source.get('query') or source.get('title')}")
        sources_by_key[source_key] = source
    for source in _coverage_source_views(db, source_coverage):
        source_key = str(source.get("url") or f"{source.get('adapter')}:{source.get('query') or source.get('title')}")
        sources_by_key.setdefault(source_key, source)
    sources = list(sources_by_key.values())
    source_summary = payload.get("source_summary", {})
    pipeline_stats = payload.get("pipeline_stats", {})
    outcome_counts = _cycle_outcome_counts(leads, pipeline_stats)
    return {
        "id": report.id,
        "campaign_id": report.campaign_id,
        "campaign_name": campaign.name,
        "cycle_number": report.cycle_number,
        "completed_at": report.completed_at.isoformat(),
        "counts": {
            "leads": len(leads),
            **outcome_counts,
            "sources": len(sources),
            "scanned_sources": int(source_summary.get("succeeded", 0) or 0),
            "configured_sources": int(source_summary.get("configured", len(source_coverage)) or 0),
            "source_failures": int(source_summary.get("failed", 0) or 0),
            **({
                "read_sources": int(source_summary.get("read_sources", 0) or 0),
                "fresh_sources": int(source_summary.get("fresh_sources", 0) or 0),
                "read_messages": int(source_summary.get("read_messages", 0) or 0),
                "fresh_messages": int(source_summary.get("fresh_messages", 0) or 0),
            } if "read_sources" in source_summary else {}),
            "contacted": contacted,
            "interesting": interesting,
            "active_demand": track_blocks["active_demand"]["qualified_count"],
            "prospects_with_signal": track_blocks["prospects_with_signal"]["qualified_count"],
            "prospect_needs_review": track_blocks["prospect_needs_review_count"],
        },
        "pipeline_stats": pipeline_stats,
        "track_blocks": track_blocks,
        "active_demand": track_blocks["active_demand"],
        "prospects_with_signal": track_blocks["prospects_with_signal"],
        "leads": leads,
        "sources": sources,
        "source_coverage": source_coverage,
        "source_plan": payload.get("source_plan", []),
    }


def creator_user_reports(db: Session, user: User) -> dict[str, Any]:
    """Return Creator-only full cycle reports grouped by Pioneer and Client."""
    organization = _require_creator(db, user)
    members = list(db.scalars(select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == organization.workspace_id,
        WorkspaceMember.status == "ACTIVE",
        WorkspaceMember.role.in_(("PIONEER", "CLIENT")),
    ).order_by(WorkspaceMember.id)).all())
    reports = list(db.scalars(select(ProductCycleReport).where(
        ProductCycleReport.organization_id == organization.id,
    ).order_by(ProductCycleReport.completed_at.desc())).all())
    campaigns = {campaign.id: campaign for campaign in db.scalars(select(ProductCampaign).where(ProductCampaign.organization_id == organization.id)).all()}
    grouped: dict[str, list[dict[str, Any]]] = {member.user_id: [] for member in members}
    for report in reports:
        campaign = campaigns.get(report.campaign_id)
        if campaign is not None and report.user_id in grouped:
            grouped[report.user_id].append(_cycle_report_view(db, report, campaign))
    users: list[dict[str, Any]] = []
    for member in members:
        account = db.get(User, member.user_id)
        if account is None:
            continue
        user_reports = grouped.get(member.user_id, [])
        users.append({
            "user_id": account.id,
            "name": account.name,
            "login": account.email,
            "telegram_recipient": account.telegram_recipient,
            "role": member.role,
            "reports": user_reports,
        })
    all_reports = [report for account in users for report in account["reports"]]
    latest_reports = [account["reports"][0] for account in users if account["reports"]]
    source_keys = {
        str(source.get("url") or f"{source.get('adapter')}:{source.get('query') or source.get('title')}")
        for report in all_reports
        for source in report["sources"]
    }
    def sum_report_count(key: str) -> int | None:
        values = [report["counts"].get(key) for report in all_reports]
        if any(value is None for value in values):
            return None
        return sum(int(value or 0) for value in values)

    return {
        "summary": {
            "users": len(users),
            "cycles": len(all_reports),
            "leads": sum(report["counts"]["leads"] for report in all_reports),
            "fresh_candidates": sum_report_count("fresh_candidates"),
            "manual_review": sum_report_count("manual_review"),
            "unverified_saved_opportunities": sum_report_count("unverified_saved_opportunities"),
            "verified_commercial_leads": sum_report_count("verified_commercial_leads"),
            "actionable_leads": sum_report_count("actionable_leads"),
            "stored_opportunities": sum_report_count("stored_opportunities"),
            "sources": len(source_keys),
            "latest_configured_sources": sum(report["counts"].get("configured_sources", 0) for report in latest_reports),
            "latest_scanned_sources": sum(report["counts"].get("scanned_sources", 0) for report in latest_reports),
            "latest_source_failures": sum(report["counts"].get("source_failures", 0) for report in latest_reports),
            "contacted": sum(report["counts"]["contacted"] for report in all_reports),
            "interesting": sum(report["counts"]["interesting"] for report in all_reports),
        },
        "users": users,
    }


def _campaign(db: Session, user: User, campaign_id: str) -> tuple[ProductOrganization, ProductCampaign]:
    campaign = db.get(ProductCampaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    organization = db.get(ProductOrganization, campaign.organization_id)
    if organization is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        member = db.scalar(select(ProductTeamMember).where(
            ProductTeamMember.campaign_id == campaign.id,
            ProductTeamMember.user_id == user.id,
            ProductTeamMember.status == "ACTIVE",
        ))
        if member is None:
            raise HTTPException(status_code=404, detail="Campaign not found")
    return organization, campaign


def _visible_campaigns_for_user(db: Session, organization: ProductOrganization, user: User, role: str) -> list[ProductCampaign]:
    query = select(ProductCampaign).where(ProductCampaign.organization_id == organization.id)
    if role != "CREATOR":
        query = query.join(ProductTeamMember, ProductTeamMember.campaign_id == ProductCampaign.id).where(
            ProductTeamMember.user_id == user.id,
            ProductTeamMember.status == "ACTIVE",
        )
    return list(db.scalars(query.order_by(ProductCampaign.created_at.desc())).all())


def pioneer_trial_active(campaign: ProductCampaign) -> bool:
    trial_ends_at = (campaign.feedback or {}).get("trial_ends_at")
    return bool(trial_ends_at and datetime.fromisoformat(trial_ends_at) > _now() and campaign.status != "CLOSED")


def mark_first_scan_complete(db: Session, user: User, campaign_id: str) -> dict[str, Any]:
    organization, campaign = _campaign(db, user, campaign_id)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Only the Creator can close the first scan cycle")
    feedback = campaign.feedback or {}
    if not feedback.get("trial_started_at"):
        started = _now()
        feedback = {
            **feedback,
            "first_scan_completed_at": started.isoformat(),
            "trial_started_at": started.isoformat(),
            "trial_ends_at": (started + timedelta(days=3)).isoformat(),
        }
        campaign.feedback = feedback
        _record(db, organization.id, user.id, "campaign.first_scan_completed", "Campaign", campaign.id)
        db.commit()
    return campaign_view(db.get(ProductCompany, campaign.company_id), campaign, active_entitlement(db, campaign.id))


def active_entitlement(db: Session, campaign_id: str) -> ProductEntitlement | None:
    now = _now()
    return db.scalar(select(ProductEntitlement).where(ProductEntitlement.campaign_id == campaign_id, ProductEntitlement.status == "ACTIVE", ProductEntitlement.starts_at <= now, ProductEntitlement.expires_at > now).order_by(ProductEntitlement.expires_at.desc()))


def onboard(db: Session, user: User, payload: OnboardingIn) -> dict[str, Any]:
    organization = _org(db, user)
    role = customer_role(db, user, organization.workspace_id)
    if role != "CREATOR":
        existing_campaign = db.scalar(
            select(ProductCampaign)
            .join(ProductTeamMember, ProductTeamMember.campaign_id == ProductCampaign.id)
            .where(
                ProductCampaign.organization_id == organization.id,
                ProductTeamMember.user_id == user.id,
                ProductTeamMember.status == "ACTIVE",
            )
        )
        if existing_campaign is not None:
            raise HTTPException(status_code=409, detail="Pioneer can create only one campaign")
    company = ProductCompany(organization_id=organization.id, name=payload.name, website=payload.website, social_url=payload.social_url, description=payload.description, country=payload.country, region=payload.region, customer_demand=payload.demand)
    db.add(company)
    db.flush()
    engine = BusinessUnderstandingEngine()
    result = engine.understand(BusinessInput(company_name=payload.name, website=payload.website, public_social_links=(payload.social_url,) if payload.social_url else (), business_description=payload.description, service_description=payload.demand, country=payload.country, region=payload.region, known_minimum_order=payload.minimum_value))
    summary = {
        "what_we_sell": list(result.business_model.services.value or result.business_model.products.value),
        "who_we_seek": list(result.buyer_models[0].buyer_types) if result.buyer_models else ["potential customers"],
        "where": list(result.business_model.geographies.value),
        "priorities": list(result.demand_model.commercial_events),
        "clarifications": [question.text for question in result.clarification_questions][:5],
    }
    company.business_model = {"summary": summary, "policy_status": result.policy_decision.status}
    commercial_task = payload.commercial_task or payload.demand
    campaign_name = f"{payload.name} · {payload.commercial_task or payload.demand[:60]}"[:200]
    campaign = ProductCampaign(organization_id=organization.id, company_id=company.id, name=campaign_name, commercial_task=commercial_task, geography=payload.region or payload.country, minimum_value=payload.minimum_value, model_summary=summary, policy_status=result.policy_decision.status, status="DRAFT", feedback={"model_confirmed": False})
    db.add(campaign)
    db.flush()
    team = ProductTeamMember(organization_id=organization.id, company_id=company.id, campaign_id=campaign.id, user_id=user.id, role=role)
    db.add(team)
    _record(db, organization.id, user.id, "company.created", "Company", company.id)
    _record(db, organization.id, user.id, "campaign.created", "Campaign", campaign.id, policy_status=campaign.policy_status)
    db.commit()
    if role in {"PIONEER", "CLIENT"}:
        request_creator_approval(db, campaign)
    return campaign_view(company, campaign, None)


def campaign_view(
    company: ProductCompany,
    campaign: ProductCampaign,
    entitlement: ProductEntitlement | None,
    *,
    is_pioneer_campaign: bool = False,
    requires_creator_approval: bool = False,
) -> dict[str, Any]:
    feedback = campaign.feedback or {}
    trial_ends_at = feedback.get("trial_ends_at")
    trial_started_at = feedback.get("trial_started_at")
    trial_status = "WAITING_FOR_FIRST_SCAN"
    days_remaining = None
    if campaign.status == "CLOSED":
        trial_status = "CLOSED"
    elif feedback.get("campaign_launch_state") == "PREPARATION":
        trial_status = "WAITING_FOR_LAUNCH"
    elif entitlement is not None:
        trial_status = "PAID"
    elif trial_ends_at:
        end = datetime.fromisoformat(trial_ends_at)
        days_remaining = max(0, (end - _now()).total_seconds() / 86400)
        trial_status = "FREE_PERIOD" if end > _now() else "PAYMENT_DUE"
    return {"id": campaign.id, "company": company.name, "name": campaign.name, "task": campaign.commercial_task, "geography": campaign.geography, "minimum_value": campaign.minimum_value, "understanding": campaign.model_summary, "model_confirmed": bool(feedback.get("model_confirmed")), "approval_status": feedback.get("approval_status"), "is_pioneer_campaign": is_pioneer_campaign, "requires_creator_approval": requires_creator_approval, "status": campaign.status, "campaign_launch_state": feedback.get("campaign_launch_state", "STARTED"), "source_plan": source_plan_for_campaign(campaign.id, campaign.commercial_task, campaign.geography), "launch_check": launch_check_for_campaign(campaign.id, campaign.commercial_task, campaign.geography), "access_until": entitlement.expires_at.isoformat() if entitlement else None, "trial_status": trial_status, "trial_started_at": trial_started_at, "trial_ends_at": trial_ends_at, "days_remaining": days_remaining}


def confirm_model(db: Session, user: User, campaign_id: str) -> dict[str, Any]:
    organization, campaign = _campaign(db, user, campaign_id)
    if campaign.policy_status == "PROHIBITED":
        raise HTTPException(status_code=422, detail="This campaign cannot be activated")
    campaign.feedback = {**(campaign.feedback or {}), "model_confirmed": True, "confirmed_at": _now().isoformat()}
    _record(db, organization.id, user.id, "campaign.model_confirmed", "Campaign", campaign.id)
    db.commit()
    return campaign_view(db.get(ProductCompany, campaign.company_id), campaign, active_entitlement(db, campaign.id))


def launch_campaign(db: Session, user: User, campaign_id: str) -> dict[str, Any]:
    organization, campaign = _campaign(db, user, campaign_id)
    if campaign.policy_status == "PROHIBITED":
        raise HTTPException(status_code=422, detail="This campaign cannot be launched")
    if campaign.status == "CLOSED":
        raise HTTPException(status_code=409, detail="Closed campaign cannot be launched")
    if _requires_creator_approval(db, campaign.id) and (campaign.feedback or {}).get("approval_status") != "APPROVED":
        raise HTTPException(status_code=409, detail="Creator approval is required before launching this campaign")
    role = customer_role(db, user, organization.workspace_id)
    if role == "CLIENT" and active_entitlement(db, campaign.id) is None:
        raise HTTPException(status_code=409, detail="Payment is required before launching a client campaign")
    feedback = campaign.feedback or {}
    was_started = feedback.get("campaign_launch_state") == "STARTED"
    if campaign.status != "ACTIVE":
        campaign.status = "ACTIVE"
    campaign.feedback = {**feedback, "campaign_launch_state": "STARTED", "launched_at": feedback.get("launched_at") or _now().isoformat()}
    if not was_started:
        _record(db, organization.id, user.id, "campaign.launched", "Campaign", campaign.id)
    db.commit()
    return campaign_view(db.get(ProductCompany, campaign.company_id), campaign, active_entitlement(db, campaign.id))


def apply_creator_decision(db: Session, user: User, campaign_id: str, *, approved: bool) -> dict[str, Any]:
    organization, campaign = _campaign(db, user, campaign_id)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Creator approval required")
    if not _requires_creator_approval(db, campaign.id):
        raise HTTPException(status_code=409, detail="Only customer campaigns require Creator approval")
    if campaign.status == "CLOSED":
        raise HTTPException(status_code=409, detail="Closed campaign cannot be approved")
    status = "APPROVED" if approved else "REJECTED"
    feedback = campaign.feedback or {}
    campaign.feedback = {**feedback, "approval_status": status, "approval_decided_at": _now().isoformat(), "approval_decided_by": user.id}
    if approved:
        campaign.status = "ACTIVE"
        campaign.feedback = {**campaign.feedback, "campaign_launch_state": "PREPARATION"}
    elif campaign.status == "ACTIVE":
        campaign.status = "DRAFT"
    _record(db, organization.id, user.id, f"campaign.approval_{status.lower()}", "Campaign", campaign.id)
    db.commit()
    return campaign_view(db.get(ProductCompany, campaign.company_id), campaign, active_entitlement(db, campaign.id))


def _parse_creator_campaign_edit(text: str) -> tuple[str, dict[str, Any]] | None:
    campaign_match = re.search(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        text.casefold(),
    )
    if campaign_match is None:
        return None
    labels = {
        "name": r"(?:кампания|название)\s*:\s*(.+)",
        "commercial_task": r"(?:задача|что должен находить scout|запрос)\s*:\s*(.+)",
        "geography": r"география\s*:\s*(.+)",
        "minimum_value": r"(?:минимальный бюджет|бюджет)\s*:\s*(.+)",
    }
    values: dict[str, Any] = {}
    for line in text.splitlines():
        normalized = line.strip()
        for field, pattern in labels.items():
            field_match = re.match(pattern, normalized, flags=re.IGNORECASE)
            if field_match is None:
                continue
            value = field_match.group(1).strip()
            if not value:
                continue
            if field == "minimum_value":
                numeric = re.sub(r"[^0-9.,]", "", value).replace(",", ".")
                if not numeric:
                    continue
                try:
                    values[field] = float(numeric)
                except ValueError:
                    return None
            else:
                values[field] = value
            break
    if not values:
        return None
    return campaign_match.group(0), values


def apply_creator_telegram_reply(db: Session, user: User, text: str) -> dict[str, Any] | None:
    """Apply a Creator's approval, rejection, or edited campaign from Telegram."""
    edit = _parse_creator_campaign_edit(text)
    if edit is not None:
        campaign_id, changes = edit
        owned_campaigns = list(db.scalars(
            select(ProductCampaign)
            .join(ProductOrganization, ProductOrganization.id == ProductCampaign.organization_id)
            .join(Workspace, Workspace.id == ProductOrganization.workspace_id)
            .join(ProductTeamMember, ProductTeamMember.campaign_id == ProductCampaign.id)
            .where(
                Workspace.owner_id == user.id,
                ProductTeamMember.role.in_(("PIONEER", "CLIENT")),
                ProductTeamMember.status == "ACTIVE",
                ProductCampaign.id == campaign_id,
            )
        ).all())
        pending = [item for item in owned_campaigns if (item.feedback or {}).get("approval_status") == "PENDING"]
        if len(pending) != 1:
            return None
        campaign = pending[0]
        organization = db.get(ProductOrganization, campaign.organization_id)
        company = db.get(ProductCompany, campaign.company_id)
        if organization is None or company is None:
            return None
        for field, value in changes.items():
            setattr(campaign, field, value)
        campaign.status = "ACTIVE"
        campaign.feedback = {
            **(campaign.feedback or {}),
            "approval_status": "APPROVED",
            "approval_decided_at": _now().isoformat(),
            "approval_decided_by": user.id,
            "approval_source": "telegram_edited_message",
        }
        _record(db, organization.id, user.id, "campaign.edited_by_creator", "Campaign", campaign.id, fields=sorted(changes))
        _record(db, organization.id, user.id, "campaign.approval_approved", "Campaign", campaign.id, source="telegram_edited_message")
        db.commit()
        return campaign_view(company, campaign, active_entitlement(db, campaign.id))

    match = re.match(r"^(да|нет)(?:\s|[!.,:;—-]|$)", text.strip().casefold())
    if match is None:
        return None
    decision = match.group(1) == "да"
    owned_campaigns = list(db.scalars(
        select(ProductCampaign)
        .join(ProductOrganization, ProductOrganization.id == ProductCampaign.organization_id)
        .join(Workspace, Workspace.id == ProductOrganization.workspace_id)
        .join(ProductTeamMember, ProductTeamMember.campaign_id == ProductCampaign.id)
        .where(
            Workspace.owner_id == user.id,
            ProductTeamMember.role.in_(("PIONEER", "CLIENT")),
            ProductTeamMember.status == "ACTIVE",
        )
    ).all())
    pending = [item for item in owned_campaigns if (item.feedback or {}).get("approval_status") == "PENDING"]
    campaign_match = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text.casefold())
    if campaign_match:
        pending = [item for item in pending if item.id.casefold() == campaign_match.group(0)]
    if len(pending) != 1:
        return None
    return apply_creator_decision(db, user, pending[0].id, approved=decision)


def poll_creator_approvals(db: Session, *, max_messages: int = 20) -> dict[str, int]:
    """Read the Creator's direct Telegram chat and apply unambiguous Да/Нет replies."""
    destinations = list(db.execute(
        select(ProductOrganization, Workspace, TelegramAccountProfile)
        .join(Workspace, Workspace.id == ProductOrganization.workspace_id)
        .join(TelegramAccountProfile, TelegramAccountProfile.workspace_id == Workspace.id)
        .where(
            ProductOrganization.telegram_report_recipient.is_not(None),
            ProductOrganization.telegram_report_recipient != "",
            TelegramAccountProfile.authorization_status == "AUTHORIZED",
        )
        .order_by(ProductOrganization.created_at.desc(), TelegramAccountProfile.created_at.desc())
    ).all())
    synced = 0
    applied = 0
    for organization, workspace, profile in destinations:
        creator = db.get(User, workspace.owner_id)
        if creator is None:
            continue
        recipient = organization.telegram_report_recipient or ""
        dialog = db.scalar(select(TelegramDialog).where(
            TelegramDialog.integration_account_id == profile.integration_account_id,
            TelegramDialog.external_dialog_id == recipient,
        ))
        if dialog is None:
            dialog = TelegramDialog(
                workspace_id=workspace.id,
                integration_account_id=profile.integration_account_id,
                external_dialog_id=recipient,
                dialog_type="USER",
                title=recipient,
                username=recipient.lstrip("@"),
                is_public=False,
                is_joined=False,
                can_send_messages=True,
                can_view_history=True,
            )
            db.add(dialog)
            db.flush()
        try:
            from .telegram_engine.engine import TelegramEngineService

            rows = TelegramEngineService().sync_messages(
                db,
                profile=profile,
                dialog=dialog,
                actor=creator,
                max_messages=max_messages,
                since=dialog.last_synced_at,
            )
        except Exception:  # noqa: BLE001 - isolate sync failures to this Telegram dialog
            logger.warning("Skipping Scout Telegram dialog after sync failure")
            continue
        synced += len(rows)
        for row in rows:
            if row.direction != "INBOUND" or not row.text:
                continue
            if apply_creator_telegram_reply(db, creator, row.text) is not None:
                applied += 1
    return {"synced": synced, "applied": applied}


def update_campaign(db: Session, user: User, campaign_id: str, *, name: str | None = None, commercial_task: str | None = None, geography: str | None = None, minimum_value: float | None = None) -> dict[str, Any]:
    organization, campaign = _campaign(db, user, campaign_id)
    if campaign.status == "CLOSED":
        raise HTTPException(status_code=409, detail="Closed campaign cannot be edited")
    role = customer_role(db, user, organization.workspace_id)
    member = db.scalar(select(ProductTeamMember).where(ProductTeamMember.campaign_id == campaign.id, ProductTeamMember.user_id == user.id, ProductTeamMember.status == "ACTIVE"))
    if role != "CREATOR" and (member is None or member.role != "PIONEER"):
        raise HTTPException(status_code=403, detail="Campaign edit permission required")
    if name is not None:
        campaign.name = name.strip()
    if commercial_task is not None:
        campaign.commercial_task = commercial_task.strip()
    if geography is not None:
        campaign.geography = geography.strip()
    if minimum_value is not None:
        campaign.minimum_value = minimum_value
    if _requires_creator_approval(db, campaign.id):
        campaign.status = "DRAFT"
        campaign.feedback = {**(campaign.feedback or {}), "approval_status": "PENDING", "approval_requested_at": None, "approval_message_id": None}
    _record(db, organization.id, user.id, "campaign.edited", "Campaign", campaign.id)
    db.commit()
    if _requires_creator_approval(db, campaign.id):
        request_creator_approval(db, campaign)
    return campaign_view(db.get(ProductCompany, campaign.company_id), campaign, active_entitlement(db, campaign.id))


def set_campaign_status(db: Session, user: User, campaign_id: str, status: str) -> dict[str, Any]:
    if status not in {"PAUSED", "CLOSED"}:
        raise HTTPException(status_code=422, detail="Unsupported campaign status")
    organization, campaign = _campaign(db, user, campaign_id)
    if campaign.status == "CLOSED":
        raise HTTPException(status_code=409, detail="Closed campaign cannot be changed")
    campaign.status = status
    _record(db, organization.id, user.id, f"campaign.{status.lower()}", "Campaign", campaign.id)
    db.commit()
    return campaign_view(db.get(ProductCompany, campaign.company_id), campaign, active_entitlement(db, campaign.id))


def create_payment(db: Session, user: User, campaign_id: str, plan_code: str) -> dict[str, Any]:
    organization, campaign = _campaign(db, user, campaign_id)
    plan = PricingPolicyV1.plan(plan_code)
    role = customer_role(db, user, organization.workspace_id)
    if role == "PIONEER" and plan.commercial_class not in {"PIONEER"}:
        raise HTTPException(status_code=422, detail="Pioneer pricing plan required")
    if role == "CLIENT" and plan.commercial_class not in {"CLIENT"}:
        raise HTTPException(status_code=422, detail="Client pricing plan required")
    if role == "PIONEER" and plan_code in {"PIONEER_SETUP", "PIONEER_MONTHLY"} and not (campaign.feedback or {}).get("trial_ends_at"):
        raise HTTPException(status_code=409, detail="Payment opens after the first scan cycle completes")
    if role == "PIONEER" and plan_code == "PIONEER_SETUP" and pioneer_trial_active(campaign):
        raise HTTPException(status_code=409, detail="Payment opens after the 3-day period")
    company = db.get(ProductCompany, campaign.company_id)
    if plan_code == "PAID_TRIAL" and company and company.trial_used_at is not None:
        raise HTTPException(status_code=409, detail="Paid trial already used for this company")
    if campaign.policy_status == "PROHIBITED":
        raise HTTPException(status_code=422, detail="This campaign cannot be activated")
    if not (campaign.feedback or {}).get("model_confirmed"):
        raise HTTPException(status_code=409, detail="Please confirm the business understanding first")
    has_other_company = db.scalar(select(ProductCompany.id).where(ProductCompany.organization_id == organization.id, ProductCompany.id != campaign.company_id)) is not None
    onboarding_fee = PricingPolicyV1.additional_company_onboarding if has_other_company else 0
    total = plan.amount + onboarding_fee
    payment = ProductPayment(organization_id=organization.id, campaign_id=campaign.id, amount=total, plan_code=plan.code, external_reference=ManualPaymentProvider().create_payment(total, campaign.id))
    db.add(payment)
    campaign.status = "AWAITING_PAYMENT"
    _record(db, organization.id, user.id, "pricing.selected", "Campaign", campaign.id, plan=plan.code, amount=plan.amount)
    db.commit()
    return {"payment_id": payment.id, "state": payment.state, "amount": payment.amount, "onboarding_fee": onboarding_fee, "currency": payment.currency, "plan": plan.label, "days": plan.days}


def confirm_payment(db: Session, user: User, payment_id: str) -> dict[str, Any]:
    organization = _org(db, user)
    payment = db.scalar(select(ProductPayment).where(ProductPayment.id == payment_id, ProductPayment.organization_id == organization.id))
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.state == "CONFIRMED":
        entitlement = db.scalar(select(ProductEntitlement).where(ProductEntitlement.billing_agreement_id == db.scalar(select(ProductBillingAgreement.id).where(ProductBillingAgreement.payment_id == payment.id))))
        return {"payment": payment.id, "state": payment.state, "entitlement": entitlement.id if entitlement else None}
    if payment.state != "PENDING":
        raise HTTPException(status_code=409, detail="Payment is not confirmable")
    plan = PricingPolicyV1.plan(payment.plan_code)
    now = _now()
    payment.state = "CONFIRMED"
    payment.confirmed_at = now
    agreement = ProductBillingAgreement(organization_id=organization.id, campaign_id=payment.campaign_id, payment_id=payment.id, commercial_class=plan.commercial_class)
    db.add(agreement)
    db.flush()
    entitlement = ProductEntitlement(organization_id=organization.id, company_id=db.get(ProductCampaign, payment.campaign_id).company_id, campaign_id=payment.campaign_id, billing_agreement_id=agreement.id, starts_at=now, expires_at=now + timedelta(days=plan.days), plan_code=plan.code, amount_paid=payment.amount)
    db.add(entitlement)
    campaign = db.get(ProductCampaign, payment.campaign_id)
    was_expired = campaign.status == "EXPIRED"
    campaign.status = "ACTIVE"
    company = db.get(ProductCompany, campaign.company_id)
    if payment.plan_code == "PAID_TRIAL":
        company.trial_used_at = now
        company.trial_campaign_id = campaign.id
    db.add(ProductNotification(organization_id=organization.id, campaign_id=campaign.id, user_id=user.id, title="Кампания активирована", body=f"Hunter будет присылать новые возможности до {entitlement.expires_at:%d.%m.%Y}."))
    _record(db, organization.id, user.id, "payment.confirmed", "Payment", payment.id)
    _record(db, organization.id, user.id, "entitlement.issued", "Entitlement", entitlement.id, expires_at=entitlement.expires_at.isoformat())
    if was_expired:
        _record(db, organization.id, user.id, "campaign.renewed", "Campaign", campaign.id)
    db.commit()
    return {"payment": payment.id, "state": payment.state, "entitlement": entitlement.id, "access_until": entitlement.expires_at.isoformat()}


def set_payment_state(db: Session, payment_id: str, state: str) -> ProductPayment:
    if state not in PAYMENT_STATES:
        raise ValueError(f"unsupported payment state: {state}")
    payment = db.get(ProductPayment, payment_id)
    if payment is None:
        raise ValueError("payment not found")
    if payment.state == "CONFIRMED" and state != "CONFIRMED":
        raise ValueError("confirmed payment cannot be changed without a refund workflow")
    payment.state = state
    db.commit()
    return payment


def expire_entitlements(db: Session) -> int:
    now = _now()
    closed = 0
    pioneer_campaigns = list(db.scalars(select(ProductCampaign).where(ProductCampaign.status != "CLOSED")).all())
    for campaign in pioneer_campaigns:
        feedback = campaign.feedback or {}
        trial_ends_at = feedback.get("trial_ends_at")
        if trial_ends_at and datetime.fromisoformat(trial_ends_at) <= now and active_entitlement(db, campaign.id) is None:
            campaign.status = "CLOSED"
            campaign.feedback = {**feedback, "closed_at": now.isoformat(), "closed_reason": "Pioneer did not select paid access after the 3-day period"}
            closed += 1
            _record(db, campaign.organization_id, None, "campaign.closed_after_trial", "Campaign", campaign.id)
    rows = list(db.scalars(select(ProductEntitlement).where(ProductEntitlement.status == "ACTIVE", ProductEntitlement.expires_at <= now)).all())
    for entitlement in rows:
        entitlement.status = "EXPIRED"
        campaign = db.get(ProductCampaign, entitlement.campaign_id)
        if campaign:
            campaign.status = "EXPIRED"
            _record(db, entitlement.organization_id, None, "entitlement.expired", "Entitlement", entitlement.id)
    db.commit()
    return len(rows) + closed


def opportunity_view(opportunity: ProductOpportunity, *, include_source: bool = True) -> dict[str, Any]:
    view = {"id": opportunity.id, "title": opportunity.title, "summary": opportunity.summary, "need": opportunity.need, "location": opportunity.location, "budget": opportunity.budget, "appeared_at": opportunity.appeared_at.isoformat(), "freshness": max(0, int((_now() - opportunity.appeared_at).total_seconds() / 3600)), "why_matches": opportunity.why_matches, "status": opportunity.status, "track": getattr(opportunity, "track", "ACTIVE_DEMAND")}
    if opportunity.contact_url:
        view["contact_url"] = opportunity.contact_url
    if include_source:
        view["source_url"] = opportunity.source_url
        view["evidence"] = getattr(opportunity, "evidence_json", {}) or {}
        view["enrichment"] = getattr(opportunity, "enrichment_json", {}) or {}
    return view


router = APIRouter(prefix="/api/customer", tags=["customer-product"])


@router.post("/onboarding")
def create_onboarding(payload: OnboardingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return onboard(db, user, payload)


@router.post("/pioneer01/register", status_code=201)
def create_pioneer01(payload: PioneerRegisterIn, db: Session = Depends(get_db)):
    return register_pioneer(db, payload)


@router.post("/pioneer01/qa-accounts", status_code=201)
def create_pioneer01_qa(payload: PioneerQAIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return register_pioneer_qa(db, user, payload)


@router.post("/campaigns/{campaign_id}/confirm")
def confirm_campaign_model(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return confirm_model(db, user, campaign_id)


@router.post("/campaigns/{campaign_id}/launch")
def launch_campaign_route(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return launch_campaign(db, user, campaign_id)


@router.patch("/campaigns/{campaign_id}")
def edit_campaign_route(campaign_id: str, payload: CampaignEditIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return update_campaign(db, user, campaign_id, **payload.model_dump())


class CampaignApprovalIn(BaseModel):
    approved: bool


@router.post("/campaigns/{campaign_id}/approval")
def approve_campaign_route(campaign_id: str, payload: CampaignApprovalIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return apply_creator_decision(db, user, campaign_id, approved=payload.approved)


@router.post("/campaigns/{campaign_id}/pause")
def pause_campaign_route(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return set_campaign_status(db, user, campaign_id, "PAUSED")


@router.post("/campaigns/{campaign_id}/close")
def close_campaign_route(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return set_campaign_status(db, user, campaign_id, "CLOSED")


@router.post("/account", status_code=201)
def create_account(payload: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email.lower())) is not None:
        raise HTTPException(status_code=409, detail="Account already exists")
    user = User(email=payload.email.lower(), name=payload.name, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    workspace = Workspace(name=payload.organization_name, slug=f"customer-{user.id[:8]}", owner_id=user.id)
    db.add(workspace)
    db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="OWNER", joined_at=_now()))
    organization = ProductOrganization(workspace_id=workspace.id, name=payload.organization_name)
    db.add(organization)
    db.flush()
    db.add(ProductAuditEvent(organization_id=organization.id, actor_id=user.id, action="organization.created", entity_type="Organization", entity_id=organization.id))
    db.commit()
    return {"user_id": user.id, "organization_id": organization.id, "workspace_id": workspace.id}


def _require_creator(db: Session, user: User) -> ProductOrganization:
    organization = _org(db, user)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Creator access required")
    return organization


@router.get("/access")
def account_access(user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _require_creator(db, user)
    members = db.scalars(select(WorkspaceMember).where(WorkspaceMember.workspace_id == organization.workspace_id, WorkspaceMember.status == "ACTIVE", WorkspaceMember.role.in_(["PIONEER", "CLIENT"])).order_by(WorkspaceMember.id)).all()
    return {"accounts": [{"user_id": member.user_id, "login": db.get(User, member.user_id).email, "name": db.get(User, member.user_id).name, "telegram_recipient": db.get(User, member.user_id).telegram_recipient, "role": member.role, "status": member.status, "password": "Сохранён безопасно; для смены используйте «Сбросить пароль»"} for member in members if db.get(User, member.user_id) is not None]}


@router.post("/access/reset-password")
def reset_account_password(payload: AccessResetIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _require_creator(db, user)
    member = db.scalar(select(WorkspaceMember).where(WorkspaceMember.workspace_id == organization.workspace_id, WorkspaceMember.user_id == payload.user_id, WorkspaceMember.role.in_(["PIONEER", "CLIENT"]), WorkspaceMember.status == "ACTIVE"))
    if member is None:
        raise HTTPException(status_code=404, detail="Account not found")
    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Account not found")
    temporary_password = secrets.token_urlsafe(9)
    target.password_hash = hash_password(temporary_password)
    revoke_user_sessions(db, target.id)
    db.commit()
    return {"user_id": target.id, "login": target.email, "temporary_password": temporary_password, "one_time": True}


def _telegram_reporting_view(db: Session, user: User) -> dict[str, Any]:
    organization = _require_creator(db, user)
    profiles = list(db.scalars(select(TelegramAccountProfile).where(TelegramAccountProfile.workspace_id == organization.workspace_id).order_by(TelegramAccountProfile.created_at.desc())).all())
    selected = next((item for item in profiles if item.id == organization.telegram_report_profile_id), None) or (profiles[0] if profiles else None)
    return {
        "workspace_id": organization.workspace_id,
        "recipient": organization.telegram_report_recipient,
        "profile_id": selected.id if selected else None,
        "sender": {
            "username": selected.username if selected else None,
            "phone_masked": selected.phone_masked if selected else None,
            "authorization_status": selected.authorization_status if selected else "NOT_CONFIGURED",
            "connection_status": selected.connection_status if selected else "DISCONNECTED",
            "safety_status": selected.safety_status if selected else "DISCONNECTED",
        },
    }


@router.get("/telegram-reporting")
def telegram_reporting(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _telegram_reporting_view(db, user)


@router.patch("/telegram-reporting")
def update_telegram_reporting(payload: TelegramReportingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _require_creator(db, user)
    try:
        recipient = normalize_telegram_recipient(payload.recipient)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid Telegram recipient") from exc
    profile = None
    if payload.profile_id:
        profile = db.scalar(select(TelegramAccountProfile).where(TelegramAccountProfile.id == payload.profile_id, TelegramAccountProfile.workspace_id == organization.workspace_id))
        if profile is None:
            raise HTTPException(status_code=404, detail="Telegram sender profile not found")
    else:
        profile = db.scalar(select(TelegramAccountProfile).where(TelegramAccountProfile.workspace_id == organization.workspace_id).order_by(TelegramAccountProfile.created_at.desc()))
    organization.telegram_report_recipient = recipient
    organization.telegram_report_profile_id = profile.id if profile else None
    _record(db, organization.id, user.id, "telegram.reporting.updated", "Organization", organization.id, recipient=recipient, profile_id=organization.telegram_report_profile_id)
    db.commit()
    return _telegram_reporting_view(db, user)


@router.post("/campaigns/{campaign_id}/first-scan/complete")
def complete_first_scan(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return mark_first_scan_complete(db, user, campaign_id)


@router.get("/pioneer-reports")
def pioneer_reports(user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _require_creator(db, user)
    reports = db.scalars(select(ProductNotification).where(
        ProductNotification.organization_id == organization.id,
        ProductNotification.kind == "TELEGRAM_CYCLE",
    ).order_by(ProductNotification.created_at.desc())).all()
    return {"reports": [{"id": report.id, "campaign_id": report.campaign_id, "user_id": report.user_id, "title": report.title, "body": report.body, "created_at": report.created_at.isoformat()} for report in reports]}


@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _org(db, user)
    rows = db.scalars(select(ProductNotification).where(
        ProductNotification.organization_id == organization.id,
        ProductNotification.user_id == user.id,
    ).order_by(ProductNotification.created_at.desc()).limit(50)).all()
    return {"notifications": [{
        "id": row.id,
        "campaign_id": row.campaign_id,
        "kind": row.kind,
        "title": row.title,
        "body": row.body,
        "created_at": row.created_at.isoformat(),
        "read": row.read_at is not None,
    } for row in rows]}


@router.get("/user-reports")
def user_reports(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return creator_user_reports(db, user)


@router.get("/overview")
def overview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _org(db, user)
    expire_entitlements(db)
    role = customer_role(db, user, organization.workspace_id)
    campaigns = _visible_campaigns_for_user(db, organization, user, role)
    result = []
    campaign_ids = [campaign.id for campaign in campaigns]
    for campaign in campaigns:
        company = db.get(ProductCompany, campaign.company_id)
        entitlement = active_entitlement(db, campaign.id)
        pioneer_campaign = _is_pioneer_campaign(db, campaign.id)
        feedback = campaign.feedback or {}
        if role == "CREATOR" and _requires_creator_approval(db, campaign.id) and feedback.get("approval_status") is None:
            request_creator_approval(db, campaign)
        result.append(campaign_view(company, campaign, entitlement, is_pioneer_campaign=pioneer_campaign, requires_creator_approval=_requires_creator_approval(db, campaign.id)))
    today_start, tomorrow_start = _today_utc_bounds()
    opportunity_query = [ProductOpportunity.organization_id == organization.id]
    if role != "CREATOR":
        if not campaign_ids:
            return {"organization": organization.name, "role": role, "campaigns": result, "new_opportunities": 0, "new_prospects_with_signal": 0, "in_work": 0, "skipped": 0, "contacts": 0}
        opportunity_query.append(ProductOpportunity.campaign_id.in_(campaign_ids))
    new_rows = list(db.scalars(select(ProductOpportunity).where(
        *opportunity_query,
        ProductOpportunity.status == "NEW",
        ProductOpportunity.appeared_at >= today_start,
        ProductOpportunity.appeared_at < tomorrow_start,
    )).all())
    new_count = sum(1 for opportunity in new_rows if getattr(opportunity, "track", "ACTIVE_DEMAND") == "ACTIVE_DEMAND")
    new_prospects_count = sum(1 for opportunity in new_rows if role == "CREATOR" and opportunity.track == "PROSPECT_SIGNAL")
    in_work_count = len(list(db.scalars(select(ProductOpportunity).where(*opportunity_query, ProductOpportunity.status == "TAKEN")).all()))
    skipped_count = len(list(db.scalars(select(ProductOpportunity).where(*opportunity_query, ProductOpportunity.status == "SKIPPED")).all()))
    contacts_count = len(list(db.scalars(select(ProductOpportunity).where(*opportunity_query, ProductOpportunity.status == "CONTACT")).all()))
    return {"organization": organization.name, "role": role, "campaigns": result, "new_opportunities": new_count, "new_prospects_with_signal": new_prospects_count, "in_work": in_work_count, "skipped": skipped_count, "contacts": contacts_count}


@router.get("/opportunity/signals")
def opportunity_signals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _org(db, user)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Opportunity is available to the Creator")
    rows = db.scalars(
        select(ProductOpportunity)
        .where(ProductOpportunity.organization_id == organization.id, ProductOpportunity.track == "PROSPECT_SIGNAL")
        .order_by(ProductOpportunity.appeared_at.desc(), ProductOpportunity.id)
        .limit(100)
    ).all()
    independent = db.scalars(select(ProductAuditEvent).where(
        ProductAuditEvent.organization_id == organization.id,
        ProductAuditEvent.entity_type == "OpportunitySignal",
        ProductAuditEvent.action == "opportunity.signal_found",
    ).order_by(ProductAuditEvent.created_at.desc(), ProductAuditEvent.id).limit(100)).all()
    signals = [
        {**{key: (event.details or {}).get(key) for key in (
            "title", "summary", "why_matches", "location", "source_url", "website_check",
        )}, "id": event.entity_id} for event in independent
    ] + [opportunity_view(row) for row in rows]
    timeline: dict[str, list[dict[str, Any]]] = {signal["id"]: [] for signal in signals}
    if timeline:
        events = db.scalars(select(ProductAuditEvent).where(
            ProductAuditEvent.organization_id == organization.id,
            ProductAuditEvent.entity_type == "OpportunitySignal",
            ProductAuditEvent.entity_id.in_(timeline),
            ProductAuditEvent.action.in_(("opportunity.request_sent", "opportunity.reply_received")),
        ).order_by(ProductAuditEvent.created_at, ProductAuditEvent.id))
        for event in events:
            timeline[event.entity_id].append({
                **(event.details or {}), "id": event.id,
                "kind": "request" if event.action == "opportunity.request_sent" else "reply",
            })
    return {"organization": organization.name, "signals": [
        {**signal, "communications": timeline[signal["id"]]} for signal in signals
    ]}


class OpportunityCompanyIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    summary: str = Field(min_length=1, max_length=4000)
    location: str = Field(default="", max_length=200)
    source_url: str = Field(default="", max_length=800, pattern=r"^(?:https?://[^\s]+)?$")
    website_check: Literal["unchecked", "found", "not_found"] = "unchecked"
    why_matches: str = Field(default="", max_length=2000)

    @field_validator("title", "summary", "location", "source_url", "why_matches", mode="before")
    @classmethod
    def trim(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


@router.post("/opportunity/signals", status_code=201)
def create_opportunity_company(payload: OpportunityCompanyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization = _org(db, user)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Opportunity is available to the Creator")
    signal_id = str(uuid4())
    details = payload.model_dump()
    db.add(ProductAuditEvent(
        id=signal_id, organization_id=organization.id, actor_id=user.id,
        action="opportunity.signal_found", entity_type="OpportunitySignal", entity_id=signal_id, details=details,
    ))
    db.commit()
    return {**details, "id": signal_id, "communications": []}


class OpportunityCommunicationIn(BaseModel):
    kind: Literal["request", "reply"]
    channel: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=8000)
    occurred_at: datetime

    @field_validator("channel", "text", mode="before")
    @classmethod
    def trim(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


@router.post("/opportunity/signals/{signal_id}/communications", status_code=201)
def record_opportunity_communication(
    signal_id: str, payload: OpportunityCommunicationIn, user: User = Depends(current_user), db: Session = Depends(get_db),
):
    organization = _org(db, user)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Opportunity is available to the Creator")
    signal = db.scalar(select(ProductOpportunity.id).where(
        ProductOpportunity.id == signal_id, ProductOpportunity.organization_id == organization.id,
        ProductOpportunity.track == "PROSPECT_SIGNAL",
    ))
    if signal is None:
        signal = db.scalar(select(ProductAuditEvent.entity_id).where(
            ProductAuditEvent.organization_id == organization.id,
            ProductAuditEvent.entity_type == "OpportunitySignal",
            ProductAuditEvent.action == "opportunity.signal_found",
            ProductAuditEvent.entity_id == signal_id,
        ).limit(1))
    if signal is None:
        raise HTTPException(status_code=404, detail="Opportunity signal not found")
    if payload.occurred_at.tzinfo is None or payload.occurred_at > datetime.now(UTC):
        raise HTTPException(status_code=422, detail="A past timestamp with a time zone is required")
    action = "opportunity.request_sent" if payload.kind == "request" else "opportunity.reply_received"
    event = ProductAuditEvent(
        organization_id=organization.id, actor_id=user.id, action=action,
        entity_type="OpportunitySignal", entity_id=signal,
        details={"channel": payload.channel, "text": payload.text, "occurred_at": payload.occurred_at.isoformat()},
    )
    db.add(event)
    db.flush()
    result = {**event.details, "id": event.id, "kind": payload.kind}
    db.commit()
    return result


@router.get("/campaigns/{campaign_id}/opportunities")
def feed(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization, campaign = _campaign(db, user, campaign_id)
    role = customer_role(db, user, organization.workspace_id)
    entitlement = active_entitlement(db, campaign.id)
    if entitlement is None and not (role == "PIONEER" and pioneer_trial_active(campaign)):
        db.commit()
        return {"campaign": campaign_view(db.get(ProductCompany, campaign.company_id), campaign, None), "opportunities": [], "service": "expired"}
    opportunity_query = [ProductOpportunity.campaign_id == campaign.id]
    if role != "CREATOR":
        opportunity_query.append(ProductOpportunity.track == "ACTIVE_DEMAND")
    rows = db.scalars(select(ProductOpportunity).where(*opportunity_query).order_by(ProductOpportunity.appeared_at.desc())).all()
    return {"campaign": campaign_view(db.get(ProductCompany, campaign.company_id), campaign, entitlement), "opportunities": [opportunity_view(row, include_source=role not in {"PIONEER", "CLIENT"}) for row in rows]}


@router.post("/campaigns/{campaign_id}/payments")
def payment(campaign_id: str, payload: PaymentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return create_payment(db, user, campaign_id, payload.plan_code)


@router.post("/payments/{payment_id}/confirm")
def confirm(payment_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return confirm_payment(db, user, payment_id)


@router.post("/opportunities/{opportunity_id}/feedback")
def feedback(opportunity_id: str, payload: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    opportunity = db.get(ProductOpportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    organization, campaign = _campaign(db, user, opportunity.campaign_id)
    role = customer_role(db, user, organization.workspace_id)
    if active_entitlement(db, campaign.id) is None and not (role == "PIONEER" and pioneer_trial_active(campaign)):
        raise HTTPException(status_code=403, detail="Campaign access has expired")
    if payload.action not in {"TAKE", "SKIP"}:
        raise HTTPException(status_code=422, detail="Action must be TAKE or SKIP")
    opportunity.status = "TAKEN" if payload.action == "TAKE" else "SKIPPED"
    opportunity.feedback_reason = payload.reason
    opportunity.acted_by = user.id
    opportunity.acted_at = _now()
    _record(db, opportunity.organization_id, user.id, f"opportunity.{payload.action.lower()}", "Opportunity", opportunity.id, reason=payload.reason)
    db.commit()
    return opportunity_view(opportunity, include_source=role not in {"PIONEER", "CLIENT"})


@router.post("/campaigns/{campaign_id}/opportunities")
def add_opportunity(campaign_id: str, payload: OpportunityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization, campaign = _campaign(db, user, campaign_id)
    if active_entitlement(db, campaign.id) is None:
        raise HTTPException(status_code=403, detail="Campaign access has expired")
    opportunity = ProductOpportunity(organization_id=organization.id, company_id=campaign.company_id, campaign_id=campaign.id, **payload.model_dump())
    db.add(opportunity)
    db.add(ProductNotification(organization_id=organization.id, campaign_id=campaign.id, user_id=user.id, title="Новая возможность", body=payload.title))
    db.commit()
    return opportunity_view(opportunity)


@router.post("/campaigns/{campaign_id}/invite")
def invite(campaign_id: str, payload: InviteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization, campaign = _campaign(db, user, campaign_id)
    member = db.scalar(select(ProductTeamMember).where(ProductTeamMember.campaign_id == campaign.id, ProductTeamMember.user_id == user.id, ProductTeamMember.status == "ACTIVE"))
    if member and member.role not in {"ORGANIZATION_OWNER", "COMPANY_ADMIN", "CAMPAIGN_MANAGER"}:
        raise HTTPException(status_code=403, detail="Team invitation permission required")
    if payload.role not in {"COMPANY_ADMIN", "CAMPAIGN_MANAGER", "MEMBER", "VIEWER"}:
        raise HTTPException(status_code=422, detail="Unsupported team role")
    raw_token = secrets.token_urlsafe(24)
    invitation = ProductTeamInvitation(organization_id=organization.id, company_id=campaign.company_id, campaign_id=campaign.id, email=payload.email.lower(), role=payload.role, token_hash=hashlib.sha256(raw_token.encode()).hexdigest(), expires_at=_now() + timedelta(days=7))
    db.add(invitation)
    _record(db, organization.id, user.id, "team.invitation", "Campaign", campaign.id, email=payload.email.lower(), role=payload.role)
    db.commit()
    return {"invitation_id": invitation.id, "email": invitation.email, "role": invitation.role, "expires_at": invitation.expires_at.isoformat()}


@router.post("/campaigns/{campaign_id}/founder-override")
def founder_override(campaign_id: str, payload: OverrideIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    organization, campaign = _campaign(db, user, campaign_id)
    workspace_member = db.scalar(select(WorkspaceMember).where(WorkspaceMember.workspace_id == organization.workspace_id, WorkspaceMember.user_id == user.id, WorkspaceMember.status == "ACTIVE"))
    if workspace_member is None or workspace_member.role not in {"OWNER", "ADMIN"}:
        raise HTTPException(status_code=403, detail="Founder override requires organization administration")
    if payload.free_days > 30:
        raise HTTPException(status_code=422, detail="Free period cannot exceed 30 days")
    override = ProductFounderOverride(organization_id=organization.id, campaign_id=campaign.id, granted_by=user.id, starts_at=_now(), **payload.model_dump())
    db.add(override)
    _record(db, organization.id, user.id, "founder.override", "Campaign", campaign.id, reason=payload.reason)
    db.commit()
    return {"override_id": override.id, "audited": True}
