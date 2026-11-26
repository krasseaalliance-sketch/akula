"""Database-backed refresh sessions with single-use rotation."""

from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import hmac
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuthSession, User
from .security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_claims,
)

SESSION_TTL = timedelta(days=30)


@dataclass(frozen=True)
class TokenPair:
    session_id: str
    access_token: str
    refresh_token: str


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_tokens(db: Session, *, user_id: str, product: str) -> TokenPair:
    if product not in {"scout", "constructive"}:
        raise ValueError("unsupported product")
    session = AuthSession(
        user_id=user_id,
        product=product,
        refresh_token_hash=hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
        expires_at=datetime.utcnow() + SESSION_TTL,
    )
    db.add(session)
    db.flush()
    refresh_token = create_refresh_token(user_id, session.id, product)
    session.refresh_token_hash = _hash_token(refresh_token)
    db.flush()
    access_token = create_access_token(user_id, session_id=session.id, product=product)
    return TokenPair(session.id, access_token, refresh_token)


def rotate_refresh_token(db: Session, token: str, *, expected_product: str) -> TokenPair:
    claims = decode_refresh_claims(token)
    if claims is None or not claims.get("sid") or claims.get("product") != expected_product:
        raise ValueError("refresh token invalid or expired")
    session = db.scalar(select(AuthSession).where(AuthSession.id == claims["sid"]).with_for_update())
    now = datetime.utcnow()
    if (
        session is None
        or session.user_id != claims["sub"]
        or session.product != expected_product
        or session.revoked_at is not None
        or session.expires_at <= now
        or not hmac.compare_digest(session.refresh_token_hash, _hash_token(token))
    ):
        raise ValueError("refresh token invalid or expired")
    user = db.get(User, session.user_id)
    if user is None or user.status != "ACTIVE":
        session.revoked_at = now
        db.flush()
        raise ValueError("refresh token invalid or expired")
    new_refresh = create_refresh_token(user.id, session.id, session.product)
    session.refresh_token_hash = _hash_token(new_refresh)
    session.generation += 1
    session.rotated_at = now
    db.flush()
    access = create_access_token(user.id, session_id=session.id, product=session.product)
    return TokenPair(session.id, access, new_refresh)


def revoke_auth_session(db: Session, session_id: str) -> None:
    session = db.get(AuthSession, session_id)
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.utcnow()
        db.flush()


def revoke_user_sessions(db: Session, user_id: str) -> int:
    now = datetime.utcnow()
    sessions = list(db.scalars(select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))).all())
    for session in sessions:
        session.revoked_at = now
    db.flush()
    return len(sessions)


def get_active_session(db: Session, *, session_id: str, user_id: str, product: str) -> AuthSession | None:
    session = db.get(AuthSession, session_id)
    if (
        session is None
        or session.user_id != user_id
        or session.product != product
        or session.revoked_at is not None
        or session.expires_at <= datetime.utcnow()
    ):
        return None
    return session
