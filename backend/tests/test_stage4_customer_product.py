from datetime import datetime, timedelta

import pytest
from app.customer_product import (
    PioneerQAIn,
    PricingPolicyV1,
    active_entitlement,
    confirm_model,
    confirm_payment,
    create_payment,
    expire_entitlements,
    onboard,
    register_pioneer_qa,
    set_payment_state,
)
from app.db import get_db
from app.main import app
from app.models import (
    Base,
    ProductAuditEvent,
    ProductCampaign,
    ProductCompany,
    ProductOpportunity,
    ProductOrganization,
    ProductTeamMember,
    User,
    Workspace,
    WorkspaceMember,
)
from app.security import create_access_token, hash_password
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture()
def qa_db():
    engine = create_engine("sqlite:///:memory:")
    table_names = ("users", "workspaces", "workspace_members", "product_organizations", "product_team_members", "product_audit_events")
    Base.metadata.create_all(engine, tables=[Base.metadata.tables[name] for name in table_names])
    with Session(engine) as session:
        yield session


@pytest.fixture()
def workspace_user(db):
    user = User(email="stage4@example.local", name="Stage 4", password_hash=hash_password("secret"))
    db.add(user)
    db.flush()
    workspace = Workspace(name="Stage 4", slug="stage-4", owner_id=user.id)
    db.add(workspace)
    db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="OWNER", status="ACTIVE"))
    db.commit()
    return workspace, user


def onboarding_payload(name: str, demand: str = "Нужны новые клиенты на услуги"):
    from app.customer_product import OnboardingIn
    return OnboardingIn(name=name, description=f"Компания {name} оказывает услуги клиентам", country="Россия", region="Красноярск", demand=demand)


def test_pricing_policy_v1_is_explicit_and_no_free_forever():
    assert PricingPolicyV1.plan("PAID_TRIAL").amount == 25_000
    assert PricingPolicyV1.plan("PAID_TRIAL").days == 14
    assert [PricingPolicyV1.plan(code).amount for code in ("STANDARD_30", "STANDARD_90", "STANDARD_180", "STANDARD_365")] == [50_000, 135_000, 255_000, 480_000]
    assert PricingPolicyV1.additional_company_onboarding == 15_000
    with pytest.raises(ValueError):
        PricingPolicyV1.validate_free_days(31)


def test_payment_states_include_pending_and_failed(db, workspace_user):
    _workspace, user = workspace_user
    result = onboard(db, user, onboarding_payload("State Check"))
    confirm_model(db, user, result["id"])
    payment = create_payment(db, user, result["id"], "STANDARD_30")
    failed = set_payment_state(db, payment["payment_id"], "FAILED")
    assert failed.state == "FAILED"


def test_onboarding_payment_entitlement_and_expiration(db, workspace_user):
    _workspace, user = workspace_user
    result = onboard(db, user, onboarding_payload("Vitrina", "Нужны клиенты на создание сайтов"))
    confirm_model(db, user, result["id"])
    payment = create_payment(db, user, result["id"], "PAID_TRIAL")
    assert payment["state"] == "PENDING"
    confirmed = confirm_payment(db, user, payment["payment_id"])
    assert confirmed["state"] == "CONFIRMED"
    entitlement = active_entitlement(db, result["id"])
    assert entitlement is not None
    entitlement.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    assert expire_entitlements(db) == 1
    assert active_entitlement(db, result["id"]) is None
    renewal = create_payment(db, user, result["id"], "STANDARD_30")
    confirm_payment(db, user, renewal["payment_id"])
    assert active_entitlement(db, result["id"]) is not None


def test_one_company_one_coherent_task_and_second_company_isolated(db, workspace_user):
    _workspace, user = workspace_user
    first = onboard(db, user, onboarding_payload("Vitrina", "Создание сайтов для бизнеса"))
    second = onboard(db, user, onboarding_payload("North Industrial", "Поставка промышленного оборудования"))
    assert first["id"] != second["id"]
    assert first["company"] != second["company"]
    confirm_model(db, user, first["id"])
    first_payment = create_payment(db, user, first["id"], "STANDARD_30")
    confirm_payment(db, user, first_payment["payment_id"])
    campaign = db.get(ProductCampaign, first["id"])
    opportunity = ProductOpportunity(organization_id=campaign.organization_id, company_id=campaign.company_id, campaign_id=first["id"], dedupe_key="e2e-1", title="Нужен сайт", summary="Компания ищет подрядчика", need="Сайт для нового продукта", location="Красноярск", budget="от 100 000 ₽", appeared_at=datetime.utcnow(), why_matches="Подходит по услуге и географии")
    db.add(opportunity)
    db.commit()
    assert active_entitlement(db, second["id"]) is None
    assert opportunity.campaign_id == first["id"]


