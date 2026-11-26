from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import (
    ConstructiveCabinet,
    ConstructiveDetectedEntity,
    ConstructiveEmployee,
    ConstructiveEmployeeRateHistory,
    ConstructiveLedgerRow,
    ConstructiveMaxBinding,
    ConstructiveObject,
    ConstructiveObjectAssignment,
    ConstructiveOrganization,
    ConstructiveRate,
    ConstructiveSpace,
    ConstructiveSpaceMember,
    ConstructiveWarehouse,
    ConstructiveWorkHourEntry,
    User,
    Workspace,
)


def _decimal_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


_RUSSIAN_GIVEN_NAMES = {
    "александр", "алексей", "андрей", "артем", "аркадий", "артур", "вадим", "валерий",
    "василий", "виктор", "виталий", "владимир", "вячеслав", "геннадий", "георгий",
    "григорий", "денис", "дмитрий", "евгений", "егор", "иван", "игорь", "илья",
    "кирилл", "константин", "лев", "леонид", "максим", "марк", "михаил", "никита",
    "николай", "олег", "павел", "петр", "роман", "руслан", "сергей", "станислав",
    "степан", "тимофей", "федор", "юрий", "ярослав", "анна", "алена", "алёна",
    "алиса", "валентина", "вера", "виктория", "галина", "дарья", "екатерина", "елена",
    "ирина", "кристина", "людмила", "мария", "наталья", "ольга", "светлана", "татьяна",
}


def employee_directory_name(full_name: str) -> str:
    parts = full_name.split()
    if len(parts) < 2:
        return full_name

    normalized = [part.casefold().replace("ё", "е") for part in parts]
    if normalized[1] in _RUSSIAN_GIVEN_NAMES:
        return " ".join(parts)
    if normalized[0] in _RUSSIAN_GIVEN_NAMES:
        return " ".join([parts[-1], *parts[:-1]])
    return " ".join(parts)


def employee_directory_sort_key(employee: ConstructiveEmployee) -> tuple[str, str]:
    display_name = employee_directory_name(employee.full_name)
    surname = display_name.split()[0] if display_name.split() else display_name
    return surname.casefold().replace("ё", "е"), display_name.casefold().replace("ё", "е")


def constructive_role(db: Session, user_id: str, organization_id: str) -> str | None:
    organization = db.get(ConstructiveOrganization, organization_id)
    space_id = organization.space_id if organization is not None else (
        organization_id if db.get(ConstructiveSpace, organization_id) is not None else None
    )
    if space_id is not None:
        return db.scalar(
            select(ConstructiveSpaceMember.role).where(
                ConstructiveSpaceMember.space_id == space_id,
                ConstructiveSpaceMember.user_id == user_id,
                ConstructiveSpaceMember.status == "ACTIVE",
            )
        )
    return db.scalar(
        select(ConstructiveCabinet.role).where(
            ConstructiveCabinet.organization_id == organization_id,
            ConstructiveCabinet.user_id == user_id,
            ConstructiveCabinet.status == "ACTIVE",
        )
    )


def constructive_role_label(db: Session, user_id: str, organization_id: str) -> str | None:
    organization = db.get(ConstructiveOrganization, organization_id)
    if organization is not None and organization.space_id is not None:
        role = constructive_role(db, user_id, organization_id)
        if role is None:
            return None
        user = db.get(User, user_id)
        return "Мастер" if role == "MASTER" and user is not None and user.master_level == 0 else role
    cabinet = db.scalar(
        select(ConstructiveCabinet).where(
            ConstructiveCabinet.organization_id == organization_id,
            ConstructiveCabinet.user_id == user_id,
            ConstructiveCabinet.status == "ACTIVE",
        )
    )
    if cabinet is None:
        return None
    user = db.get(User, user_id)
    if cabinet.role == "MASTER" and user is not None and user.master_level == 0:
        return "Мастер"
    return cabinet.role


