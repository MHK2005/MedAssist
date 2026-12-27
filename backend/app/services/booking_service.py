"""Appointment booking and lifecycle."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.appointment import (
    BLOCKING_STATUSES,
    Appointment,
    AppointmentStatus,
    ConsultType,
    generate_room_name,
)
from app.models.diagnosis import DiagnosisSession
from app.models.user import DoctorProfile, User, UserRole
from app.models.verification import DoctorReview
from app.schemas.appointment import AppointmentCreate, AppointmentOut
from app.services import availability_service


#: Which transitions a doctor may make, keyed by current status.
ALLOWED_TRANSITIONS: dict[AppointmentStatus, set[AppointmentStatus]] = {
    AppointmentStatus.PENDING: {AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED},
    AppointmentStatus.CONFIRMED: {
        AppointmentStatus.COMPLETED,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.CANCELLED: set(),
    AppointmentStatus.COMPLETED: set(),
    AppointmentStatus.NO_SHOW: set(),
}


class SlotUnavailable(Exception):
    pass


class SlotNotOffered(Exception):
    pass


class DoctorUnavailable(Exception):
    pass


class AppointmentNotFound(Exception):
    pass


class InvalidTransition(Exception):
    pass


def _as_utc(value: datetime) -> datetime:
    """SQLite gives back naive datetimes. Normalise before comparing."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def can_join_video(appointment: Appointment) -> bool:
    if appointment.consult_type is not ConsultType.ONLINE:
        return False
    if appointment.status is not AppointmentStatus.CONFIRMED:
        return False

    settings = get_settings()
    now = datetime.now(UTC)
    start = _as_utc(appointment.scheduled_start)
    return (
        start - timedelta(minutes=settings.VIDEO_JOIN_MINUTES_BEFORE)
        <= now
        <= start + timedelta(minutes=settings.VIDEO_JOIN_MINUTES_AFTER)
    )


def to_out(db: Session, appointment: Appointment) -> AppointmentOut:
    patient = db.get(User, appointment.patient_id)
    doctor_user = db.get(User, appointment.doctor_id)
    doctor_profile = db.get(DoctorProfile, appointment.doctor_id)

    return AppointmentOut(
        id=appointment.id,
        status=appointment.status.value,
        consult_type=appointment.consult_type.value,
        scheduled_start=_as_utc(appointment.scheduled_start),
        scheduled_end=_as_utc(appointment.scheduled_end),
        reason=appointment.reason,
        fee_at_booking=appointment.fee_at_booking,
        diagnosis_session_id=appointment.diagnosis_session_id,
        reviewed=db.scalar(select(DoctorReview.id).where(DoctorReview.appointment_id == appointment.id)) is not None,
        patient_id=appointment.patient_id,
        patient_name=patient.full_name if patient else "Unknown",
        doctor_id=appointment.doctor_id,
        doctor_name=doctor_user.full_name if doctor_user else "Unknown",
        doctor_specialty=doctor_profile.specialty if doctor_profile else "",
        can_join_video=can_join_video(appointment),
    )


def book(db: Session, patient_id: int, data: AppointmentCreate) -> Appointment:
    start = _as_utc(data.scheduled_start)

    profile = db.get(DoctorProfile, data.doctor_id)
    doctor_user = db.get(User, data.doctor_id)
    if profile is None or doctor_user is None or not profile.is_verified or not doctor_user.is_active:
        raise DoctorUnavailable

    # The slot must exist in the doctor's template and still be free.
    # Checked against the same function the UI reads, so the list a patient
    # sees and the list the API accepts cannot drift apart.
    local_date = start.astimezone(availability_service.clinic_tz()).date()
    try:
        offered = availability_service.free_slots(
            db, data.doctor_id, local_date, data.consult_type
        )
    except availability_service.InvalidDateRange:
        raise SlotNotOffered from None
    if not any(_as_utc(slot.start) == start for slot in offered):
        # A slot that exists in the template but is already taken is a
        # conflict (409), not a malformed request (422).
        already_taken = db.scalar(
            select(Appointment.id)
            .where(Appointment.doctor_id == data.doctor_id)
            .where(Appointment.scheduled_start == start)
            .where(Appointment.status.in_(BLOCKING_STATUSES))
        )
        if already_taken is not None:
            raise SlotUnavailable
        raise SlotNotOffered

    minutes = availability_service.slot_length_for(db, data.doctor_id, start) or 30

    session_id = data.diagnosis_session_id
    if session_id is not None:
        # Only the patient's own assessment may be attached.
        session = db.get(DiagnosisSession, session_id)
        if session is None or session.patient_id != patient_id:
            session_id = None

    appointment = Appointment(
        patient_id=patient_id,
        doctor_id=data.doctor_id,
        scheduled_start=start,
        scheduled_end=start + timedelta(minutes=minutes),
        consult_type=ConsultType(data.consult_type),
        status=AppointmentStatus.PENDING,
        reason=data.reason,
        fee_at_booking=profile.consultation_fee,
        diagnosis_session_id=session_id,
        video_room_name=(
            generate_room_name() if data.consult_type == ConsultType.ONLINE.value else None
        ),
    )
    db.add(appointment)

    try:
        db.commit()
    except IntegrityError as exc:
        # Two requests raced for the last slot. The unique constraint on
        # (doctor_id, scheduled_start) settled it; this one lost.
        db.rollback()
        raise SlotUnavailable from exc

    db.refresh(appointment)
    return appointment


def get_for_participant(db: Session, appointment_id: int, user: User) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentNotFound

    is_participant = user.id in (appointment.patient_id, appointment.doctor_id)
    if not is_participant and user.role is not UserRole.ADMIN:
        # Same error as not-found, so the API does not confirm that an id
        # belongs to somebody else.
        raise AppointmentNotFound

    return appointment


def list_for_user(db: Session, user: User, status: str | None = None) -> list[Appointment]:
    query = select(Appointment)

    if user.role is UserRole.PATIENT:
        query = query.where(Appointment.patient_id == user.id)
    elif user.role is UserRole.DOCTOR:
        query = query.where(Appointment.doctor_id == user.id)
    else:
        query = query.where(
            or_(Appointment.patient_id == user.id, Appointment.doctor_id == user.id)
        )

    if status:
        query = query.where(Appointment.status == AppointmentStatus(status))

    return list(db.scalars(query.order_by(Appointment.scheduled_start.desc())))


def set_status(
    db: Session, appointment: Appointment, new_status: AppointmentStatus
) -> Appointment:
    if new_status not in ALLOWED_TRANSITIONS[appointment.status]:
        raise InvalidTransition(
            f"Cannot move an appointment from {appointment.status.value} to {new_status.value}."
        )

    appointment.status = new_status
    db.commit()
    db.refresh(appointment)
    return appointment


def cancel_as_patient(db: Session, appointment: Appointment) -> Appointment:
    if appointment.status in (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW):
        raise InvalidTransition("A finished appointment cannot be cancelled.")
    if appointment.status is AppointmentStatus.CANCELLED:
        return appointment

    appointment.status = AppointmentStatus.CANCELLED
    db.commit()
    db.refresh(appointment)
    return appointment
