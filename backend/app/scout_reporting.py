from __future__ import annotations

import re
from typing import Any

_TELEGRAM_USERNAME = re.compile(r"^@?[A-Za-z0-9_]{5,32}$")


def cycle_track_blocks(
    *,
    opportunities: list[dict[str, Any]],
    new_opportunities: list[dict[str, Any]],
) -> dict[str, Any]:
    """Split legacy/active requests from prospects with attributable signal evidence."""
    active: list[dict[str, Any]] = []
    prospects: list[dict[str, Any]] = []
    needs_review = 0
    for item in opportunities:
        track = item.get("track", "ACTIVE_DEMAND")
        if track == "ACTIVE_DEMAND":
            active.append(item)
        elif track == "PROSPECT_SIGNAL":
            evidence = item.get("evidence_json") or {}
            signal = evidence.get("signal") if isinstance(evidence, dict) else None
            if isinstance(signal, dict) and signal.get("source_url") and signal.get("published_at"):
                prospects.append(item)
            else:
                needs_review += 1
        else:
            needs_review += 1

    def counts(items: list[dict[str, Any]], track: str) -> dict[str, Any]:
        ids = {item.get("id") for item in items if item.get("id")}
        new_count = sum(1 for item in new_opportunities if item.get("id") in ids) if ids else sum(
            1 for item in new_opportunities
            if item.get("track", "ACTIVE_DEMAND") == track
            and (track != "PROSPECT_SIGNAL" or (
                isinstance(item.get("evidence_json"), dict)
                and isinstance(item["evidence_json"].get("signal"), dict)
                and item["evidence_json"]["signal"].get("source_url")
                and item["evidence_json"]["signal"].get("published_at")
            ))
        )
        return {"qualified_count": len(items), "new_count": new_count, "opportunities": items}

    return {
        "active_demand": counts(active, "ACTIVE_DEMAND"),
        "prospects_with_signal": counts(prospects, "PROSPECT_SIGNAL"),
        "prospect_needs_review_count": needs_review,
    }