def resolve_constructive_sender(
    db: Session,
    organization_id: str,
    sender_id: str | None,
    sender_name: str | None = None,
) -> User | None:
    """Resolve only an explicitly bound MAX sender to an active cabinet user.

    Display names are not identities.  In particular, a webhook must never
    create or replace a binding merely because a MAX profile name matches a
    Constructive user's name.
    """
    if not sender_id:
        return None
    user = db.scalar(
        select(User).join(ConstructiveMaxBinding, ConstructiveMaxBinding.user_id == User.id).where(
            ConstructiveMaxBinding.organization_id == organization_id,
            ConstructiveMaxBinding.max_user_id == sender_id,
            User.status == "ACTIVE",
        )
    )
    if user is not None:
        return user if constructive_role(db, user.id, organization_id) in {"CREATOR", "MASTER"} else None
    return None


def _object_ids(db: Session, user: User, organization_id: str, role: str, *, space_scoped: bool = False) -> set[str] | None:
    if role == "CREATOR":
        return None
    assignment_roles = {"MASTER"} if role == "MASTER" else {"BRIGADIER", "WORKER"}
    return set(
        db.scalars(
            select(ConstructiveObjectAssignment.object_id).where(
                (ConstructiveObjectAssignment.space_id == organization_id) if space_scoped else (ConstructiveObjectAssignment.organization_id == organization_id),
                ConstructiveObjectAssignment.user_id == user.id,
                ConstructiveObjectAssignment.role.in_(assignment_roles),
                ConstructiveObjectAssignment.status == "ACTIVE",
                ConstructiveObjectAssignment.object_id.in_(
                    select(ConstructiveObject.id).where(
                        ConstructiveObject.status == "ACTIVE",
                        (ConstructiveObject.space_id == organization_id) if space_scoped else True,
                    )
                ),
            )
        ).all()
    )


def _row_dict(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "organization_id": row.organization_id,
        "source_message_id": row.source_message_id,
        "object_id": row.object_id,
        "employee_id": row.employee_id,
        "work_date": row.work_date.isoformat(),
        "work_type": row.work_type,
        "quantity": row.quantity,
        "rate": row.rate,
        "amount": row.amount,
        "raw_line": row.raw_line,
        "status": row.status,
    }


