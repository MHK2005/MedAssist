"""In-app notifications for the signed-in user."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    rows = notification_service.list_for(db, user.id)
    return {
        "unread": sum(1 for row in rows if row.read_at is None),
        "items": [
            {"id": r.id, "title": r.title, "body": r.body, "link": r.link,
             "read": r.read_at is not None, "created_at": r.created_at}
            for r in rows
        ],
    }


@router.post("/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    notification_service.mark_read(db, user.id)
    return {"ok": True}


@router.post("/{notification_id}/read")
def read_one(
    notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict:
    # Scoped to the caller's own rows, so another user's id changes nothing.
    notification_service.mark_read(db, user.id, notification_id)
    return {"ok": True}