def normalize_source_coverage(source_coverage: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize observed adapter rows without treating page success as a message read."""
    normalized: list[dict[str, Any]] = []
    for coverage in source_coverage:
        item = dict(coverage)
        sources: list[dict[str, Any]] = []
        for source in item.get("sources") or []:
            row = dict(source)
            status = str(row.get("status") or "").upper()
            error_code = str(row.get("error_code") or "").upper()
            read_key = "records_read" if "records_read" in row else "read_messages" if "read_messages" in row else None
            new_key = "new_records" if "new_records" in row else "new_messages" if "new_messages" in row else None
            records_read = max(0, int(row.get(read_key) or 0)) if read_key else None
            new_records = max(0, int(row.get(new_key) or 0)) if new_key else 0
            error_text = str(row.get("error") or "").casefold()
            if status == "TIMEOUT" or "timeout" in error_text or error_code == "TIMEOUT":
                coverage_status = "TIMEOUT"
            elif status == "AUTH_REQUIRED" or error_code in {"AUTH_REQUIRED", "UNAUTHORIZED", "FORBIDDEN"}:
                coverage_status = "AUTH_REQUIRED"
            elif status in {"FAILED", "ERROR", "UNREADABLE"} or row.get("error") or error_code:
                coverage_status = "FETCH_ERROR"
            elif records_read is not None and records_read > 0:
                coverage_status = "CONNECTED"
            elif records_read == 0 and row.get("parse_verified") is True and status in {"SUCCEEDED", "ACCESSIBLE"}:
                coverage_status = "EMPTY_VERIFIED"
            else:
                coverage_status = "PARSE_EMPTY" if status in {"SUCCEEDED", "ACCESSIBLE"} else "UNCONFIGURED"

            if coverage_status in {"TIMEOUT", "AUTH_REQUIRED", "FETCH_ERROR"}:
                read_status = "FAILED"
            elif records_read is not None:
                read_status = "READ_WITH_NEW_RECORDS" if new_records else "READ"
            elif status in {"SUCCEEDED", "ACCESSIBLE"}:
                read_status = "ACCESSIBLE"
            else:
                read_status = "CONFIGURED"
            row["read_status"] = read_status
            row["coverage_status"] = coverage_status
            if records_read is not None:
                row["records_read"] = records_read
                row["new_records"] = min(records_read, new_records)
            sources.append(row)
        item["sources"] = sources
        normalized.append(item)
    return normalized

PIONEER_WELCOME_TEMPLATE = """Привет, {name}! Меня зовут скаут Натти Бампо! Ты являешься тестировщиком и пионером поисковой систему по обнаружению горячих лидов. Не потенциальных клиентов, а готовых покупателей. Тебе доступно проведение одной кампании. После завершения первого цикла кампании начинаются 3 бесплатных дня работы, за которые ты должен сделать вывод, нравится тебе система или нет. Затем стоимость настройки и ещё 14 дней работы — 12 500 ₽, далее 20 000 ₽ в месяц. Стоимость для пионера вдвое меньше, чем для клиента. Если оплата не поступит, кампания и кабинет закрываются. Через год работы пионер автоматически превращается в клиента. Действует система скидок и лояльности, которую всегда можно обсудить. Количество пионеров ограничено 10 человеками, выбранными системой. Отчёты будут приходить в этот Telegram после каждого цикла, примерно каждые 15 минут"""


CAMPAIGN_APPROVAL_TEMPLATE = """Новая кампания Пионера на проверку

Кампания: {name}
Задача: {task}
География: {geography}
Минимальный бюджет: {minimum_value}

Ответьте одним словом:
Да — запустить кампанию
Нет — оставить кампанию остановленной

Код кампании: {campaign_id}"""


def pioneer_welcome_text(name: str) -> str:
    return PIONEER_WELCOME_TEMPLATE.format(name=name.strip())


def campaign_approval_text(*, campaign_id: str, name: str, task: str, geography: str, minimum_value: Any) -> str:
    return CAMPAIGN_APPROVAL_TEMPLATE.format(
        campaign_id=campaign_id,
        name=name.strip(),
        task=task.strip(),
        geography=geography.strip(),
        minimum_value=minimum_value if minimum_value is not None else "не указан",
    )


def normalize_telegram_recipient(value: str) -> str:
    """Return a canonical Telegram username without accepting a chat id."""
    candidate = value.strip()
    if not _TELEGRAM_USERNAME.fullmatch(candidate):
        raise ValueError("INVALID_TELEGRAM_RECIPIENT")
    return f"@{candidate.lstrip('@')}"


def format_cycle_report(payload: dict[str, Any], *, role: str) -> str:
    """Format the same cycle facts with source details only for the Creator."""
    lines = [
        f"Scout · цикл {payload.get('cycle_number', '—')}",
        f"Новых возможностей: {int(payload.get('new', 0))}",
        f"Подходят профилю: {int(payload.get('qualified', 0))}",
    ]
    source_summary = payload.get("source_summary") or {}
    coverage_outcome = source_summary.get("coverage_outcome")
    if coverage_outcome:
        lines.append(
            f"Охват: {coverage_outcome} · прочитано источников: {int(source_summary.get('read_sources', 0))}"
        )
    stats = payload.get("pipeline_stats") or {}
    if stats:
        lines.append(
            "signals captured: "
            f"{int(stats.get('signals_seen', 0))} | qualified: {int(stats.get('qualified_hot_demand', 0))} "
            f"| rejected: {int(stats.get('rejected', 0))} "
            f"| duplicates: {int(stats.get('duplicates', 0))} | needs review: {int(stats.get('needs_review', 0))}"
        )
        breakdown = stats.get("rejected_breakdown") or {}
        if breakdown:
            lines.append("rejection reasons: " + ", ".join(f"{key}={value}" for key, value in sorted(breakdown.items())))
    tracks = payload.get("track_blocks") or {}
    if tracks:
        active = tracks.get("active_demand") or {}
        prospects = tracks.get("prospects_with_signal") or {}
        lines.append(
            f"Активный спрос: новых {int(active.get('new_count', 0))} / подтверждено {int(active.get('qualified_count', 0))}"
        )
        lines.append(
            f"Перспективные клиенты с сигналом: новых {int(prospects.get('new_count', 0))} / подтверждено {int(prospects.get('qualified_count', 0))}"
        )
        if tracks.get("prospect_needs_review_count"):
            lines.append(f"Prospect без проверенного сигнала: на проверке {int(tracks['prospect_needs_review_count'])}")
    for opportunity in payload.get("opportunities", [])[:20]:
        title = str(opportunity.get("title") or "Без названия")
        location = str(opportunity.get("location") or "локация не указана")
        budget = str(opportunity.get("budget") or "бюджет уточняется")
        lines.append(f"• {title} · {location} · {budget}")
        if opportunity.get("contact_url"):
            lines.append(f"  Контакт: {opportunity['contact_url']}")
        if role == "CREATOR" and opportunity.get("source_url"):
            lines.append(f"  Источник: {opportunity['source_url']}")
    radar_candidates = payload.get("radar_candidates") or []
    if role == "CREATOR" and radar_candidates:
        lines.append("")
        lines.append(f"Радарные кандидаты: {len(radar_candidates)}")
        for candidate in radar_candidates[:20]:
            title = str(candidate.get("title") or "Без названия")
            lines.append(f"• {title}")
            if candidate.get("source_url"):
                lines.append(f"  Источник: {candidate['source_url']}")
    return "\n".join(lines)


def format_prelaunch_lead_report(payload: dict[str, Any], *, role: str) -> str:
    """Format qualified leads found while a campaign is still being prepared."""
    lines = [
        "Scout · лиды до запуска",
        f"Новых подходящих лидов: {int(payload.get('new', 0))}",
    ]
    for opportunity in payload.get("opportunities", [])[:20]:
        title = str(opportunity.get("title") or "Без названия")
        location = str(opportunity.get("location") or "локация не указана")
        budget = str(opportunity.get("budget") or "бюджет уточняется")
        lines.append(f"• {title} · {location} · {budget}")
        if opportunity.get("contact_url"):
            lines.append(f"  Контакт: {opportunity['contact_url']}")
        if role == "CREATOR" and opportunity.get("source_url"):
            lines.append(f"  Источник: {opportunity['source_url']}")
    return "\n".join(lines)
