"""Auditable employee payments and Decimal-based timesheet settlement views."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .api import current_user
from .db import get_db
from .constructive_payment_import import validate_review_decision
from .models import (
    ConstructiveEmployee,
    ConstructiveEmployeePayment,
    ConstructiveEmployeePaymentImportBatch,
    ConstructiveEmployeePaymentImportReview,
    ConstructiveEmployeeRateHistory,
    ConstructiveObject,
    ConstructiveOrganization,
    ConstructiveSpace,
    ConstructiveSpaceMember,
    ConstructiveWorkHourEntry,
    User,
    Workspace,
)
from .services import audit


router = APIRouter(prefix="/api/constructive/settlements", tags=["constructive-settlements"])
CENT = Decimal("0.01")
PAYMENT_SOURCES = {"manual", "import", "chat", "api", "legacy", "other"}
PAYMENT_METHODS = {"cash", "bank", "card", "other", "unknown"}


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _in_period(value: date, start: date | None, end: date | None) -> bool:
    return (start is None or value >= start) and (end is None or value <= end)


def summarize_employee_settlement(
    *,
    accruals: list[dict[str, Any]],
    payments: list[dict[str, Any]],
    period_start: date | None,
    period_end: date | None,
) -> dict[str, Any]:
    """Keep work and payment flows separate; include end-date balance and overpayment."""
    accrued_to_date = Decimal("0")
    paid_to_date = Decimal("0")
    hours_period = Decimal("0")
    accrued_period = Decimal("0")
    paid_period = Decimal("0")
    hours_to_date = Decimal("0")
    for row in accruals:
        work_date = row["work_date"]
        hours = Decimal(str(row["hours"]))
        if period_end is not None and work_date > period_end:
            continue
        hours_to_date += hours
        amount = _money(Decimal(str(row["amount"]))) if row.get("amount") is not None else None
        if amount is not None:
            accrued_to_date += amount
        if _in_period(work_date, period_start, period_end):
            hours_period += hours
            if amount is not None:
                accrued_period += amount
    for row in payments:
        if row["status"] != "ACTIVE":
            continue
        paid_on = row["paid_on"]
        amount = _money(Decimal(str(row["amount"])))
        if period_end is not None and paid_on > period_end:
            continue
        paid_to_date += amount
        if _in_period(paid_on, period_start, period_end):
            paid_period += amount
    accrued_to_date = _money(accrued_to_date)
    paid_to_date = _money(paid_to_date)
    balance = _money(accrued_to_date - paid_to_date)
    if balance < 0:
        status = "ADVANCE"
    elif accrued_to_date == 0 and paid_to_date == 0 and hours_to_date > 0:
        status = "MISSING_RATE"
    elif balance > 0 and paid_to_date == 0 and accrued_to_date > 0:
        status = "NO_PAYMENTS"
    elif balance > 0:
        status = "OWED"
    else:
        status = "PAID"
    return {
        "hours_period": hours_period,
        "accrued_period": _money(accrued_period),
        "accrued_to_date": accrued_to_date,
        "paid_period": _money(paid_period),
        "paid_to_date": paid_to_date,
        "balance": balance,
        "status": status,
    }


def _payment_snapshot(payment: ConstructiveEmployeePayment) -> dict[str, Any]:
    return {
        "employee_id": payment.employee_id,
        "paid_on": payment.paid_on.isoformat(),
        "amount": format(Decimal(payment.amount), ".2f"),
        "source": payment.source,
        "payment_method": payment.payment_method,
        "account": payment.account,
        "object_id": payment.object_id,
        "comment": payment.comment,
        "source_reference": payment.source_reference,
        "source_file": payment.source_file,
        "source_file_sha256": payment.source_file_sha256,
        "source_sheet": payment.source_sheet,
        "source_row": payment.source_row,
        "original_employee_name": payment.original_employee_name,
        "source_object_name": payment.source_object_name,
        "import_batch_id": payment.import_batch_id,
        "status": payment.status,
    }


def create_employee_payment(
    db: Session,
    *,
    space_id: str,
    employee_id: str,
    amount: Decimal,
    paid_on: date,
    source: str,
    account: str | None,
    object_id: str | None,
    comment: str | None,
    source_reference: str | None,
    payment_method: str = "unknown",
    source_file: str | None = None,
    source_file_sha256: str | None = None,
    source_sheet: str | None = None,
    source_row: int | None = None,
    original_employee_name: str | None = None,
    source_object_name: str | None = None,
    import_batch_id: str | None = None,
    actor_id: str,
    workspace_id: str,
) -> ConstructiveEmployeePayment:
    payment = ConstructiveEmployeePayment(
        space_id=space_id,
        employee_id=employee_id,
        amount=_money(amount),
        paid_on=paid_on,
        source=source,
        payment_method=payment_method,
        source_file=source_file,
        source_file_sha256=source_file_sha256,
        source_sheet=source_sheet,
        source_row=source_row,
        original_employee_name=original_employee_name,
        source_object_name=source_object_name,
        import_batch_id=import_batch_id,
        account=account,
        object_id=object_id,
        comment=comment,
        source_reference=source_reference,
        status="ACTIVE",
        created_by=actor_id,
    )
    db.add(payment)
    db.flush()
    audit(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
        action="constructive.employee_payment.created",
        entity_type="ConstructiveEmployeePayment",
        entity_id=payment.id,
        after=_payment_snapshot(payment),
        metadata={"reason": "Создание записи о выплате"},
    )
    return payment


def update_employee_payment(
    db: Session,
    *,
    payment: ConstructiveEmployeePayment,
    changes: dict[str, Any],
    actor_id: str,
    workspace_id: str,
    reason: str,
) -> ConstructiveEmployeePayment:
    if payment.status != "ACTIVE":
        raise ValueError("VOIDED_PAYMENT_CANNOT_BE_EDITED")
    before = _payment_snapshot(payment)
    for key, value in changes.items():
        if key in {"amount", "paid_on", "source", "payment_method", "account", "object_id", "comment", "source_reference", "employee_id"}:
            setattr(payment, key, _money(value) if key == "amount" else value)
    db.flush()
    audit(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
        action="constructive.employee_payment.updated",
        entity_type="ConstructiveEmployeePayment",
        entity_id=payment.id,
        before=before,
        after=_payment_snapshot(payment),
        metadata={"reason": reason},
    )
    return payment


def void_employee_payment(
    db: Session,
    *,
    payment: ConstructiveEmployeePayment,
    actor_id: str,
    workspace_id: str,
    reason: str,
) -> ConstructiveEmployeePayment:
    if payment.status != "ACTIVE":
        raise ValueError("PAYMENT_ALREADY_VOIDED")
    before = _payment_snapshot(payment)
    payment.status = "VOIDED"
    payment.voided_at = datetime.now(UTC).replace(tzinfo=None)
    payment.voided_by = actor_id
    payment.void_reason = reason
    db.flush()
    audit(
        db,
        workspace_id=workspace_id,
        actor_id=actor_id,
        action="constructive.employee_payment.voided",
        entity_type="ConstructiveEmployeePayment",
        entity_id=payment.id,
        before=before,
        after=_payment_snapshot(payment),
        metadata={"reason": reason},
    )
    return payment


class PaymentCreate(BaseModel):
    organization_id: str
    employee_id: str
    paid_on: date
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    source: Literal["manual", "import", "chat", "api", "legacy", "other"] = "manual"
    payment_method: Literal["cash", "bank", "card", "other", "unknown"] = "unknown"
    account: str | None = Field(default=None, max_length=160)
    object_id: str | None = None
    comment: str | None = Field(default=None, max_length=2000)
    source_reference: str | None = Field(default=None, max_length=500)


class PaymentUpdate(BaseModel):
    organization_id: str
    reason: str = Field(min_length=3, max_length=500)
    employee_id: str | None = None
    paid_on: date | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    source: Literal["manual", "import", "chat", "api", "legacy", "other"] | None = None
    payment_method: Literal["cash", "bank", "card", "other", "unknown"] | None = None
    account: str | None = Field(default=None, max_length=160)
    object_id: str | None = None
    comment: str | None = Field(default=None, max_length=2000)
    source_reference: str | None = Field(default=None, max_length=500)


class PaymentVoid(BaseModel):
    organization_id: str
    reason: str = Field(min_length=3, max_length=500)


class PaymentReviewDecision(BaseModel):
    organization_id: str
    action: Literal["IMPORT", "EXCLUDE"]
    employee_id: str | None = None
    paid_on: date | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    object_id: str | None = None
    payment_method: Literal["cash", "bank", "card", "other", "unknown"] = "unknown"
    reason: str = Field(min_length=3, max_length=500)


def _scope(db: Session, user: User, organization_id: str) -> tuple[ConstructiveSpace, str]:
    if organization_id == "__personal__":
        member = db.scalar(
            select(ConstructiveSpaceMember)
            .where(ConstructiveSpaceMember.user_id == user.id, ConstructiveSpaceMember.status == "ACTIVE")
            .order_by(ConstructiveSpaceMember.created_at)
        )
        space_id = member.space_id if member else None
    else:
        organization = db.get(ConstructiveOrganization, organization_id)
        space_id = organization.space_id if organization else organization_id
    space = db.get(ConstructiveSpace, space_id) if space_id else None
    if space is None:
        raise HTTPException(status_code=404, detail="Рабочее пространство не найдено")
    role = db.scalar(
        select(ConstructiveSpaceMember.role).where(
            ConstructiveSpaceMember.space_id == space.id,
            ConstructiveSpaceMember.user_id == user.id,
            ConstructiveSpaceMember.status == "ACTIVE",
        )
    )
    if role != "CREATOR":
        raise HTTPException(status_code=403, detail="Расчёты доступны только владельцу рабочего пространства")
    workspace_id = db.scalar(select(Workspace.id).where(Workspace.owner_id == space.owner_id).order_by(Workspace.created_at))
    if workspace_id is None:
        raise HTTPException(status_code=409, detail="Для аудита не найдено рабочее пространство владельца")
    return space, workspace_id


def _validate_employee_and_object(db: Session, space_id: str, employee_id: str, object_id: str | None) -> None:
    employee = db.scalar(select(ConstructiveEmployee).where(
        ConstructiveEmployee.id == employee_id,
        ConstructiveEmployee.space_id == space_id,
    ))
    if employee is None:
        raise HTTPException(status_code=422, detail="Сотрудник не принадлежит этому рабочему пространству")
    if object_id:
        work_object = db.scalar(select(ConstructiveObject).where(
            ConstructiveObject.id == object_id,
            ConstructiveObject.space_id == space_id,
        ))
        if work_object is None:
            raise HTTPException(status_code=422, detail="Объект не принадлежит этому рабочему пространству")


def _payment_json(payment: ConstructiveEmployeePayment, employee: ConstructiveEmployee | None,
                  work_object: ConstructiveObject | None, creator: User | None) -> dict[str, Any]:
    return {
        "id": payment.id,
        "employee_id": payment.employee_id,
        "employee_name": employee.full_name if employee else "Сотрудник удалён",
        "paid_on": payment.paid_on.isoformat(),
        "amount": format(Decimal(payment.amount), ".2f"),
        "source": payment.source,
        "payment_method": payment.payment_method,
        "account": payment.account,
        "object_id": payment.object_id,
        "object_name": work_object.name if work_object else None,
        "comment": payment.comment,
        "source_reference": payment.source_reference,
        "source_file": payment.source_file,
        "source_file_sha256": payment.source_file_sha256,
        "source_sheet": payment.source_sheet,
        "source_row": payment.source_row,
        "original_employee_name": payment.original_employee_name,
        "source_object_name": payment.source_object_name,
        "import_batch_id": payment.import_batch_id,
        "status": payment.status,
        "void_reason": payment.void_reason,
        "created_by": creator.name if creator else "—",
        "created_at": payment.created_at.isoformat() if payment.created_at else None,
        "updated_at": payment.updated_at.isoformat() if payment.updated_at else None,
    }


def apply_payment_review_batch_counter_delta(
    batch: ConstructiveEmployeePaymentImportBatch,
    source_status: str,
    action: Literal["IMPORT", "EXCLUDE"],
) -> None:
    """Keep batch totals aligned as pending review rows receive a decision."""
    if source_status == "INVALID":
        if action == "IMPORT":
            batch.imported += 1
            batch.skipped = max(batch.skipped - 1, 0)
        return
    batch.review = max(batch.review - 1, 0)
    if action == "IMPORT":
        batch.imported += 1
    else:
        batch.skipped += 1


@router.get("")
def settlements(
    organization_id: str,
    period_start: date | None = None,
    period_end: date | None = None,
    employee_id: str | None = None,
    object_id: str | None = None,
    source: str | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    space, _ = _scope(db, user, organization_id)
    if period_start and period_end and period_start > period_end:
        raise HTTPException(status_code=422, detail="Начало периода позже окончания")
    if source and source not in PAYMENT_SOURCES:
        raise HTTPException(status_code=422, detail="Неизвестный источник выплаты")
    balance_end = period_end or datetime.now(ZoneInfo("Asia/Krasnoyarsk")).date()
    employees = list(db.scalars(select(ConstructiveEmployee).where(
        ConstructiveEmployee.space_id == space.id,
    ).order_by(ConstructiveEmployee.full_name)).all())
    employee_map = {item.id: item for item in employees}
    if employee_id and employee_id not in employee_map:
        raise HTTPException(status_code=422, detail="Сотрудник не принадлежит этому рабочему пространству")
    rate_rows = list(db.scalars(select(ConstructiveEmployeeRateHistory).where(
        ConstructiveEmployeeRateHistory.space_id == space.id,
    )).all())
    rates_by_employee: dict[str, list[ConstructiveEmployeeRateHistory]] = {}
    for rate in rate_rows:
        rates_by_employee.setdefault(rate.employee_id, []).append(rate)
    for history in rates_by_employee.values():
        history.sort(key=lambda rate: rate.valid_from or datetime.min, reverse=True)
    work_rows = list(db.scalars(select(ConstructiveWorkHourEntry).where(
        ConstructiveWorkHourEntry.space_id == space.id,
        ConstructiveWorkHourEntry.status == "RECORDED",
        ConstructiveWorkHourEntry.employee_id.is_not(None),
        ConstructiveWorkHourEntry.hours.is_not(None),
        ConstructiveWorkHourEntry.work_date <= balance_end,
    ).order_by(ConstructiveWorkHourEntry.work_date.desc())).all())
    accruals_by_employee: dict[str, list[dict[str, Any]]] = {}
    missing_rates_by_employee: dict[str, int] = {}
    first_work_by_employee: dict[str, date] = {}
    last_work_by_employee: dict[str, date] = {}
    for row in work_rows:
        employee_key = str(row.employee_id)
        effective_rate = next((rate for rate in rates_by_employee.get(employee_key, [])
            if (rate.valid_from is None or rate.valid_from.date() <= row.work_date)
            and (rate.valid_to is None or rate.valid_to.date() >= row.work_date)), None)
        amount = _money(Decimal(str(row.hours)) * Decimal(str(effective_rate.amount))) if effective_rate else None
        if amount is None:
            missing_rates_by_employee[employee_key] = missing_rates_by_employee.get(employee_key, 0) + 1
        accruals_by_employee.setdefault(employee_key, []).append({
            "work_date": row.work_date,
            "hours": Decimal(str(row.hours)),
            "amount": amount,
        })
        if employee_key not in last_work_by_employee or row.work_date > last_work_by_employee[employee_key]:
            last_work_by_employee[employee_key] = row.work_date
        if employee_key not in first_work_by_employee or row.work_date < first_work_by_employee[employee_key]:
            first_work_by_employee[employee_key] = row.work_date
    all_payments = list(db.scalars(select(ConstructiveEmployeePayment).where(
        ConstructiveEmployeePayment.space_id == space.id,
        ConstructiveEmployeePayment.paid_on <= balance_end,
    ).order_by(ConstructiveEmployeePayment.paid_on.desc(), ConstructiveEmployeePayment.created_at.desc())).all())
    payments_by_employee: dict[str, list[dict[str, Any]]] = {}
    last_payment_by_employee: dict[str, date] = {}
    for payment in all_payments:
        payments_by_employee.setdefault(payment.employee_id, []).append({
            "paid_on": payment.paid_on,
            "amount": Decimal(payment.amount),
            "status": payment.status,
        })
        if payment.status == "ACTIVE" and (payment.employee_id not in last_payment_by_employee or payment.paid_on > last_payment_by_employee[payment.employee_id]):
            last_payment_by_employee[payment.employee_id] = payment.paid_on
    summaries = []
    for employee in employees:
        if employee_id and employee.id != employee_id:
            continue
        accruals = accruals_by_employee.get(employee.id, [])
        payments = payments_by_employee.get(employee.id, [])
        summary = summarize_employee_settlement(
            accruals=accruals,
            payments=payments,
            period_start=period_start,
            period_end=balance_end,
        )
        if not accruals and not any(item["status"] == "ACTIVE" for item in payments):
            continue
        accrual_period_rows = [item for item in accruals if _in_period(item["work_date"], period_start, balance_end)]
        summaries.append({
            "employee_id": employee.id,
            "employee_name": employee.full_name,
            "employee_status": employee.status,
            **{key: format(value, "f") if isinstance(value, Decimal) else value for key, value in summary.items()},
            "hours_to_date": format(sum((item["hours"] for item in accruals), Decimal("0")), "f"),
            "missing_rate_rows": missing_rates_by_employee.get(employee.id, 0),
            "first_work_date": first_work_by_employee.get(employee.id).isoformat() if employee.id in first_work_by_employee else None,
            "last_work_date": last_work_by_employee.get(employee.id).isoformat() if employee.id in last_work_by_employee else None,
            "last_payment_date": last_payment_by_employee.get(employee.id).isoformat() if employee.id in last_payment_by_employee else None,
        })
    payment_rows = list(db.scalars(select(ConstructiveEmployeePayment).where(
        ConstructiveEmployeePayment.space_id == space.id,
        ConstructiveEmployeePayment.paid_on <= balance_end,
        *([ConstructiveEmployeePayment.paid_on >= period_start] if period_start else []),
        *([ConstructiveEmployeePayment.employee_id == employee_id] if employee_id else []),
        *([ConstructiveEmployeePayment.object_id == object_id] if object_id else []),
        *([ConstructiveEmployeePayment.source == source] if source else []),
    ).order_by(ConstructiveEmployeePayment.paid_on.desc(), ConstructiveEmployeePayment.created_at.desc()).limit(1000)).all())
    object_ids = {item.object_id for item in payment_rows if item.object_id}
    object_map = {item.id: item for item in db.scalars(select(ConstructiveObject).where(ConstructiveObject.id.in_(object_ids))).all()} if object_ids else {}
    actor_ids = {item.created_by for item in payment_rows}
    actor_map = {item.id: item for item in db.scalars(select(User).where(User.id.in_(actor_ids))).all()} if actor_ids else {}
    payment_json = [_payment_json(item, employee_map.get(item.employee_id), object_map.get(item.object_id or ""), actor_map.get(item.created_by)) for item in payment_rows]
    totals = {
        "employees": len(summaries),
        "hours_period": format(sum((Decimal(item["hours_period"]) for item in summaries), Decimal("0")), "f"),
        "accrued_period": format(sum((Decimal(item["accrued_period"]) for item in summaries), Decimal("0")), ".2f"),
        "accrued_to_date": format(sum((Decimal(item["accrued_to_date"]) for item in summaries), Decimal("0")), ".2f"),
        "paid_period": format(sum((Decimal(item["paid_period"]) for item in summaries), Decimal("0")), ".2f"),
        "paid_to_date": format(sum((Decimal(item["paid_to_date"]) for item in summaries), Decimal("0")), ".2f"),
        "owed": format(sum((max(Decimal(item["balance"]), Decimal("0")) for item in summaries), Decimal("0")), ".2f"),
        "advances": format(sum((max(-Decimal(item["balance"]), Decimal("0")) for item in summaries), Decimal("0")), ".2f"),
        "missing_rate_rows": sum(item["missing_rate_rows"] for item in summaries),
    }
    return {
        "period_start": period_start.isoformat() if period_start else None,
        "period_end": balance_end.isoformat(),
        "totals": totals,
        "employees": summaries,
        "payments": payment_json,
    }


@router.get("/payment-import-review")
def payment_import_review_queue(
    organization_id: str,
    status: Literal["PENDING", "IMPORTED", "EXCLUDED"] = "PENDING",
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    space, _ = _scope(db, user, organization_id)
    limit = min(max(limit, 1), 200)
    offset = max(offset, 0)
    query = select(ConstructiveEmployeePaymentImportReview).where(
        ConstructiveEmployeePaymentImportReview.space_id == space.id,
        ConstructiveEmployeePaymentImportReview.status == status,
    ).order_by(ConstructiveEmployeePaymentImportReview.id)
    if q:
        needle = q.casefold()
        total = 0
        rows = []
        for row in db.scalars(query.execution_options(yield_per=200)):
            if needle not in str(row.raw_data).casefold() and needle not in row.source_file.casefold():
                continue
            if offset <= total < offset + limit:
                rows.append(row)
            total += 1
    else:
        total = db.scalar(select(func.count()).select_from(ConstructiveEmployeePaymentImportReview).where(
            ConstructiveEmployeePaymentImportReview.space_id == space.id,
            ConstructiveEmployeePaymentImportReview.status == status,
        )) or 0
        rows = list(db.scalars(query.offset(offset).limit(limit)).all())
    return {"total": total, "limit": limit, "offset": offset, "rows": [{
        "id": row.id, "source_file": row.source_file, "source_sheet": row.source_sheet,
        "source_row": row.source_row, "source_status": row.source_status,
        "raw_data": row.raw_data, "status": row.status,
        "decision": row.decision, "payment_id": row.payment_id,
    } for row in rows]}


@router.post("/payment-import-review/{review_id}/decision")
def decide_payment_import_review(
    review_id: str,
    payload: PaymentReviewDecision,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    space, workspace_id = _scope(db, user, payload.organization_id)
    row = db.scalar(select(ConstructiveEmployeePaymentImportReview).where(
        ConstructiveEmployeePaymentImportReview.id == review_id,
        ConstructiveEmployeePaymentImportReview.space_id == space.id,
    ).with_for_update())
    if row is None:
        raise HTTPException(status_code=404, detail="Строка сверки не найдена")
    if row.status != "PENDING":
        raise HTTPException(status_code=409, detail="Строка уже обработана")
    try:
        decision = validate_review_decision(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    before = {"status": row.status, "raw_data": row.raw_data}
    batch = db.get(ConstructiveEmployeePaymentImportBatch, row.import_batch_id)
    batch_before = ({"imported": batch.imported, "review": batch.review, "skipped": batch.skipped}
                    if batch is not None else None)
    if decision["action"] == "IMPORT":
        _validate_employee_and_object(db, space.id, decision["employee_id"], decision["object_id"])
        raw = row.raw_data
        employee = db.get(ConstructiveEmployee, decision["employee_id"])
        payment = create_employee_payment(
            db, space_id=space.id, employee_id=employee.id, amount=decision["amount"],
            paid_on=decision["paid_on"], source="legacy" if row.source_sheet == "Начисления" else "import",
            payment_method=decision["payment_method"], account=(raw.get("account") or "")[:160] or None,
            object_id=decision["object_id"], comment=(raw.get("comment") or "")[:2000] or None,
            source_reference=f"sha256:{row.source_file_sha256};sheet:{row.source_sheet};row:{row.source_row}",
            source_file=row.source_file, source_file_sha256=row.source_file_sha256,
            source_sheet=row.source_sheet, source_row=row.source_row,
            original_employee_name=(raw.get("employee_source") or "")[:200] or None,
            source_object_name=(raw.get("object") or "")[:200] or None,
            import_batch_id=row.import_batch_id, actor_id=user.id, workspace_id=workspace_id,
        )
        row.status = "IMPORTED"
        row.payment_id = payment.id
        decision["employee_name"] = employee.full_name
        decision["payment_id"] = payment.id
    else:
        row.status = "EXCLUDED"
    row.decision = {key: (value.isoformat() if isinstance(value, date) else format(value, ".2f") if isinstance(value, Decimal) else value) for key, value in decision.items()}
    row.decided_by = user.id
    row.decided_at = datetime.now(UTC).replace(tzinfo=None)
    if batch is not None:
        apply_payment_review_batch_counter_delta(batch, row.source_status, decision["action"])
        audit(db, workspace_id=workspace_id, actor_id=user.id,
              action="constructive.employee_payment_import_batch.review_updated",
              entity_type="ConstructiveEmployeePaymentImportBatch", entity_id=batch.id,
              before=batch_before,
              after={"imported": batch.imported, "review": batch.review, "skipped": batch.skipped},
              metadata={"reason": "Счётчики партии синхронизированы с решением по строке", "review_id": row.id})
    db.flush()
    audit(db, workspace_id=workspace_id, actor_id=user.id,
          action=f"constructive.employee_payment_import_review.{row.status.lower()}",
          entity_type="ConstructiveEmployeePaymentImportReview", entity_id=row.id,
          before=before, after={"status": row.status, "decision": row.decision, "payment_id": row.payment_id},
          metadata={"reason": payload.reason, "source_file": row.source_file,
                    "source_sheet": row.source_sheet, "source_row": row.source_row})
    db.commit()
    return {"id": row.id, "status": row.status, "payment_id": row.payment_id, "decision": row.decision}


@router.post("/payments", status_code=201)
def create_payment(payload: PaymentCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    space, workspace_id = _scope(db, user, payload.organization_id)
    _validate_employee_and_object(db, space.id, payload.employee_id, payload.object_id)
    payment = create_employee_payment(
        db,
        space_id=space.id,
        employee_id=payload.employee_id,
        amount=payload.amount,
        paid_on=payload.paid_on,
        source=payload.source,
        account=payload.account,
        object_id=payload.object_id,
        comment=payload.comment,
        source_reference=payload.source_reference,
        payment_method=payload.payment_method,
        actor_id=user.id,
        workspace_id=workspace_id,
    )
    db.commit()
    return {"id": payment.id, "status": payment.status, "amount": format(Decimal(payment.amount), ".2f")}


@router.patch("/payments/{payment_id}")
def edit_payment(payment_id: str, payload: PaymentUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    space, workspace_id = _scope(db, user, payload.organization_id)
    payment = db.scalar(select(ConstructiveEmployeePayment).where(
        ConstructiveEmployeePayment.id == payment_id,
        ConstructiveEmployeePayment.space_id == space.id,
    ))
    if payment is None:
        raise HTTPException(status_code=404, detail="Выплата не найдена")
    changes = payload.model_dump(exclude_unset=True, exclude={"organization_id", "reason"})
    if not changes:
        raise HTTPException(status_code=422, detail="Нет изменений")
    _validate_employee_and_object(
        db, space.id,
        changes.get("employee_id", payment.employee_id),
        changes.get("object_id", payment.object_id),
    )
    try:
        update_employee_payment(db, payment=payment, changes=changes, actor_id=user.id, workspace_id=workspace_id, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return {"id": payment.id, "status": payment.status, "amount": format(Decimal(payment.amount), ".2f")}


@router.post("/payments/{payment_id}/void")
def cancel_payment(payment_id: str, payload: PaymentVoid, user: User = Depends(current_user), db: Session = Depends(get_db)):
    space, workspace_id = _scope(db, user, payload.organization_id)
    payment = db.scalar(select(ConstructiveEmployeePayment).where(
        ConstructiveEmployeePayment.id == payment_id,
        ConstructiveEmployeePayment.space_id == space.id,
    ))
    if payment is None:
        raise HTTPException(status_code=404, detail="Выплата не найдена")
    try:
        void_employee_payment(db, payment=payment, actor_id=user.id, workspace_id=workspace_id, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return {"id": payment.id, "status": payment.status}
