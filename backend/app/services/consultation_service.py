"""Video room access and the doctor's view of a linked assessment."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.diagnosis.interface import DISCLAIMER, SessionState
from app.models.appointment import Appointment, AppointmentStatus, Consultation, ConsultType
from app.models.diagnosis import DiagnosisResult, DiagnosisSession, Symptom
from app.models.user import User, UserRole
from app.schemas.consultation import LinkedAssessmentOut, RoomOut
from app.services.booking_service import _as_utc, can_join_video


class NotAParticipant(Exception):
    pass


class RoomUnavailable(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class NoLinkedAssessment(Exception):
    pass


def _participant(db: Session, appointment_id: int, user: User) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None or user.id not in (appointment.patient_id, appointment.doctor_id):
        raise NotAParticipant
    return appointment


def open_room(db: Session, appointment_id: int, user: User) -> RoomOut:
    """Hand out the room name, but only to the two people in the appointment,
    only for a confirmed online appointment, and only inside the join window.

    The room name is random and never derived from the appointment id, so
    this endpoint is the only way to learn it.
    """
    appointment = _participant(db, appointment_id, user)

    if appointment.consult_type is not ConsultType.ONLINE:
        raise RoomUnavailable("This is an in-person appointment.")
    if appointment.status is not AppointmentStatus.CONFIRMED:
        raise RoomUnavailable("The doctor has not confirmed this appointment yet.")
    if not can_join_video(appointment):
        raise RoomUnavailable(
            "The video room opens 15 minutes before the appointment and closes an hour after."
        )
    if not appointment.video_room_name:
        raise RoomUnavailable("No video room was created for this appointment.")

    consultation = db.scalar(
        select(Consultation).where(Consultation.appointment_id == appointment.id)
    )
    if consultation is None:
        consultation = Consultation(appointment_id=appointment.id)
        db.add(consultation)
    if consultation.started_at is None:
        consultation.started_at = datetime.now(UTC)
    db.commit()

    settings = get_settings()
    base = settings.JITSI_BASE_URL.rstrip("/")
    doctor = db.get(User, appointment.doctor_id)
    patient = db.get(User, appointment.patient_id)
    is_doctor = user.role is UserRole.DOCTOR

    return RoomOut(
        room_name=appointment.video_room_name,
        jitsi_domain=urlparse(base).netloc,
        jitsi_url=f"{base}/{appointment.video_room_name}",
        display_name=user.full_name,
        subject=f"Consultation: {patient.full_name if patient else ''} with "
        f"{doctor.full_name if doctor else ''}",
        role="doctor" if is_doctor else "patient",
        valid_until=_as_utc(appointment.scheduled_start)
        + timedelta(minutes=settings.VIDEO_JOIN_MINUTES_AFTER),
    )


def end_consultation(
    db: Session, appointment_id: int, user: User, notes: str | None
) -> Consultation:
    appointment = _participant(db, appointment_id, user)
    consultation = db.scalar(
        select(Consultation).where(Consultation.appointment_id == appointment.id)
    )
    if consultation is None:
        consultation = Consultation(appointment_id=appointment.id)
        db.add(consultation)

    if consultation.ended_at is None:
        consultation.ended_at = datetime.now(UTC)
    # Only the doctor writes clinical notes.
    if notes is not None and user.id == appointment.doctor_id:
        consultation.doctor_notes = notes
    db.commit()
    db.refresh(consultation)
    return consultation


def linked_assessment(db: Session, appointment_id: int, user: User) -> LinkedAssessmentOut:
    """The transcript that led a patient to book, shown to their doctor.

    Doctor-only, and only the doctor on this appointment. The patient can
    already see their own assessment in their history.
    """
    appointment = _participant(db, appointment_id, user)
    if user.id != appointment.doctor_id:
        raise NotAParticipant
    if not appointment.diagnosis_session_id:
        raise NoLinkedAssessment

    session = db.get(DiagnosisSession, appointment.diagnosis_session_id)
    if session is None:
        raise NoLinkedAssessment

    result = db.scalar(select(DiagnosisResult).where(DiagnosisResult.session_id == session.id))
    labels = {code: name for code, name in db.execute(select(Symptom.code, Symptom.name))}
    state = SessionState.from_dict(session.state)

    return LinkedAssessmentOut(
        session_id=session.id,
        status=session.status.value,
        emergency_flagged=session.emergency_flagged,
        started_at=session.started_at,
        transcript=[{"role": m.role.value, "content": m.content} for m in session.messages],
        collected=[labels.get(code, code) for code in state.present_evidence],
        conditions=[
            {"name": item.condition.name, "score": float(item.score), "rationale": item.rationale}
            for item in (result.items if result else [])
        ],
        engine_type=result.engine_type if result else None,
        model_version=result.model_version if result else None,
        knowledge_base=result.knowledge_base if result else None,
        disclaimer=DISCLAIMER,
    )
