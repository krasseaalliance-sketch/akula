from datetime import datetime
from types import SimpleNamespace

from app.customer_product import opportunity_view
from app.scout_reporting import (
    cycle_track_blocks,
    format_cycle_report,
    normalize_source_coverage,
    normalize_telegram_recipient,
)


def test_normalize_telegram_recipient_accepts_username_and_adds_at_sign():
    assert normalize_telegram_recipient("  Alexey_Mifanyuk ") == "@Alexey_Mifanyuk"


def test_cycle_report_hides_source_details_for_non_creator():
    payload = {
        "cycle_number": 1,
        "new": 2,
        "qualified": 1,
        "opportunities": [
            {"title": "Нужен сайт", "location": "Красноярск", "budget": "от 10000", "source_url": "https://t.me/example/1"}
        ],
    }

    creator = format_cycle_report(payload, role="CREATOR")
    pioneer = format_cycle_report(payload, role="PIONEER")

    assert "https://t.me/example/1" in creator
    assert "https://t.me/example/1" not in pioneer
    assert "Нужен сайт" in pioneer


def test_cycle_report_labels_unverified_zero_coverage_as_inconclusive():
    report = format_cycle_report({
        "cycle_number": 9,
        "source_summary": {"coverage_outcome": "INCONCLUSIVE", "read_sources": 0},
        "opportunities": [],
    }, role="CREATOR")
    assert "Охват: INCONCLUSIVE" in report
    assert "прочитано источников: 0" in report


def test_cycle_report_keeps_buyer_account_link_without_source_for_pioneer():
    payload = {
        "cycle_number": 2,
        "new": 1,
        "qualified": 1,
        "opportunities": [{
            "title": "Нужен сайт",
            "location": "Красноярск",
            "budget": "от 10000",
            "source_url": "https://t.me/public-group/42",
            "contact_url": "https://t.me/buyer_account",
        }],
    }

    report = format_cycle_report(payload, role="PIONEER")

    assert "https://t.me/buyer_account" in report
    assert "https://t.me/public-group/42" not in report


def test_cycle_track_blocks_keep_prospects_out_of_active_demand_counts():
    result = cycle_track_blocks(
        opportunities=[
            {"id": "legacy", "title": "Старый лид"},
            {"id": "verified", "track": "PROSPECT_SIGNAL", "evidence_json": {
                "signal": {"source_url": "https://news.test/post/1", "published_at": "2026-10-04T09:55:00+00:00"},
            }},
            {"id": "unverified", "track": "PROSPECT_SIGNAL", "evidence_json": {}},
        ],
        new_opportunities=[{"id": "verified", "track": "PROSPECT_SIGNAL", "evidence_json": {
            "signal": {"source_url": "https://news.test/post/1", "published_at": "2026-10-04T09:55:00+00:00"},
        }}],
    )

    assert result["active_demand"]["qualified_count"] == 1
    assert result["active_demand"]["new_count"] == 0
    assert result["prospects_with_signal"]["qualified_count"] == 1
    assert result["prospects_with_signal"]["new_count"] == 1
    assert result["prospect_needs_review_count"] == 1


def test_source_coverage_never_equates_http_success_with_message_reads():
    result = normalize_source_coverage([{"adapter": "forums", "sources": [
        {"url": "https://forum.test/", "status": "SUCCEEDED"},
        {"url": "https://forum.test/read", "status": "SUCCEEDED", "read_messages": 0, "new_messages": 0},
        {"url": "https://forum.test/new", "status": "SUCCEEDED", "read_messages": 10, "new_messages": 2},
        {"url": "https://forum.test/failed", "status": "FAILED", "read_messages": 0, "new_messages": 0, "error": "TimeoutError"},
    ]}])

    rows = {source["url"]: source for source in result[0]["sources"]}
    assert rows["https://forum.test/"]["read_status"] == "ACCESSIBLE"
    assert rows["https://forum.test/read"]["read_status"] == "READ"
    assert rows["https://forum.test/new"]["read_status"] == "READ_WITH_NEW_RECORDS"
    assert rows["https://forum.test/new"]["records_read"] == 10
    assert rows["https://forum.test/new"]["new_records"] == 2
    assert rows["https://forum.test/failed"]["read_status"] == "FAILED"


def test_source_coverage_distinguishes_verified_reads_empty_and_unreadable_states():
    rows = normalize_source_coverage([{"adapter": "fixture", "sources": [
        {"url": "https://fixture.test/read", "status": "SUCCEEDED", "read_messages": 4, "new_messages": 0},
        {"url": "https://fixture.test/empty", "status": "SUCCEEDED", "read_messages": 0, "new_messages": 0, "parse_verified": True},
        {"url": "https://fixture.test/parse", "status": "SUCCEEDED"},
        {"url": "https://fixture.test/timeout", "status": "TIMEOUT", "error": "TimeoutError"},
        {"url": "https://fixture.test/auth", "status": "FAILED", "error_code": "AUTH_REQUIRED"},
    ]}])[0]["sources"]
    by_url = {row["url"]: row for row in rows}
    assert by_url["https://fixture.test/read"]["coverage_status"] == "CONNECTED"
    assert by_url["https://fixture.test/empty"]["coverage_status"] == "EMPTY_VERIFIED"
    assert by_url["https://fixture.test/parse"]["coverage_status"] == "PARSE_EMPTY"
    assert by_url["https://fixture.test/timeout"]["coverage_status"] == "TIMEOUT"
    assert by_url["https://fixture.test/auth"]["coverage_status"] == "AUTH_REQUIRED"


def test_opportunity_view_exposes_stream_but_redacts_evidence_for_customer_roles():
    opportunity = SimpleNamespace(
        id="prospect-1", title="Example", summary="Summary", need="Automation",
        location="Russia", budget=None, appeared_at=datetime.fromisoformat("2026-10-04T00:00:00"),
        why_matches="Matches profile", status="NEW", contact_url=None,
        source_url="https://news.test/post/1", track="PROSPECT_SIGNAL",
        evidence_json={"signal": {"source_url": "https://news.test/post/1", "published_at": "2026-10-04T00:00:00+00:00"}},
        enrichment_json={"status": "UNAVAILABLE"},
    )

    customer = opportunity_view(opportunity, include_source=False)
    creator = opportunity_view(opportunity, include_source=True)

    assert customer["track"] == "PROSPECT_SIGNAL"
    assert "source_url" not in customer and "evidence" not in customer
    assert creator["source_url"] == "https://news.test/post/1"
    assert creator["evidence"]["signal"]["published_at"].startswith("2026-10-04")
