from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api import current_user
from .db import get_db
from .models import ProductCycleReport, ScoutSourceDiscoveryRun, ScoutSourceRecord, ScoutSourceRegistryEntry, ServiceRuntime, User
from .source_registry import (
    build_registry_summary,
    latest_snapshot,
    match_sources,
    source_entry_view,
)

router = APIRouter(prefix="/api/customer", tags=["scout-source-registry"])


@router.get("/source-registry")
def source_registry(
    q: str | None = Query(default=None, max_length=200),
    market: str | None = Query(default=None, max_length=160),
    pioneer: str | None = Query(default=None, max_length=160),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    from .customer_product import _org, customer_role

    organization = _org(db, user)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Source registry is available only to the Creator")
    snapshot = latest_snapshot(db)
    if snapshot is None:
        return {"snapshot": None, "summary": build_registry_summary([]), "operational": _operational_summary(db), "source_worker": _source_worker_view(db, organization.workspace_id), "sources": []}
    rows = list(db.scalars(select(ScoutSourceRegistryEntry).where(ScoutSourceRegistryEntry.snapshot_id == snapshot.id).order_by(ScoutSourceRegistryEntry.registry_id)).all())
    views = [source_entry_view(row) for row in rows]
    if q:
        needle = q.casefold()
        views = [row for row in views if needle in " ".join(str(row.get(key) or "") for key in ("name", "market", "region", "source_type", "comment", "demand_signal", "relevant_pioneers")).casefold()]
    if market:
        views = [row for row in views if row.get("market") == market]
    if pioneer:
        needle = pioneer.casefold()
        views = [row for row in views if any(needle in item.casefold() for item in row.get("relevant_pioneers", []))]
    summary = build_registry_summary([source_entry_view(row) for row in rows])
    return {"snapshot": {"version": snapshot.version, "filename": snapshot.filename, "snapshot_date": snapshot.snapshot_date, "source_count": snapshot.source_count}, "summary": summary, "operational": _operational_summary(db), "source_worker": _source_worker_view(db, organization.workspace_id), "sources": views[:limit]}


def _creator_or_403(db: Session, user: User):
    from .customer_product import _org, customer_role
    from fastapi import HTTPException
    organization = _org(db, user)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Source registry is available only to the Creator")
    return organization


def _operational_summary(db: Session) -> dict[str, object]:
    sources = list(db.scalars(select(ScoutSourceRecord)).all())
    counts: dict[str, int] = {}
    for source in sources:
        counts[source.status] = counts.get(source.status, 0) + 1
    return {"named_sources": len(sources), "by_status": counts, "active": sum(1 for source in sources if source.activity_status == "ACTIVE"), "potentially_useful": sum(1 for source in sources if (source.score or 0) >= 60), "permission_required": sum(1 for source in sources if source.requires_permission), "unverified": sum(1 for source in sources if source.status == "UNVERIFIED")}


@router.get("/source-registry/operations")
def source_registry_operations(
    platform: str | None = Query(default=None, max_length=32),
    market: str | None = Query(default=None, max_length=160),
    status: str | None = Query(default=None, max_length=40),
    activity: str | None = Query(default=None, max_length=32),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _creator_or_403(db, user)
    query = select(ScoutSourceRecord).order_by(ScoutSourceRecord.score.desc(), ScoutSourceRecord.last_observed_at.desc()).limit(limit)
    records = list(db.scalars(query).all())
    needle = q.casefold() if q else None
    records = [source for source in records if (not platform or source.platform == platform.upper()) and (not market or source.market == market) and (not status or source.status == status.upper()) and (not activity or source.activity_status == activity.upper()) and (not needle or needle in f"{source.title} {source.category or ''} {source.market or ''} {source.region or ''}".casefold())]
    return {"summary": _operational_summary(db), "sources": [{"id": source.id, "platform": source.platform, "object_kind": source.object_kind, "title": source.title, "canonical_url": source.canonical_url, "market": source.market, "region": source.region, "status": source.status, "access_status": source.access_status, "activity_status": source.activity_status, "score": source.score, "risk": source.risk, "evidence": source.evidence, "evidence_url": source.evidence_url, "last_observed_at": source.last_observed_at.isoformat() if source.last_observed_at else None} for source in records]}


@router.get("/source-registry/runs")
def source_registry_runs(limit: int = Query(default=20, ge=1, le=100), user: User = Depends(current_user), db: Session = Depends(get_db)):
    _creator_or_403(db, user)
    runs = list(db.scalars(select(ScoutSourceDiscoveryRun).order_by(ScoutSourceDiscoveryRun.started_at.desc()).limit(limit)).all())
    return {"runs": [{"id": run.id, "status": run.status, "providers": run.providers, "counters": run.counters, "errors": run.errors, "started_at": run.started_at.isoformat() if run.started_at else None, "completed_at": run.completed_at.isoformat() if run.completed_at else None} for run in runs]}


def _source_worker_view(db: Session, workspace_id: str) -> dict[str, object]:
    runtime = db.scalar(select(ServiceRuntime).where(
        ServiceRuntime.workspace_id == workspace_id,
        ServiceRuntime.service_key == "scout_sources",
    ))
    if runtime is None:
        runtime = db.scalar(select(ServiceRuntime).where(
            ServiceRuntime.service_key == "scout_sources",
        ).order_by(ServiceRuntime.updated_at.desc()))
    if runtime is None:
        return {"status": "NOT_STARTED", "active_adapter_keys": [], "last_success_at": None}
    return {
        "status": runtime.status,
        "active_adapter_keys": (runtime.stats_json or {}).get("active_adapter_keys", []),
        "last_success_at": runtime.last_success_at.isoformat() if runtime.last_success_at else None,
        "last_error": runtime.last_error,
    }


@router.get("/campaigns/{campaign_id}/source-matches")
def campaign_source_matches(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from .customer_product import _campaign

    organization, campaign = _campaign(db, user, campaign_id)
    from .customer_product import customer_role
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Source registry is available only to the Creator")
    snapshot = latest_snapshot(db)
    if snapshot is None:
        return {"campaign_id": campaign.id, "sources": [], "catalog_sources": 0, "working_sources": 0}
    rows = [source_entry_view(row) for row in db.scalars(select(ScoutSourceRegistryEntry).where(ScoutSourceRegistryEntry.snapshot_id == snapshot.id)).all()]
    matches = match_sources(rows, f"{campaign.name} {campaign.commercial_task} {campaign.geography}")
    return {"campaign_id": campaign.id, "sources": matches, "catalog_sources": len(rows), "working_sources": 0}


@router.get("/campaigns/{campaign_id}/latest-source-coverage")
def campaign_latest_source_coverage(campaign_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return observed source reads from the latest persisted cycle, never catalog estimates."""
    from fastapi import HTTPException
    from .customer_product import _campaign, _cycle_report_view, customer_role

    organization, campaign = _campaign(db, user, campaign_id)
    if customer_role(db, user, organization.workspace_id) != "CREATOR":
        raise HTTPException(status_code=403, detail="Source coverage is available only to the Creator")
    report = db.scalar(select(ProductCycleReport).where(
        ProductCycleReport.organization_id == organization.id,
        ProductCycleReport.campaign_id == campaign.id,
    ).order_by(ProductCycleReport.completed_at.desc()).limit(1))
    if report is None:
        return {"campaign_id": campaign.id, "cycle_number": None, "completed_at": None, "counts": None, "source_coverage": []}
    view = _cycle_report_view(db, report, campaign)
    return {
        "campaign_id": campaign.id,
        "cycle_number": view["cycle_number"],
        "completed_at": view["completed_at"],
        "counts": view["counts"],
        "source_coverage": view["source_coverage"],
    }
