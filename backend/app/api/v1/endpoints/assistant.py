"""Conversational assistant. Patient-only; the doctor facts it states come from the database."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assistant import llm_client
from app.assistant.service import respond
from app.core.ratelimit import rate_limit
from app.db.session import get_db
from app.dependencies import require_patient
from app.models.user import User

router = APIRouter(prefix="/assistant", tags=["assistant"])


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatIn(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


class DoctorCardOut(BaseModel):
    id: int
    full_name: str
    specialty: str
    specialty_label: str
    city: str | None = None
    fee: float | None = None
    rating: float | None = None
    rating_count: int = 0
    online: bool = False
    in_person: bool = False


class ChatOut(BaseModel):
    reply: str
    doctors: list[DoctorCardOut] = []
    emergency: bool = False


class StatusOut(BaseModel):
    enabled: bool


@router.get("/status", response_model=StatusOut)
def assistant_status() -> StatusOut:
    return StatusOut(enabled=llm_client.configured())


@router.post("/chat", response_model=ChatOut, dependencies=[Depends(rate_limit("assistant", 30, 60))])
def chat(payload: ChatIn, db: Session = Depends(get_db), _: User = Depends(require_patient)) -> ChatOut:
    if payload.messages[-1].role != "user":
        raise HTTPException(status_code=422, detail="The last message must be from the patient.")
    if not llm_client.configured():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="The assistant is not switched on.")
    try:
        reply = respond(db, [m.model_dump() for m in payload.messages])
    except llm_client.LlmError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="The assistant is busy. Please try again in a moment.") from None
    return ChatOut(reply=reply.text, doctors=reply.doctors, emergency=reply.emergency)