def visible_constructive_data(
    db: Session,
    user: User,
    organization_id: str,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    include_work_hours: bool = True,
    work_hours_employee_id: str | None = None,
    work_hours_object_id: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, list[dict[str, Any]]]:
    organization = db.get(ConstructiveOrganization, organization_id)
    space_id = organization.space_id if organization is not None else (
        organization_id if db.get(ConstructiveSpace, organization_id) is not None else None
    )
    space_scoped = space_id is not None
    role = constructive_role(db, user.id, organization_id)
    if role is None:
        raise PermissionError("constructive.cabinet.view")
    if organization is None and not space_scoped:
        raise LookupError("constructive organization not found")

    scope_id = space_id or organization_id
    object_ids = _object_ids(db, user, scope_id, role, space_scoped=space_scoped)
    row_query = (
        select(ConstructiveLedgerRow)
        .join(ConstructiveObject, ConstructiveObject.id == ConstructiveLedgerRow.object_id)
        .where(
            (ConstructiveLedgerRow.space_id == scope_id) if space_scoped else (ConstructiveLedgerRow.organization_id == organization_id),
            ConstructiveObject.status == "ACTIVE",
        )
    )
    if object_ids is not None and role != "WORKER":
        if not object_ids:
            row_query = row_query.where(False)
        else:
            row_query = row_query.where(ConstructiveLedgerRow.object_id.in_(object_ids))
    if role == "WORKER":
        employee_ids = set(
            db.scalars(
                select(ConstructiveEmployee.id).where(
                    ConstructiveEmployee.user_id == user.id,
                )
            ).all()
        )
        row_query = row_query.where(ConstructiveLedgerRow.employee_id.in_(employee_ids)) if employee_ids else row_query.where(False)
    if period_start is not None:
        row_query = row_query.where(ConstructiveLedgerRow.work_date >= period_start)
    if period_end is not None:
        row_query = row_query.where(ConstructiveLedgerRow.work_date <= period_end)
    row_query = row_query.order_by(ConstructiveLedgerRow.work_date.desc(), ConstructiveLedgerRow.id)
    if limit is not None:
        row_query = row_query.offset(max(offset, 0)).limit(min(max(limit, 1), 200))
    rows = list(db.scalars(row_query).all())
    visible_row_employee_ids = {row.employee_id for row in rows}

    objects_query = select(ConstructiveObject).where(
        ConstructiveObject.status == "ACTIVE",
        (ConstructiveObject.space_id == scope_id) if space_scoped else True,
    )
    # Creator and Master share the same workspace reference directories. Object
    # assignments restrict work records, not whether a person/object exists in
    # the common employee and object lists.
    if object_ids is not None and role != "MASTER":
        objects_query = objects_query.where(ConstructiveObject.id.in_(object_ids)) if object_ids else objects_query.where(False)
    objects = list(db.scalars(objects_query.order_by(ConstructiveObject.name)).all())

    archived_objects_query = select(ConstructiveObject).where(
        ConstructiveObject.status == "ARCHIVED",
        (ConstructiveObject.space_id == scope_id) if space_scoped else True,
    )
    if object_ids is not None and role != "MASTER":
        archived_objects_query = archived_objects_query.where(
            ConstructiveObject.id.in_(object_ids) if object_ids else False
        )
    archived_objects = list(db.scalars(archived_objects_query.order_by(ConstructiveObject.name)).all())

    employee_query = select(ConstructiveEmployee).where(
        ConstructiveEmployee.status == "ACTIVE",
        (ConstructiveEmployee.space_id == scope_id) if space_scoped else True,
    )
    if role == "WORKER":
        employee_query = employee_query.where(ConstructiveEmployee.user_id == user.id)
    elif role not in {"CREATOR", "MASTER"}:
        employee_query = employee_query.where(ConstructiveEmployee.id.in_(visible_row_employee_ids)) if visible_row_employee_ids else employee_query.where(False)
    employees = sorted(db.scalars(employee_query).all(), key=employee_directory_sort_key)

    archived_employee_query = select(ConstructiveEmployee).where(
        ConstructiveEmployee.status.in_(("ARCHIVED", "FORMER", "INACTIVE")),
        (ConstructiveEmployee.space_id == scope_id) if space_scoped else True,
    )
    if role == "WORKER":
        archived_employee_query = archived_employee_query.where(ConstructiveEmployee.user_id == user.id)
    elif role not in {"CREATOR", "MASTER"}:
        archived_employee_query = archived_employee_query.where(
            ConstructiveEmployee.id.in_(visible_row_employee_ids) if visible_row_employee_ids else False
        )
    archived_employees = sorted(db.scalars(archived_employee_query).all(), key=employee_directory_sort_key)

    rate_query = select(ConstructiveRate).where(
        (ConstructiveRate.space_id == scope_id) if space_scoped else (ConstructiveRate.organization_id == organization_id)
    )
    if object_ids is not None:
        rate_query = rate_query.where(or_(ConstructiveRate.object_id.is_(None), ConstructiveRate.object_id.in_(object_ids))) if object_ids else rate_query.where(ConstructiveRate.object_id.is_(None))
    rates = list(db.scalars(rate_query.order_by(ConstructiveRate.work_type)).all())
    employee_rate_history = list(db.scalars(
        select(ConstructiveEmployeeRateHistory)
        .where(ConstructiveEmployeeRateHistory.space_id == scope_id)
        .order_by(ConstructiveEmployeeRateHistory.employee_id, ConstructiveEmployeeRateHistory.valid_from)
    ).all()) if space_scoped and include_work_hours else []
    warehouses = list(db.scalars(select(ConstructiveWarehouse).where(
        ConstructiveWarehouse.status == "ACTIVE",
        (ConstructiveWarehouse.space_id == scope_id) if space_scoped else True,
    ).order_by(ConstructiveWarehouse.name)).all())
    if space_scoped:
        contacts_query = select(ConstructiveSpaceMember).where(
            ConstructiveSpaceMember.space_id == scope_id,
            ConstructiveSpaceMember.status == "ACTIVE",
        )
        contacts_source = db.scalars(contacts_query.order_by(ConstructiveSpaceMember.created_at)).all()
    else:
        cabinet_query = select(ConstructiveCabinet).where(
            ConstructiveCabinet.organization_id == organization_id,
            ConstructiveCabinet.status == "ACTIVE",
        )
        if role == "CREATOR":
            workspace_owner_id = db.scalar(
                select(Workspace.owner_id).where(Workspace.id == organization.workspace_id)
            )
            cabinet_query = cabinet_query.where(
                or_(
                    ConstructiveCabinet.user_id == (workspace_owner_id or user.id),
                    ConstructiveCabinet.role == "MASTER",
                )
            )
        else:
            cabinet_query = cabinet_query.where(ConstructiveCabinet.user_id == user.id)
        contacts_source = db.scalars(cabinet_query.order_by(ConstructiveCabinet.created_at)).all()
    contacts = []
    for cabinet in contacts_source:
        contact = db.get(User, cabinet.user_id)
        if contact is None or contact.status != "ACTIVE":
            continue
        personal_max_id = contact.max_user_id
        contacts.append({
            "user_id": contact.id,
            # The directory is a Russian business register: display surname
            # first consistently, even when the account was created as
            # ``Имя Фамилия`` (for example, ``Михаил Павлюченко``).
            "name": employee_directory_name(contact.name),
            "email": contact.email,
            "role": cabinet.role,
            "role_label": "Мастер" if cabinet.role == "MASTER" and contact.master_level == 0 else cabinet.role,
            "master_level": contact.master_level,
            "max_user_id_masked": ("••••" + personal_max_id[-4:] if len(personal_max_id) > 4 else "••••") if personal_max_id else None,
        })
    if space_scoped:
        contacts.sort(key=lambda item: (
            str(item["name"]).casefold().replace("ё", "е"),
            str(item["user_id"]),
        ))

    hour_entries = []
    if include_work_hours:
        hours_query = select(ConstructiveWorkHourEntry).where(ConstructiveWorkHourEntry.space_id == scope_id)
        if object_ids is not None and role != "MASTER":
            hours_query = hours_query.where(ConstructiveWorkHourEntry.object_id.in_(object_ids)) if object_ids else hours_query.where(False)
        if role == "WORKER":
            employee_ids = set(db.scalars(select(ConstructiveEmployee.id).where(ConstructiveEmployee.user_id == user.id)).all())
            hours_query = hours_query.where(ConstructiveWorkHourEntry.employee_id.in_(employee_ids)) if employee_ids else hours_query.where(False)
        if work_hours_employee_id is not None:
            hours_query = hours_query.where(ConstructiveWorkHourEntry.employee_id == work_hours_employee_id)
        if work_hours_object_id is not None:
            hours_query = hours_query.where(ConstructiveWorkHourEntry.object_id == work_hours_object_id)
        if period_start is not None:
            hours_query = hours_query.where(ConstructiveWorkHourEntry.work_date >= period_start.date())
        if period_end is not None:
            hours_query = hours_query.where(ConstructiveWorkHourEntry.work_date <= period_end.date())
        hours_query = hours_query.order_by(ConstructiveWorkHourEntry.work_date.desc(), ConstructiveWorkHourEntry.id)
        if limit is not None:
            hours_query = hours_query.offset(max(offset, 0)).limit(min(max(limit, 1), 200))
        hour_entries = list(db.scalars(hours_query).all())
    employee_by_id = {item.id: item for item in db.scalars(select(ConstructiveEmployee).where(ConstructiveEmployee.space_id == scope_id)).all()} if include_work_hours else {}
    object_by_id = {item.id: item for item in db.scalars(select(ConstructiveObject).where(ConstructiveObject.space_id == scope_id)).all()} if include_work_hours else {}
    rate_history_by_employee: dict[str, list[ConstructiveEmployeeRateHistory]] = {}
    for item in employee_rate_history:
        rate_history_by_employee.setdefault(item.employee_id, []).append(item)
    for history in rate_history_by_employee.values():
        history.sort(key=lambda rate: (rate.valid_from is not None, rate.valid_from), reverse=True)
    work_hours = []
    for item in hour_entries:
        person = employee_by_id.get(item.employee_id or "")
        work_object = object_by_id.get(item.object_id or "")
        effective_rate = next((rate for rate in rate_history_by_employee.get(item.employee_id or "", [])
            if (rate.valid_from is None or rate.valid_from.date() <= item.work_date)
            and (rate.valid_to is None or rate.valid_to.date() >= item.work_date)), None)
        rate_amount = Decimal(str(effective_rate.amount)) if effective_rate else None
        hours_amount = Decimal(str(item.hours)) if item.hours is not None else None
        labor_amount = hours_amount * rate_amount if hours_amount is not None and rate_amount is not None else None
        work_hours.append({
            "id": item.id, "work_date": item.work_date.isoformat(),
            "employee_id": item.employee_id, "employee_name": employee_directory_name(person.full_name) if person else None,
            "object_id": item.object_id, "object_name": work_object.name if work_object else None,
            "niche_name": item.niche_name,
            # Send exact decimals as strings so clients don't round through IEEE-754.
            "hours": _decimal_text(hours_amount) if hours_amount is not None else None,
            "rate": _decimal_text(rate_amount) if rate_amount is not None else None,
            "amount": _decimal_text(labor_amount) if labor_amount is not None else None,
            "status": item.status, "review_reason": item.review_reason,
            "source_chat_id": item.source_chat_id, "source_message_id": item.source_message_id,
            "raw_line": item.raw_line,
        })
    detected_entities = list(db.scalars(
            select(ConstructiveDetectedEntity).where(
            (ConstructiveDetectedEntity.space_id == scope_id) if space_scoped else (ConstructiveDetectedEntity.organization_id == organization_id),
        ).order_by(ConstructiveDetectedEntity.entity_type, ConstructiveDetectedEntity.name)
    ).all())

    org_summaries = []
    if space_scoped:
        org_query = select(ConstructiveOrganization).where(ConstructiveOrganization.space_id == scope_id)
        for item in db.scalars(org_query.order_by(ConstructiveOrganization.created_at)).all():
            org_summaries.append({
                "id": item.id, "workspace_id": item.workspace_id, "name": item.name,
                "legal_name": item.legal_name, "inn": item.inn, "registration_number": item.registration_number,
                "legal_address": item.legal_address, "registration_location": item.registration_location,
                "manual_address": item.manual_address,
                "registration_date": item.registration_date.isoformat() if item.registration_date else None,
                "primary_activity": item.primary_activity, "primary_okved": item.primary_okved,
                "director_name": item.director_name, "registry_source_url": item.registry_source_url,
                "registry_checked_at": item.registry_checked_at.isoformat() if item.registry_checked_at else None,
            })
        organization_summary = [{"id": org_summaries[0]["id"] if org_summaries else scope_id, "workspace_id": "", "name": "Constructive", "role": role,
                                 "role_label": "Мастер" if role == "MASTER" and user.master_level == 0 else role}]
    else:
        org_summaries = [{
            "id": organization.id,
            "workspace_id": organization.workspace_id,
            "name": organization.name,
            "legal_name": organization.legal_name,
            "inn": organization.inn,
            "registration_number": organization.registration_number,
            "legal_address": organization.legal_address,
            "registration_location": organization.registration_location,
            "manual_address": organization.manual_address,
            "registration_date": organization.registration_date.isoformat() if organization.registration_date else None,
            "primary_activity": organization.primary_activity,
            "primary_okved": organization.primary_okved,
            "director_name": organization.director_name,
            "registry_source_url": organization.registry_source_url,
            "registry_checked_at": organization.registry_checked_at.isoformat() if organization.registry_checked_at else None,
        }]
        organization_summary = [dict(org_summaries[0], role=role, role_label=constructive_role_label(db, user.id, organization_id))]

    return {
        "organization": organization_summary,
        "organizations": org_summaries,
        "objects": [{"id": item.id, "name": item.name, "address": item.address, "status": item.status, "aliases": item.aliases or [], "work_types": item.work_types or [], "image_urls": item.image_urls or [], "source_chat_id": item.source_chat_id, "source_message_id": item.source_message_id} for item in objects],
        "employees": [{"id": item.id, "user_id": item.user_id, "full_name": item.full_name, "display_name": employee_directory_name(item.full_name), "telegram_username": item.telegram_username, "role": item.role, "status": "ACTIVE"} for item in employees],
        "archived_objects": [{"id": item.id, "name": item.name, "address": item.address, "status": item.status, "aliases": item.aliases or [], "work_types": item.work_types or [], "image_urls": item.image_urls or [], "source_chat_id": item.source_chat_id, "source_message_id": item.source_message_id} for item in archived_objects],
        "archived_employees": [{"id": item.id, "user_id": item.user_id, "full_name": item.full_name, "display_name": employee_directory_name(item.full_name), "telegram_username": item.telegram_username, "role": item.role, "status": item.status} for item in archived_employees],
        "warehouses": [{"id": item.id, "name": item.name, "address": item.address, "status": item.status} for item in warehouses],
        "rates": [
            {"id": item.id, "employee_id": item.employee_id, "object_id": item.object_id, "work_type": item.work_type,
             "amount": item.amount, "currency": item.currency,
             "valid_from": item.valid_from.isoformat() if item.valid_from else None,
             "valid_to": item.valid_to.isoformat() if item.valid_to else None}
            for item in rates
        ] + [
            {"id": item.id, "employee_id": item.employee_id, "object_id": None, "work_type": "Ставка",
             "amount": item.amount, "unit": item.unit, "currency": item.currency,
             "valid_from": item.valid_from.isoformat() if item.valid_from else None,
             "valid_to": item.valid_to.isoformat() if item.valid_to else None}
            for item in employee_rate_history
        ],
        "contacts": contacts,
        "detected_entities": [{
            "id": item.id,
            "entity_type": item.entity_type,
            "name": item.name,
            "status": item.status,
            "source_chat_id": item.source_chat_id,
            "sample_message_id": item.sample_message_id,
            "first_seen_at": item.first_seen_at.isoformat(),
            "last_seen_at": item.last_seen_at.isoformat(),
        } for item in detected_entities],
        "ledger": [_row_dict(row) for row in rows],
        "work_hours": work_hours,
    }


