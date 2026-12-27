"""Video consultation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.consultation import (
    ConsultationOut,
    EndConsultationIn,
    LinkedAssessmentOut,
    RoomOut,
)
from app.services import consultation_service as service

router = APIRouter(tags=["consultations"])


@router.post("/consultations/{appointment_id}/room", response_model=RoomOut)
def open_room(
    appointment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RoomOut:
    """Issue the video room to one of the two participants, inside the window."""
    try:
        return service.open_room(db, appointment_id, user)
    except service.NotAParticipant:
        raise HTTPException(status_code=404, detail="Appointment not found.") from None
    except service.RoomUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.reason) from None


@router.post("/consultations/{appointment_id}/end", response_model=ConsultationOut)
def end(
    appointment_id: int,
    payload: EndConsultationIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConsultationOut:
    try:
        consultation = service.end_consultation(db, appointment_id, user, payload.doctor_notes)
    except service.NotAParticipant:
        raise HTTPException(status_code=404, detail="Appointment not found.") from None
    return ConsultationOut(
        appointment_id=appointment_id,
        started_at=consultation.started_at,
        ended_at=consultation.ended_at,
        doctor_notes=consultation.doctor_notes,
    )


@router.get("/appointments/{appointment_id}/assessment", response_model=LinkedAssessmentOut)
def linked_assessment(
    appointment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LinkedAssessmentOut:
    """The AI assessment the patient booked from, for their doctor only."""
    try:
        return service.linked_assessment(db, appointment_id, user)
    except service.NotAParticipant:
        raise HTTPException(status_code=404, detail="Appointment not found.") from None
    except service.NoLinkedAssessment:
        raise HTTPException(
            status_code=404, detail="This appointment was not booked from an assessment."
        ) from None
