"""Appointment endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import get_current_user, require_patient
from app.models.appointment import Appointment, AppointmentStatus
from app.models.verification import DoctorReview
from app.models.user import DoctorProfile, User, UserRole
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentStatusUpdate,
)
from app.services import booking_service

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> AppointmentOut:
    """Book a slot. Patients only."""
    try:
        appointment = booking_service.book(db, user.id, payload)
    except booking_service.DoctorUnavailable:
        raise HTTPException(
            status_code=404, detail="That doctor is not available for booking."
        ) from None
    except booking_service.SlotNotOffered:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="That time is not offered. Pick a slot from the doctor's availability.",
        ) from None
    except booking_service.SlotUnavailable:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Someone booked that slot first. Please choose another time.",
        ) from None

    return booking_service.to_out(db, appointment)


@router.get("", response_model=list[AppointmentOut])
def list_mine(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AppointmentOut]:
    """Own appointments. Which side of the appointment depends on the role."""
    try:
        appointments = booking_service.list_for_user(db, user, status_filter)
    except ValueError:
        raise HTTPException(status_code=422, detail="Unknown status filter.") from None
    return [booking_service.to_out(db, appointment) for appointment in appointments]


@router.get("/{appointment_id}", response_model=AppointmentOut)
def get_one(
    appointment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AppointmentOut:
    try:
        appointment = booking_service.get_for_participant(db, appointment_id, user)
    except booking_service.AppointmentNotFound:
        raise HTTPException(status_code=404, detail="Appointment not found.") from None
    return booking_service.to_out(db, appointment)


@router.patch("/{appointment_id}/status", response_model=AppointmentOut)
def update_status(
    appointment_id: int,
    payload: AppointmentStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AppointmentOut:
    """Doctors move an appointment through its lifecycle.

    Patients cancel through DELETE instead, so there is no path for a
    patient to mark their own appointment completed.
    """
    try:
        appointment = booking_service.get_for_participant(db, appointment_id, user)
    except booking_service.AppointmentNotFound:
        raise HTTPException(status_code=404, detail="Appointment not found.") from None

    if user.role is not UserRole.DOCTOR or appointment.doctor_id != user.id:
        raise HTTPException(
            status_code=403, detail="Only the doctor for this appointment can change its status."
        )

    # A doctor who is not currently verified (pending, suspended, expired)
    # cannot take on appointments, whatever the slot says.
    profile = db.get(DoctorProfile, user.id)
    if payload.status == "confirmed" and (profile is None or not profile.is_verified):
        raise HTTPException(
            status_code=403,
            detail="Your account is not verified, so you cannot accept appointments.",
        )

    try:
        appointment = booking_service.set_status(
            db, appointment, AppointmentStatus(payload.status)
        )
    except booking_service.InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None

    return booking_service.to_out(db, appointment)


@router.delete("/{appointment_id}", response_model=AppointmentOut)
def cancel(
    appointment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> AppointmentOut:
    """Patient cancels their own appointment."""
    try:
        appointment = booking_service.get_for_participant(db, appointment_id, user)
    except booking_service.AppointmentNotFound:
        raise HTTPException(status_code=404, detail="Appointment not found.") from None

    if appointment.patient_id != user.id:
        raise HTTPException(status_code=403, detail="This is not your appointment.")

    try:
        appointment = booking_service.cancel_as_patient(db, appointment)
    except booking_service.InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None

    return booking_service.to_out(db, appointment)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=600)


@router.post("/{appointment_id}/review", status_code=status.HTTP_201_CREATED)
def review(
    appointment_id: int,
    payload: ReviewIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> dict:
    """Rate a doctor after a completed appointment. Once per appointment."""
    appointment = db.get(Appointment, appointment_id)
    # Someone else's appointment looks the same as one that does not exist.
    if appointment is None or appointment.patient_id != user.id:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appointment.status is not AppointmentStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="You can rate a doctor after the appointment is completed.")
    if db.scalar(select(DoctorReview.id).where(DoctorReview.appointment_id == appointment_id)):
        raise HTTPException(status_code=409, detail="You already rated this appointment.")
    db.add(DoctorReview(
        doctor_id=appointment.doctor_id, patient_id=user.id, appointment_id=appointment_id,
        rating=payload.rating, comment=(payload.comment or "").strip() or None,
    ))
    db.commit()
    return {"ok": True}