def visible_constructive_workspace_data(
    db: Session,
    user: User,
    organization_id: str,
    include_work_hours: bool = True,
    work_hours_employee_id: str | None = None,
    work_hours_object_id: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, list[dict[str, Any]]]:
    """Return selected organization data plus the list of selectable organizations."""
    organization = db.get(ConstructiveOrganization, organization_id)
    space_id = organization.space_id if organization is not None else (
        organization_id if db.get(ConstructiveSpace, organization_id) is not None else None
    )
    if space_id is not None:
        payload = visible_constructive_data(db, user, space_id, include_work_hours=include_work_hours, work_hours_employee_id=work_hours_employee_id, work_hours_object_id=work_hours_object_id, limit=limit, offset=offset)
        payload["organizations"] = [
            {
                "id": item["id"], "workspace_id": item["workspace_id"], "name": item["name"],
                "legal_name": item["legal_name"], "inn": item["inn"],
                "registration_number": item["registration_number"], "legal_address": item["legal_address"],
                "registration_location": item["registration_location"], "manual_address": item["manual_address"],
                "registration_date": item["registration_date"], "primary_activity": item["primary_activity"],
                "primary_okved": item["primary_okved"], "director_name": item["director_name"],
                "registry_source_url": item["registry_source_url"], "registry_checked_at": item["registry_checked_at"],
            }
            for item in payload["organizations"]
        ]
        return payload
    role = constructive_role(db, user.id, organization_id)
    if role != "CREATOR":
        payload = visible_constructive_data(db, user, organization_id, include_work_hours=include_work_hours, work_hours_employee_id=work_hours_employee_id, work_hours_object_id=work_hours_object_id, limit=limit, offset=offset)
        payload["organizations"] = payload["organization"]
        return payload

    organization_ids = list(
        db.scalars(
            select(ConstructiveCabinet.organization_id)
            .where(
                ConstructiveCabinet.user_id == user.id,
                ConstructiveCabinet.role == "CREATOR",
                ConstructiveCabinet.status == "ACTIVE",
            )
            .order_by(ConstructiveCabinet.sort_order, ConstructiveCabinet.created_at)
        ).all()
    )
    selected = visible_constructive_data(db, user, organization_id, include_work_hours=include_work_hours, work_hours_employee_id=work_hours_employee_id, work_hours_object_id=work_hours_object_id, limit=limit, offset=offset)
    summaries = [
        item
        for item_id in organization_ids
        for item in visible_constructive_data(db, user, item_id, include_work_hours=False, limit=1)["organization"]
    ]
    selected["organizations"] = summaries or selected["organization"]
    return selected
