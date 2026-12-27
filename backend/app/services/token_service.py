"""One-time tokens: email verification, password reset, phone OTP.

Only a hash is stored, so a database leak does not hand out working links.
A token is single-use, expires, and an OTP locks after a few wrong guesses.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User
from app.models.verification import AuthToken, TokenPurpose

LIFETIME = {
    TokenPurpose.EMAIL_VERIFY: timedelta(hours=24),
    TokenPurpose.PASSWORD_RESET: timedelta(hours=1),
    TokenPurpose.PHONE_OTP: timedelta(minutes=10),
}
MAX_OTP_ATTEMPTS = 5


def _hash(raw: str) -> str:
    return hmac.new(get_settings().JWT_SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def issue(db: Session, user: User, purpose: TokenPurpose) -> str:
    """Create a token, voiding earlier unused ones of the same purpose."""
    for old in db.scalars(
        select(AuthToken).where(AuthToken.user_id == user.id)
        .where(AuthToken.purpose == purpose).where(AuthToken.used_at.is_(None))
    ):
        old.used_at = _now()
    raw = f"{secrets.randbelow(10**6):06d}" if purpose is TokenPurpose.PHONE_OTP \
        else secrets.token_urlsafe(32)
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=_hash(raw),
                     expires_at=_now() + LIFETIME[purpose]))
    db.commit()
    return raw


def consume(db: Session, purpose: TokenPurpose, raw: str, user: User | None = None) -> User | None:
    """The user a valid token belongs to, or None. Marks it used."""
    query = select(AuthToken).where(AuthToken.purpose == purpose).where(AuthToken.used_at.is_(None))
    if purpose is TokenPurpose.PHONE_OTP:
        if user is None:
            return None
        row = db.scalar(query.where(AuthToken.user_id == user.id)
                        .order_by(AuthToken.id.desc()))
        if row is None or _aware(row.expires_at) < _now() or row.attempts >= MAX_OTP_ATTEMPTS:
            return None
        if not hmac.compare_digest(row.token_hash, _hash(raw)):
            row.attempts += 1
            db.commit()
            return None
    else:
        row = db.scalar(query.where(AuthToken.token_hash == _hash(raw)))
        if row is None or _aware(row.expires_at) < _now():
            return None
    row.used_at = _now()
    owner = db.get(User, row.user_id)
    db.commit()
    return owner
