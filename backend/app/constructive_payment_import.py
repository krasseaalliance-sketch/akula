"""Dry-run validation and guarded import of confirmed historical payouts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class PaymentImportPlan:
    rows: list[dict[str, Any]]
    records_found: int
    review: int
    skipped: int
    duplicates: int
    invalid: int
    total_amount: Decimal


@dataclass(frozen=True)
class PaymentReviewPlan:
    rows: list[dict[str, Any]]
    records_found: int


def validate_review_decision(decision: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a human review result without guessing missing payment facts."""
    action = str(decision.get("action") or "").upper()
    if action == "EXCLUDE":
        reason = str(decision.get("reason") or "").strip()
        if len(reason) < 3:
            raise ValueError("Exclusion requires an audit reason")
        return {"action": action, "reason": reason[:500]}
    if action != "IMPORT":
        raise ValueError("Review action must be IMPORT or EXCLUDE")
    employee_id = str(decision.get("employee_id") or "").strip()
    if not employee_id:
        raise ValueError("An existing employee must be selected")
    try:
        paid_on = date.fromisoformat(str(decision.get("paid_on") or ""))
        amount = Decimal(str(decision.get("amount") or ""))
    except (ValueError, InvalidOperation) as exc:
        raise ValueError("A valid payment date and amount are required") from exc
    if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal("0.01")):
        raise ValueError("Payment amount must be positive with at most two decimals")
    method = str(decision.get("payment_method") or "unknown")
    if method not in {"cash", "bank", "card", "other", "unknown"}:
        raise ValueError("Unknown payment method")
    return {"action": action, "employee_id": employee_id, "paid_on": paid_on,
            "amount": amount.quantize(Decimal("0.01")),
            "object_id": str(decision.get("object_id") or "").strip() or None,
            "payment_method": method,
            "reason": str(decision.get("reason") or "").strip()[:500] or None}


def prepare_payment_import(rows: Iterable[Mapping[str, Any]]) -> PaymentImportPlan:
    """Select only READY facts; all other preview decisions remain untouched."""
    importable: list[dict[str, Any]] = []
    review = skipped = duplicates = invalid = 0
    total = Decimal("0.00")
    materialized = [dict(row) for row in rows]

    for row in materialized:
        status = str(row.get("status") or "").upper()
        if status == "NEEDS_REVIEW":
            review += 1
            continue
        if status == "DUPLICATE":
            duplicates += 1
            skipped += 1
            continue
        if status == "INVALID":
            invalid += 1
            skipped += 1
            continue
        if status != "READY":
            raise ValueError(f"Unknown payment preview status: {status or '(empty)'}")

        try:
            paid_on = date.fromisoformat(str(row.get("date") or ""))
            amount = Decimal(str(row.get("amount") or ""))
        except (ValueError, InvalidOperation) as exc:
            raise ValueError("READY payment row must have an ISO date and decimal amount") from exc
        if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal("0.01")):
            raise ValueError("READY payment amount must be positive and have at most two decimal places")
        if not str(row.get("employee_match") or "").strip():
            raise ValueError("READY payment row must resolve to an existing employee")
        row["date"] = paid_on.isoformat()
        row["amount"] = format(amount, ".2f")
        importable.append(row)
        total += amount

    return PaymentImportPlan(
        rows=importable,
        records_found=len(materialized),
        review=review,
        skipped=skipped,
        duplicates=duplicates,
        invalid=invalid,
        total_amount=total.quantize(Decimal("0.01")),
    )


def prepare_payment_review_import(rows: Iterable[Mapping[str, Any]]) -> PaymentReviewPlan:
    """Keep unresolved or invalid candidates for an explicit creator decision."""
    materialized = [dict(row) for row in rows]
    review_rows = [
        row for row in materialized
        if str(row.get("status") or "").upper() in {"NEEDS_REVIEW", "INVALID"}
    ]
    return PaymentReviewPlan(rows=review_rows, records_found=len(materialized))