def test_pioneer_campaign_feed_api_excludes_prospect_signal_when_active_demand_exists(db):
    creator = User(email="qa-feed-creator@example.local", name="QA Creator", password_hash=hash_password("secret"))
    pioneer = User(email="qa-feed-pioneer@example.local", name="QA Pioneer", password_hash=hash_password("secret"))
    db.add_all([creator, pioneer])
    db.flush()
    workspace = Workspace(name="QA Feed", slug="qa-feed", owner_id=creator.id)
    db.add(workspace)
    db.flush()
    organization = ProductOrganization(workspace_id=workspace.id, name=workspace.name)
    db.add(organization)
    db.add_all([
        WorkspaceMember(workspace_id=workspace.id, user_id=creator.id, role="OWNER", status="ACTIVE"),
        WorkspaceMember(workspace_id=workspace.id, user_id=pioneer.id, role="PIONEER", status="ACTIVE"),
    ])
    db.flush()
    company = ProductCompany(
        organization_id=organization.id,
        name="Synthetic QA company",
        description="Synthetic data for access-control verification",
        country="Россия",
        customer_demand="Нужны клиенты на сайт",
    )
    db.add(company)
    db.flush()
    campaign = ProductCampaign(
        organization_id=organization.id,
        company_id=company.id,
        name="Synthetic QA campaign",
        commercial_task="Создание сайта",
        geography="Красноярск",
        status="ACTIVE",
        feedback={"trial_ends_at": (datetime.utcnow() + timedelta(days=1)).isoformat()},
    )
    db.add(campaign)
    db.flush()
    db.add(ProductTeamMember(
        organization_id=organization.id,
        company_id=company.id,
        campaign_id=campaign.id,
        user_id=pioneer.id,
        role="PIONEER",
        status="ACTIVE",
    ))
    active_demand = ProductOpportunity(
        organization_id=organization.id,
        company_id=company.id,
        campaign_id=campaign.id,
        dedupe_key="qa-active-demand",
        track="ACTIVE_DEMAND",
        title="Нужен сайт",
        summary="Покупатель ищет исполнителя",
        need="Создать сайт",
        appeared_at=datetime.utcnow(),
        why_matches="Совпадает с услугой кампании",
    )
    prospect_signal = ProductOpportunity(
        organization_id=organization.id,
        company_id=company.id,
        campaign_id=campaign.id,
        dedupe_key="qa-prospect-signal",
        track="PROSPECT_SIGNAL",
        title="Компания наняла маркетолога",
        summary="Синтетический перспективный сигнал без запроса покупателя",
        need="Проверить возможную потребность",
        appeared_at=datetime.utcnow(),
        why_matches="Синтетический QA-сигнал",
    )
    db.add_all([active_demand, prospect_signal])
    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).get(
            f"/api/customer/campaigns/{campaign.id}/opportunities",
            headers={"Authorization": f"Bearer {create_access_token(pioneer.id)}"},
        )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    opportunities = response.json()["opportunities"]
    assert len(opportunities) == 1
    assert [item["id"] for item in opportunities] == [active_demand.id]
    assert prospect_signal.id not in {item["id"] for item in opportunities}


@pytest.mark.parametrize(
    "name,demand",
    [
        ("Vitrina", "Нужны клиенты на создание сайтов"),
        ("Bali Excursions", "Нужны туристы на экскурсии на Бали"),
        ("Bright Dental", "Нужны пациенты на стоматологические услуги"),
        ("Urban Estate", "Нужны собственники и покупатели недвижимости"),
        ("North Industrial", "Нужны корпоративные заказчики оборудования"),
    ],
)
def test_five_businesses_use_the_same_generic_customer_flow(db, workspace_user, name, demand):
    _workspace, user = workspace_user
    result = onboard(db, user, onboarding_payload(name, demand))
    confirm_model(db, user, result["id"])
    payment = create_payment(db, user, result["id"], "STANDARD_30")
    confirmed = confirm_payment(db, user, payment["payment_id"])
    assert confirmed["state"] == "CONFIRMED"
    assert active_entitlement(db, result["id"]) is not None


def test_creator_can_create_silent_qa_pioneer_without_telegram(qa_db, monkeypatch):
    from app import customer_product

    creator = User(email="qa-creator@example.local", name="QA Creator", password_hash=hash_password("secret"))
    qa_db.add(creator)
    qa_db.flush()
    workspace = Workspace(name="QA", slug="qa", owner_id=creator.id)
    qa_db.add(workspace)
    qa_db.flush()
    qa_db.add(ProductOrganization(workspace_id=workspace.id, name="QA"))
    qa_db.add(WorkspaceMember(workspace_id=workspace.id, user_id=creator.id, role="OWNER", status="ACTIVE"))
    qa_db.commit()
    monkeypatch.setattr(customer_product, "_send_pioneer_welcome", lambda *_args: (_ for _ in ()).throw(AssertionError("Telegram must not be called")))
    result = register_pioneer_qa(qa_db, creator, PioneerQAIn(login="qa-pioneer@example.local", name="QA Pioneer", password="qa-only-password"))

    assert result["role"] == "PIONEER"
    user = qa_db.get(User, result["user_id"])
    assert user is not None
    assert user.telegram_recipient is None
    membership = qa_db.scalar(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace.id, WorkspaceMember.user_id == user.id))
    assert membership is not None and membership.role == "PIONEER" and membership.status == "ACTIVE"
    audit = qa_db.scalar(select(ProductAuditEvent).where(ProductAuditEvent.actor_id == creator.id, ProductAuditEvent.entity_id == user.id))
    assert audit is not None and audit.action == "pioneer.qa_registered"


def test_non_creator_cannot_create_silent_qa_pioneer(qa_db):
    from app.customer_product import PioneerQAIn, register_pioneer_qa
    from fastapi import HTTPException

    outsider = User(email="outsider@example.local", name="Outsider", password_hash=hash_password("secret"))
    qa_db.add(outsider)
    qa_db.commit()

    with pytest.raises(HTTPException) as error:
        register_pioneer_qa(qa_db, outsider, PioneerQAIn(login="qa-pioneer@example.local", name="QA Pioneer", password="qa-only-password"))
    assert error.value.status_code == 403
