"""Management economics from auditable financial facts and the confirmed timesheet."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from collections.abc import Iterable
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api import current_user
from .constructive_settlements import _scope
from .db import get_db
from .models import (
    ConstructiveEmployee,
    ConstructiveEmployeePayment,
    ConstructiveEmployeeRateHistory,
    ConstructiveObject,
    ConstructiveObjectFinanceEntry,
    ConstructiveWorkHourEntry,
    User,
)

router = APIRouter(prefix="/api/constructive/economics", tags=["constructive-economics"])
CENT = Decimal("0.01")
ENTRY_TYPES = {"CONTRACT", "BILLED", "RECEIPT", "EXPENSE", "OBLIGATION"}
EXPENSE_CATEGORIES = {
    "MATERIALS", "TOOL", "EQUIPMENT", "SUBCONTRACT", "TRANSPORT", "RENT", "OTHER", "ADMIN_PAYROLL",
}
SOURCES = {"manual", "import", "chat", "cash", "bank", "legacy", "other"}


def _money(value: Decimal | None) -> str | None:
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f") if value is not None else None


def _in_period(value: date, start: date | None, end: date | None) -> bool:
    return (start is None or value >= start) and (end is None or value <= end)


def _rate_date(value: date | datetime | None) -> date | None:
    return value.date() if isinstance(value, datetime) else value


def build_economics_summary(
    objects: list[Any],
    work_entries: list[Any],
    rates: list[Any],
    records: Iterable[Any],
    period_start: date | None,
    period_end: date | None,
    category: str | None = None,
    employee_payments: list[Any] | None = None,
    *,
    include_record_details: bool = True,
) -> dict[str, Any]:
    """Aggregate only explicit facts; `None` means no source fact exists, not zero."""
    by_employee: dict[str, list[Any]] = {}
    for rate in rates:
        by_employee.setdefault(rate.employee_id, []).append(rate)
    for history in by_employee.values():
        history.sort(key=lambda rate: _rate_date(rate.valid_from) or date.min, reverse=True)
    object_ids = {item.id for item in objects}
    labor_hours: dict[str, Decimal] = {}
    people: dict[str, set[str]] = {}
    labor_cost: dict[str, Decimal] = {}
    labor_seen: set[str] = set()
    missing_rates: dict[str, int] = {}
    for row in work_entries:
        if row.status != "RECORDED" or row.object_id not in object_ids or row.hours is None:
            continue
        if not _in_period(row.work_date, period_start, period_end):
            continue
        object_id = row.object_id
        labor_seen.add(object_id)
        hours = Decimal(str(row.hours))
        labor_hours[object_id] = labor_hours.get(object_id, Decimal("0")) + hours
        if row.employee_id:
            people.setdefault(object_id, set()).add(row.employee_id)
        work_day = row.work_date
        effective = next((rate for rate in by_employee.get(row.employee_id or "", [])
            if (_rate_date(rate.valid_from) is None or _rate_date(rate.valid_from) <= work_day)
            and (_rate_date(rate.valid_to) is None or _rate_date(rate.valid_to) >= work_day)), None)
        if effective is None:
            missing_rates[object_id] = missing_rates.get(object_id, 0) + 1
        else:
            labor_cost[object_id] = labor_cost.get(object_id, Decimal("0")) + hours * Decimal(str(effective.amount))

    finance: dict[str | None, dict[str, Any]] = {}
    review_entries = []
    for record in records:
        if record.status == "NEEDS_REVIEW" and _in_period(record.occurred_on, period_start, period_end):
            if include_record_details:
                review_entries.append(_entry_json(record))
            continue
        if record.status != "ACTIVE" or not _in_period(record.occurred_on, period_start, period_end):
            continue
        target = finance.setdefault(record.object_id, {"rows": [], "sums": {}})
        if include_record_details:
            target["rows"].append(record)
        amount = Decimal(record.amount)
        target["sums"][record.entry_type] = target["sums"].get(record.entry_type, Decimal("0")) + amount
        if record.entry_type == "EXPENSE" and (category is None or record.category == category):
            target["expenses"] = target.get("expenses", Decimal("0")) + amount

    employee_paid_by_object: dict[str | None, Decimal] = {}
    for payment in employee_payments or []:
        if payment.status != "ACTIVE" or not _in_period(payment.paid_on, period_start, period_end):
            continue
        employee_paid_by_object[payment.object_id] = employee_paid_by_object.get(payment.object_id, Decimal("0")) + Decimal(payment.amount)

    def amount_for(entry: dict[str, Any], kind: str) -> Decimal | None:
        return entry.get("sums", {}).get(kind)

    def expenses_for(entry: dict[str, Any]) -> Decimal | None:
        return entry.get("expenses")

    result_objects = []
    for work_object in objects:
        oid = work_object.id
        facts = finance.get(oid, {})
        sums = facts.get("sums", {})
        receipts = amount_for(facts, "RECEIPT")
        claims = amount_for(facts, "BILLED")
        wage = labor_cost.get(oid) if oid in labor_seen else None
        other_cost = expenses_for(facts)
        expense_total = wage + other_cost if wage is not None and other_cost is not None and not missing_rates.get(oid) else None
        registered_result = receipts - expense_total if receipts is not None and expense_total is not None else None
        obligation = amount_for(facts, "OBLIGATION")
        result_objects.append({
            "id": oid, "name": work_object.name, "address": work_object.address, "status": work_object.status,
            "contract_value": _money(amount_for(facts, "CONTRACT")), "billed": _money(claims),
            "receipts": _money(receipts), "receivable": _money(max(claims - receipts, Decimal("0"))) if claims is not None and receipts is not None else None,
            "hours": _money(labor_hours[oid]) if oid in labor_seen else None,
            "labor_cost": _money(wage), "employee_count": len(people.get(oid, set())),
            "employee_payments": _money(employee_paid_by_object[oid]) if oid in employee_paid_by_object else None,
            "missing_rate_rows": missing_rates.get(oid, 0), "other_expenses": _money(other_cost),
            "total_expenses": _money(expense_total), "obligations": _money(obligation),
            "payable": _money(obligation) if obligation is not None else None,
            "registered_result": _money(registered_result),
            "finance_entries": [_entry_json(row) for row in facts.get("rows", [])],
            "completeness": {
                "labor": "PARTIAL" if missing_rates.get(oid) else ("AVAILABLE" if oid in labor_seen else "NO_DATA"),
                "contract": "AVAILABLE" if "CONTRACT" in sums else "NO_DATA",
                "receipts": "AVAILABLE" if "RECEIPT" in sums else "NO_DATA",
                "other_expenses": "AVAILABLE" if "EXPENSE" in sums else "NO_DATA",
                "obligations": "AVAILABLE" if "OBLIGATION" in sums else "NO_DATA",
            },
        })

    overhead = finance.get(None, {})
    expenses_exist = any(expenses_for(entry) is not None for entry in finance.values())
    company_expense = sum((expenses_for(entry) or Decimal("0") for entry in finance.values()), Decimal("0"))
    company_receipts = sum((Decimal(item["receipts"]) for item in result_objects if item["receipts"] is not None), Decimal("0"))
    company_labor = sum((Decimal(item["labor_cost"]) for item in result_objects if item["labor_cost"] is not None), Decimal("0"))
    all_receipts_known = all(item["receipts"] is not None for item in result_objects)
    labor_complete = all(item["labor_cost"] is not None and item["missing_rate_rows"] == 0 for item in result_objects if item["status"] == "ACTIVE")
    company_data = {
        "receipts": _money(company_receipts) if all_receipts_known else None,
        "labor_cost": _money(company_labor) if labor_complete else None,
        "other_expenses": _money(company_expense) if expenses_exist else None,
        "overhead_expenses": _money(expenses_for(overhead)) if expenses_for(overhead) is not None else None,
        "employee_payments": _money(sum(employee_paid_by_object.values(), Decimal("0"))) if employee_paid_by_object else None,
        "unallocated_employee_payments": _money(employee_paid_by_object[None]) if None in employee_paid_by_object else None,
        "registered_result": _money(company_receipts - company_labor - company_expense) if all_receipts_known and labor_complete and expenses_exist else None,
        "scope_note": "Результат по зарегистрированным данным; полнота прочих расходов и поступлений зависит от внесённых источников.",
    }
    return {"period_start": period_start.isoformat() if period_start else None,
            "period_end": period_end.isoformat() if period_end else None,
            "company": company_data, "objects": result_objects, "review_entries": review_entries,
            "expense_categories": sorted(EXPENSE_CATEGORIES)}


def _entry_json(row: ConstructiveObjectFinanceEntry) -> dict[str, Any]:
    return {"id": row.id, "object_id": row.object_id, "entry_type": row.entry_type,
        "category": row.category, "occurred_on": row.occurred_on.isoformat(),
        "amount": _money(Decimal(row.amount)), "counterparty": getattr(row, "counterparty", None),
        "description": getattr(row, "description", ""), "source": getattr(row, "source", "other"),
        "source_reference": getattr(row, "source_reference", None), "source_message_id": getattr(row, "source_message_id", None),
        "status": row.status}


class FinanceEntryCreate(BaseModel):
    organization_id: str
    object_id: str | None = None
    entry_type: Literal["CONTRACT", "BILLED", "RECEIPT", "EXPENSE", "OBLIGATION"]
    category: str | None = Field(default=None, max_length=40)
    occurred_on: date
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    counterparty: str | None = Field(default=None, max_length=240)
    description: str = Field(min_length=1, max_length=2000)
    source: str = Field(min_length=1, max_length=24)
    source_reference: str | None = Field(default=None, max_length=500)
    source_message_id: str | None = Field(default=None, max_length=200)


@router.get("")
def get_economics(
    organization_id: str,
    period_start: date | None = None,
    period_end: date | None = None,
    object_id: str | None = None,
    category: str | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    space, _ = _scope(db, user, organization_id)
    if period_start and period_end and period_start > period_end:
        raise HTTPException(status_code=422, detail="Начало периода позже окончания")
    objects = list(db.scalars(select(ConstructiveObject).where(
        ConstructiveObject.space_id == space.id,
        *([ConstructiveObject.id == object_id] if object_id else []),
    ).order_by(ConstructiveObject.name)).all())
    entries = list(db.scalars(select(ConstructiveWorkHourEntry).where(
        ConstructiveWorkHourEntry.space_id == space.id,
        ConstructiveWorkHourEntry.status == "RECORDED",
        *([ConstructiveWorkHourEntry.work_date >= period_start] if period_start else []),
        *([ConstructiveWorkHourEntry.work_date <= period_end] if period_end else []),
    )).all())
    rates = list(db.scalars(select(ConstructiveEmployeeRateHistory).where(
        ConstructiveEmployeeRateHistory.space_id == space.id,
    )).all())
    records_query = select(ConstructiveObjectFinanceEntry).where(
        ConstructiveObjectFinanceEntry.space_id == space.id,
        ConstructiveObjectFinanceEntry.status.in_(("ACTIVE", "NEEDS_REVIEW")),
        *([ConstructiveObjectFinanceEntry.occurred_on >= period_start] if period_start else []),
        *([ConstructiveObjectFinanceEntry.occurred_on <= period_end] if period_end else []),
    )
    if object_id:
        records_query = records_query.where(ConstructiveObjectFinanceEntry.object_id == object_id)
    ordered_records = records_query.order_by(
        ConstructiveObjectFinanceEntry.occurred_on.desc(), ConstructiveObjectFinanceEntry.id
    )
    paginated = limit is not None or offset != 0
    payment_query = select(ConstructiveEmployeePayment).where(
        ConstructiveEmployeePayment.space_id == space.id,
        ConstructiveEmployeePayment.status == "ACTIVE",
        *([ConstructiveEmployeePayment.paid_on >= period_start] if period_start else []),
        *([ConstructiveEmployeePayment.paid_on <= period_end] if period_end else []),
    )
    if object_id:
        payment_query = payment_query.where(ConstructiveEmployeePayment.object_id == object_id)
    payments = list(db.scalars(payment_query).all())
    records = db.scalars(ordered_records.execution_options(yield_per=200) if paginated else ordered_records)
    payload = build_economics_summary(
        objects, entries, rates, records, period_start, period_end, category, payments,
        include_record_details=not paginated,
    )
    if paginated:
        page_query = ordered_records.where(
            (ConstructiveObjectFinanceEntry.status == "NEEDS_REVIEW")
            | (ConstructiveObjectFinanceEntry.object_id.in_([item.id for item in objects]))
        )
        if category:
            page_query = page_query.where(
                (ConstructiveObjectFinanceEntry.entry_type != "EXPENSE")
                | (ConstructiveObjectFinanceEntry.category == category)
                | (ConstructiveObjectFinanceEntry.status == "NEEDS_REVIEW")
            )
        page = db.scalars(page_query.offset(max(0, offset)).limit(min(max(limit if limit is not None else 200, 1), 200)))
        entries_by_object = {item["id"]: item["finance_entries"] for item in payload["objects"]}
        for row in page:
            if row.status == "NEEDS_REVIEW":
                payload["review_entries"].append(_entry_json(row))
            elif row.object_id in entries_by_object:
                entries_by_object[row.object_id].append(_entry_json(row))
    elif category:
        for item in payload["objects"]:
            item["finance_entries"] = [row for row in item["finance_entries"] if row["category"] == category or row["entry_type"] != "EXPENSE"]
    return payload


@router.post("/entries", status_code=201)
def create_finance_entry(
    payload: FinanceEntryCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    space, _ = _scope(db, user, payload.organization_id)
    if payload.source not in SOURCES:
        raise HTTPException(status_code=422, detail="Неизвестный источник записи")
    if payload.category is not None and payload.category not in EXPENSE_CATEGORIES:
        raise HTTPException(status_code=422, detail="Неизвестная статья расхода")
    if payload.entry_type == "EXPENSE" and payload.category is None:
        raise HTTPException(status_code=422, detail="Для расхода укажите статью")
    if payload.entry_type != "EXPENSE" and payload.category is not None:
        raise HTTPException(status_code=422, detail="Категория применяется только к расходам")
    if payload.object_id and db.scalar(select(ConstructiveObject.id).where(
        ConstructiveObject.id == payload.object_id, ConstructiveObject.space_id == space.id
    )) is None:
        raise HTTPException(status_code=422, detail="Объект не принадлежит этому рабочему пространству")
    if payload.entry_type == "CONTRACT" and payload.object_id is None:
        raise HTTPException(status_code=422, detail="Договорная стоимость должна быть привязана к объекту")
    row = ConstructiveObjectFinanceEntry(
        space_id=space.id, object_id=payload.object_id, entry_type=payload.entry_type,
        category=payload.category, occurred_on=payload.occurred_on, amount=payload.amount,
        counterparty=payload.counterparty, description=payload.description.strip(),
        source=payload.source, source_reference=payload.source_reference,
        source_message_id=payload.source_message_id,
        status="NEEDS_REVIEW" if payload.entry_type in {"BILLED", "RECEIPT"} and payload.object_id is None else "ACTIVE",
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _entry_json(row)
