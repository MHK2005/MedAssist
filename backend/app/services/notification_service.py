"""In-app notifications."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.verification import Notification


def notify(db: Session, user_id: int, title: str, body: str, link: str | None = None) -> None:
    """Add a notification. The caller commits."""
    db.add(Notification(user_id=user_id, title=title[:160], body=body, link=link))


def notify_admins(db: Session, title: str, body: str, link: str | None = None) -> None:
    for admin_id in db.scalars(
        select(User.id).where(User.role == UserRole.ADMIN).where(User.is_active.is_(True))
    ):
        notify(db, admin_id, title, body, link)


def list_for(db: Session, user_id: int, limit: int = 30) -> list[Notification]:
    return list(db.scalars(
        select(Notification).where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)
    ))


def mark_read(db: Session, user_id: int, notification_id: int | None = None) -> None:
    query = (
        update(Notification)
        .where(Notification.user_id == user_id)
        .where(Notification.read_at.is_(None))
    )
    if notification_id is not None:
        query = query.where(Notification.id == notification_id)
    db.execute(query.values(read_at=datetime.now(UTC)))
    db.commit()
