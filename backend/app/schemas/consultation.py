"""Video room and consultation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class RoomOut(BaseModel):
    room_name: str
    jitsi_domain: str
    jitsi_url: str
    display_name: str
    subject: str
    role: Literal["patient", "doctor"]
    valid_until: datetime


class EndConsultationIn(BaseModel):
    doctor_notes: Annotated[str | None, Field(default=None, max_length=5000)]


class ConsultationOut(BaseModel):
    appointment_id: int
    started_at: datetime | None
    ended_at: datetime | None
    doctor_notes: str | None


class LinkedAssessmentOut(BaseModel):
    """What a doctor sees of the assessment a patient booked from."""

    session_id: str
    status: str
    emergency_flagged: bool
    started_at: datetime
    transcript: list[dict[str, str]]
    collected: list[str]
    conditions: list[dict[str, object]]
    engine_type: str | None
    model_version: str | None
    knowledge_base: str | None
    disclaimer: str
