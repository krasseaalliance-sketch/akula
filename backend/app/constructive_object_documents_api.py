from __future__ import annotations
from collections import defaultdict
from datetime import datetime
from urllib.parse import quote
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .api import current_user
from .constructive_access import constructive_role
from .constructive_object_documents import ConstructiveObjectDocumentStore
from .config import get_settings
from .db import get_db
from .models import (
    ConstructiveObject,
    ConstructiveObjectAssignment,
    ConstructiveObjectDocument,
    ConstructiveObjectDocumentVersion,
    ConstructiveOrganization,
    ConstructiveSpace,
    ConstructiveSpaceMember,
    User,
    new_id,
)

router = APIRouter(prefix="/api/constructive", tags=["constructive-object-documents"])

def _object(object_id: str, user: User, db: Session) -> ConstructiveObject:
    obj = db.get(ConstructiveObject, object_id)
    denied = HTTPException(status_code=404, detail="Object not found")
    if obj is None or obj.status != "ACTIVE":
        raise denied

    if obj.organization_id is None:
        if obj.space_id is None:
            raise denied
        membership = db.scalar(
            select(ConstructiveSpaceMember.id)
            .join(ConstructiveSpace, ConstructiveSpace.id == ConstructiveSpaceMember.space_id)
            .where(
                ConstructiveSpaceMember.space_id == obj.space_id,
                ConstructiveSpaceMember.user_id == user.id,
                ConstructiveSpaceMember.status == "ACTIVE",
                ConstructiveSpaceMember.role.in_({"CREATOR", "MASTER", "BRIGADIER", "WORKER"}),
                ConstructiveSpace.status == "ACTIVE",
            )
        )
        if membership is None:
            raise denied
        return obj

    organization = db.get(ConstructiveOrganization, obj.organization_id)
    if organization is None or organization.status != "ACTIVE" or (
        obj.space_id is not None and obj.space_id != organization.space_id
    ):
        raise denied
    role = constructive_role(db, user.id, organization.id)
    if role == "CREATOR":
        return obj
    if role not in {"MASTER", "BRIGADIER", "WORKER"}:
        raise denied

    roles = {"MASTER"} if role == "MASTER" else {"BRIGADIER", "WORKER"}
    conditions = [
        ConstructiveObjectAssignment.object_id == obj.id,
        ConstructiveObjectAssignment.organization_id == organization.id,
        ConstructiveObjectAssignment.user_id == user.id,
        ConstructiveObjectAssignment.status == "ACTIVE",
        ConstructiveObjectAssignment.role.in_(roles),
    ]
    if obj.space_id is not None:
        conditions.append(ConstructiveObjectAssignment.space_id == obj.space_id)
    if db.scalar(select(ConstructiveObjectAssignment.id).where(*conditions)) is None:
        raise denied
    return obj


def _write_allowed(obj: ConstructiveObject, user: User, db: Session) -> None:
    if not obj.organization_id or constructive_role(db, user.id, obj.organization_id) not in {"CREATOR", "MASTER"}:
        raise HTTPException(status_code=403, detail="Document changes require Creator or Master access")

def _store() -> ConstructiveObjectDocumentStore:
    settings = get_settings()
    return ConstructiveObjectDocumentStore(settings.constructive_documents_encryption_key, settings.constructive_documents_root)

def _payload(doc: ConstructiveObjectDocument, versions: list[ConstructiveObjectDocumentVersion]) -> dict:
    return {"id": doc.id, "display_name": doc.display_name, "category": doc.category, "created_at": doc.created_at.isoformat(), "versions": [{"id": v.id, "version_number": v.version_number, "original_filename": v.original_filename, "content_type": v.content_type, "byte_size": v.byte_size, "note": v.note, "uploaded_by": v.uploaded_by, "created_at": v.created_at.isoformat()} for v in versions]}

@router.get("/objects/{object_id}/documents")
def list_object_documents(object_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    obj = _object(object_id, user, db)
    docs = db.scalars(select(ConstructiveObjectDocument).where(ConstructiveObjectDocument.object_id == obj.id, ConstructiveObjectDocument.archived_at.is_(None)).order_by(ConstructiveObjectDocument.created_at.desc())).all()
    versions_by_document = defaultdict(list)
    if docs:
        versions = db.scalars(
            select(ConstructiveObjectDocumentVersion)
            .where(ConstructiveObjectDocumentVersion.document_id.in_([doc.id for doc in docs]))
            .order_by(ConstructiveObjectDocumentVersion.version_number.desc())
        )
        for version in versions:
            versions_by_document[version.document_id].append(version)
    return {"documents": [_payload(doc, versions_by_document[doc.id]) for doc in docs]}

@router.post("/objects/{object_id}/documents", status_code=201)
def upload_object_document(object_id: str, category: str = Form("ОВ, ВК и К"), file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    obj = _object(object_id, user, db)
    _write_allowed(obj, user, db)
    store = _store()
    stored = store.write(file.file)
    try:
        now = datetime.utcnow()
        doc = ConstructiveObjectDocument(
            id=new_id(),
            object_id=obj.id,
            organization_id=obj.organization_id,
            space_id=obj.space_id,
            display_name=file.filename or "Документ",
            category=category.strip() or "ОВ, ВК и К",
            created_by=user.id,
            created_at=now,
            updated_at=now,
        )
        ver = ConstructiveObjectDocumentVersion(
            id=new_id(),
            document_id=doc.id,
            version_number=1,
            storage_key=stored.storage_key,
            original_filename=file.filename or "document",
            content_type=file.content_type or "application/octet-stream",
            byte_size=stored.byte_size,
            plaintext_sha256=stored.plaintext_sha256,
            encryption_key_version=stored.encryption_key_version,
            encrypted_data_key=stored.data_encryption_key,
            wrapping_nonce=stored.wrapping_nonce,
            data_nonce=stored.data_nonce,
            uploaded_by=user.id,
            created_at=now,
        )
        db.add_all([doc, ver])
        db.commit()
    except Exception:
        try:
            db.rollback()
        finally:
            store.delete(stored.storage_key)
        raise
    return _payload(doc, [ver])

@router.get("/objects/{object_id}/documents/{document_id}/versions/{version_number}")
def download_object_document(object_id: str, document_id: str, version_number: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    obj = _object(object_id, user, db)
    doc = db.scalar(
        select(ConstructiveObjectDocument).where(
            ConstructiveObjectDocument.id == document_id,
            ConstructiveObjectDocument.object_id == obj.id,
            ConstructiveObjectDocument.archived_at.is_(None),
        )
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    ver = db.scalar(
        select(ConstructiveObjectDocumentVersion).where(
            ConstructiveObjectDocumentVersion.document_id == doc.id,
            ConstructiveObjectDocumentVersion.version_number == version_number,
        )
    )
    if ver is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    return Response(content=_store().read(ver), media_type=ver.content_type, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(ver.original_filename)}", "Cache-Control": "private, no-store"})

@router.post("/objects/{object_id}/documents/{document_id}/archive")
def archive_object_document(object_id: str, document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    obj = _object(object_id, user, db); _write_allowed(obj, user, db)
    doc = db.scalar(select(ConstructiveObjectDocument).where(ConstructiveObjectDocument.id == document_id, ConstructiveObjectDocument.object_id == obj.id, ConstructiveObjectDocument.archived_at.is_(None)))
    if doc is None: raise HTTPException(status_code=404, detail="Document not found")
    doc.archived_at = datetime.utcnow(); db.commit(); return {"archived": True, "id": doc.id}
