"""Versioned Scout source catalog import and campaign matching helpers."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ScoutSourceRecord, ScoutSourceRegistryEntry, ScoutSourceRegistrySnapshot
from .scout_source_dedupe import canonicalize_source_url

FIELD_MAP = {
    "ID": "registry_id",
    "Источник": "name",
    "Страна / рынок": "market",
    "Регион": "region",
    "Тип источника": "source_type",
    "Доступ": "access",
    "Правовой статус": "legal_status",
    "Приоритет": "priority",
    "URL": "url",
    "Класс": "source_class",
    "Статус проверки": "verification_status",
    "Дата": "verified_on",
    "Комментарий": "comment",
    "Уровень источника": "source_level",
    "Город / территория": "territory",
    "Район / ЖК": "district",
    "Язык": "language",
    "Сигнал спроса": "demand_signal",
    "Способ подключения": "connection_method",
    "Релевантные пионеры": "relevant_pioneers",
    "Disposition": "disposition",
    "URL проверки": "verification_url",
}

GENERIC_PIONEERS = {"по кампании", "все пионеры", "региональные пионеры", "локальные кампании", "по всем кампаниям"}


def _text(value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _split_pioneers(value: Any) -> list[str]:
    if value is None:
        return []
    return [part.strip() for part in re.split(r"[,;\n]+", str(value)) if part.strip()]


def normalize_registry_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    seen: set[int] = set()
    for raw in rows:
        item: dict[str, Any] = {}
        for source_field, target_field in FIELD_MAP.items():
            value = raw.get(source_field)
            item[target_field] = _split_pioneers(value) if target_field == "relevant_pioneers" else _text(value)
        if item["registry_id"] is None or item["name"] is None:
            continue
        item["registry_id"] = int(float(item["registry_id"]))
        if item["registry_id"] in seen:
            continue
        seen.add(item["registry_id"])
        item["raw_row"] = {key: value for key, value in raw.items() if value is not None}
        item["readiness"] = "CATALOG_ONLY"
        item["access_tier"] = _access_tier(item)
        normalized.append(item)
    return sorted(normalized, key=lambda item: item["registry_id"])


def _access_tier(item: dict[str, Any]) -> str:
    access = " ".join(str(item.get(key) or "") for key in ("access", "connection_method")).casefold()
    disposition = str(item.get("disposition") or "").casefold()
    if "api" in access or "open data" in access or "публичный api" in disposition:
        return "PUBLIC_OR_API_REVIEW"
    if "партнёр" in disposition or "партнер" in disposition:
        return "PARTNER_ONLY"
    if any(token in access or token in disposition for token in ("account", "аккаунт", "разреш", "permission", "договор", "contract", "oauth")):
        return "PERMISSION_REQUIRED"
    return "PUBLIC_REVIEW"


def build_registry_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def count(field: str) -> dict[str, int]:
        return dict(sorted(Counter(str(row.get(field) or "Не указано") for row in rows).items(), key=lambda pair: (-pair[1], pair[0])))

    return {
        "catalog_sources": len(rows),
        "working_sources": 0,
        "by_market": count("market"),
        "by_region": count("region"),
        "by_priority": count("priority"),
        "by_disposition": count("disposition"),
        "by_access_tier": count("access_tier"),
        "by_verification": count("verification_status"),
    }


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-zа-яё0-9]+", value.casefold()))


def _match_tokens(campaign_text: str, row_text: str) -> list[str]:
    query = _tokens(campaign_text)
    candidate = _tokens(row_text)
    matched: list[str] = []
    for token in sorted(query, key=lambda value: (-len(value), value)):
        if len(token) < 2:
            continue
        if token in candidate or any(len(token) >= 4 and (token.startswith(other[:6]) or other.startswith(token[:6])) for other in candidate if len(other) >= 4):
            matched.append(token)
    aliases = {
        "it": {"it", "разработ", "програм", "бот", "crm", "api", "devops", "digital"},
        "строительство": {"строит", "ремонт", "монтаж", "подряд", "строй"},
        "маркетинг": {"маркет", "реклам", "smm", "продвиж"},
        "логистика": {"логист", "перевоз", "транспорт", "достав"},
    }
    for label, words in aliases.items():
        if any(token == word or (len(word) >= 4 and token.startswith(word[:6])) for token in query for word in words) and any(token == word or (len(word) >= 4 and token.startswith(word[:6])) for token in candidate for word in words):
            matched.append(label)
    return list(dict.fromkeys(matched))


def match_sources(rows: list[dict[str, Any]], campaign_text: str, *, limit: int = 30) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    for row in rows:
        non_generic_pioneers = [item for item in row.get("relevant_pioneers", []) if item.casefold() not in GENERIC_PIONEERS]
        candidate_text = " ".join(str(row.get(key) or "") for key in ("name", "market", "region", "source_type", "source_class", "comment", "demand_signal", "language"))
        candidate_text += " " + " ".join(non_generic_pioneers)
        reasons = _match_tokens(campaign_text, candidate_text)
        if reasons:
            matches.append({**row, "match_reasons": reasons, "readiness": "CATALOG_ONLY"})
    return sorted(matches, key=lambda item: (-len(item["match_reasons"]), item["registry_id"]))[:limit]


def load_registry_rows_from_xlsx(path: str | Path) -> tuple[list[dict[str, Any]], str | None]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True, read_only=False)
    sheet = workbook["Реестр"]
    headers = [cell.value for cell in sheet[4]]
    rows = [dict(zip(headers, (cell.value for cell in row))) for row in sheet.iter_rows(min_row=5) if row[0].value is not None]
    return rows, _text(sheet[1][0].value)


def import_registry(db: Session, path: str | Path, *, version: str = "scout_sources_registry_2026-09-11_v42") -> ScoutSourceRegistrySnapshot:
    source_path = Path(path)
    raw_rows, title = load_registry_rows_from_xlsx(source_path)
    rows = normalize_registry_rows(raw_rows)
    source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    existing = db.scalar(select(ScoutSourceRegistrySnapshot).where(ScoutSourceRegistrySnapshot.source_hash == source_hash))
    if existing is not None:
        sync_registry_rows_to_operational_sources(db, rows, existing.id)
        db.commit()
        return existing
    snapshot = ScoutSourceRegistrySnapshot(version=version, filename=source_path.name, source_hash=source_hash, snapshot_date="2026-09-11", source_count=len(rows), summary={**build_registry_summary(rows), "title": title})
    db.add(snapshot)
    db.flush()
    for item in rows:
        values = {key: item.get(key) for key in FIELD_MAP.values() if key in item}
        values.update({"registry_id": item["registry_id"], "snapshot_id": snapshot.id, "raw_row": item["raw_row"]})
        entry = db.get(ScoutSourceRegistryEntry, item["registry_id"])
        if entry is None:
            db.add(ScoutSourceRegistryEntry(**values))
        else:
            for key, value in values.items():
                setattr(entry, key, value)
    db.commit()
    sync_registry_rows_to_operational_sources(db, rows, snapshot.id)
    db.commit()
    return snapshot


def source_entry_view(entry: ScoutSourceRegistryEntry) -> dict[str, Any]:
    values = {key: getattr(entry, key) for key in FIELD_MAP.values() if hasattr(entry, key)}
    values.update({"readiness": "CATALOG_ONLY", "access_tier": _access_tier(values)})
    return values


def latest_snapshot(db: Session) -> ScoutSourceRegistrySnapshot | None:
    return db.scalar(select(ScoutSourceRegistrySnapshot).order_by(ScoutSourceRegistrySnapshot.created_at.desc()))


def _platform_and_kind(item: dict[str, Any]) -> tuple[str, str]:
    text = " ".join(str(item.get(key) or "") for key in ("name", "source_type", "access", "source_level", "url")).casefold()
    platform = next((value for needle, value in (("telegram", "TELEGRAM"), ("t.me/", "TELEGRAM"), ("vk", "VK"), ("facebook", "FACEBOOK"), ("reddit", "REDDIT"), ("instagram", "INSTAGRAM"), ("youtube", "YOUTUBE")) if needle in text), "WEB")
    kind = next((value for needle, value in (("api", "API_CONNECTOR"), ("канал", "CHANNEL"), ("channel", "CHANNEL"), ("групп", "GROUP"), ("group", "GROUP"), ("сообществ", "GROUP"), ("community", "GROUP"), ("чат", "GROUP"), ("chat", "GROUP"), ("форум", "FORUM"), ("forum", "FORUM"), ("доск", "BOARD"), ("board", "BOARD"), ("агрегатор", "AGGREGATOR"), ("aggregator", "AGGREGATOR"))), "PAGE")
    return platform, kind


def sync_registry_rows_to_operational_sources(db: Session, rows: list[dict[str, Any]], snapshot_id: str) -> dict[str, int]:
    """Mirror named catalog rows into the operational layer without mutating the snapshot."""
    created = updated = 0
    for item in rows:
        url = canonicalize_source_url(str(item.get("url") or ""))
        if not url:
            continue
        platform, kind = _platform_and_kind(item)
        existing = db.scalar(select(ScoutSourceRecord).where(ScoutSourceRecord.platform == platform, ScoutSourceRecord.object_kind == kind, ScoutSourceRecord.canonical_url == url))
        verification = str(item.get("verification_status") or "").casefold()
        access = " ".join(str(item.get(key) or "") for key in ("access", "connection_method", "legal_status", "disposition")).casefold()
        requires_permission = any(token in access for token in ("permission", "account", "contract", "oauth", "разреш", "аккаунт", "договор"))
        confirmed = bool(verification) and not any(token in verification for token in ("unverified", "not verified", "unknown", "не провер", "не подтверж"))
        status = "MANUALLY_CONFIRMED" if confirmed else ("PERMISSION_REQUIRED" if requires_permission else "UNVERIFIED")
        values = {"platform": platform, "object_kind": kind, "canonical_url": url, "title": str(item.get("name") or url)[:300], "registry_entry_id": int(item["registry_id"]), "market": str(item.get("market") or "")[:160] or None, "region": str(item.get("region") or "")[:200] or None, "territory": str(item.get("territory") or "")[:200] or None, "language": str(item.get("language") or "")[:200] or None, "category": str(item.get("source_type") or "")[:160] or None, "status": status, "access_status": "PERMISSION_REQUIRED" if requires_permission else "PUBLIC_REVIEW", "requires_permission": requires_permission, "activity_status": "UNKNOWN", "evidence": item.get("comment") or item.get("verification_status"), "evidence_url": item.get("verification_url") or item.get("url"), "metadata_json": {"snapshot_id": snapshot_id, "raw_row": item.get("raw_row", {})}}
        if existing is None:
            db.add(ScoutSourceRecord(**values))
            created += 1
        else:
            for key, value in values.items():
                setattr(existing, key, value)
            updated += 1
    db.flush()
    return {"created": created, "updated": updated, "duplicates": 0}
