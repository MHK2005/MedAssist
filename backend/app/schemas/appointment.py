"""Appointment schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

ConsultTypeLiteral = Literal["in_person", "online"]
StatusLiteral = Literal["pending", "confirmed", "cancelled", "completed", "no_show"]


class AppointmentCreate(BaseModel):
    doctor_id: int
    scheduled_start: datetime
    consult_type: ConsultTypeLiteral
    reason: Annotated[str | None, Field(default=None, max_length=1000)]
    #: Carried through from an assessment, so the doctor can open the
    #: transcript that led the patient here.
    diagnosis_session_id: str | None = None


class AppointmentStatusUpdate(BaseModel):
    status: Literal["confirmed", "cancelled", "completed", "no_show"]


class AppointmentOut(BaseModel):
    id: int
    status: StatusLiteral
    consult_type: ConsultTypeLiteral
    scheduled_start: datetime
    scheduled_end: datetime
    reason: str | None
    fee_at_booking: Decimal | None
    diagnosis_session_id: str | None
    reviewed: bool = False

    patient_id: int
    patient_name: str
    doctor_id: int
    doctor_name: str
    doctor_specialty: str

    #: True only inside the join window, so the UI knows when to show the
    #: join button. The room name itself is issued by the Phase 6 endpoint.
    can_join_video: bool
