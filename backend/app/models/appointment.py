"""Doctor availability, appointments and consultations.

Design notes:

Availability is stored as a weekly template, not as individual slots. A
row says "Mondays, 09:00 to 13:00, 30 minute slots". Free slots are
computed on request by subtracting booked appointments from that template.
Storing every slot as a row gives you tens of thousands of rows, a
cleanup job, and a bug the first time a doctor changes their hours.

Double booking is prevented by a partial unique index on
(doctor_id, scheduled_start) over appointments that still hold the slot rather than by a check-then-insert in
Python. Two simultaneous requests for the last slot both pass any Python
check; only the database can settle it.
"""

from __future__ import annotations

import enum
import secrets
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin
from app.models.user import User


class ConsultType(str, enum.Enum):
    IN_PERSON = "in_person"
    ONLINE = "online"


class AvailabilityConsultType(str, enum.Enum):
    IN_PERSON = "in_person"
    ONLINE = "online"
    BOTH = "both"


class AppointmentStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


#: Statuses that still occupy a slot.
BLOCKING_STATUSES = (
    AppointmentStatus.PENDING,
    AppointmentStatus.CONFIRMED,
    AppointmentStatus.COMPLETED,
)


def _enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        values_callable=lambda e: [m.value for m in e],
    )


def generate_room_name() -> str:
    """Unguessable video room name.

    Never derived from the appointment id. Anyone who can count cannot
    walk into another consultation.
    """
    return secrets.token_urlsafe(24)


class DoctorAvailability(TimestampMixin, Base):
    __tablename__ = "doctor_availability"
    __table_args__ = (
        CheckConstraint("start_time < end_time", name="ck_availability_time_order"),
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_availability_weekday"),
        CheckConstraint("slot_minutes > 0", name="ck_availability_slot_minutes"),
        Index("ix_doctor_availability_doctor_weekday", "doctor_id", "weekday"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False
    )
    #: 0 is Monday, matching datetime.weekday().
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    consult_type: Mapped[AvailabilityConsultType] = mapped_column(
        _enum(AvailabilityConsultType, "availabilityconsulttype"),
        nullable=False,
        default=AvailabilityConsultType.BOTH,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Appointment(TimestampMixin, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        # The real defence against double booking. Partial, so a cancelled or
        # missed appointment frees its slot for somebody else. Must match
        # BLOCKING_STATUSES.
        Index(
            "uq_appointment_active_slot",
            "doctor_id",
            "scheduled_start",
            unique=True,
            sqlite_where=text("status IN ('pending', 'confirmed', 'completed')"),
            postgresql_where=text("status IN ('pending', 'confirmed', 'completed')"),
        ),
        Index("ix_appointments_doctor_start", "doctor_id", "scheduled_start"),
        Index("ix_appointments_patient_status", "patient_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False
    )

    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consult_type: Mapped[ConsultType] = mapped_column(
        _enum(ConsultType, "consulttype"), nullable=False
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        _enum(AppointmentStatus, "appointmentstatus"),
        nullable=False,
        default=AppointmentStatus.PENDING,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    fee_at_booking: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)

    #: Set when the patient arrives from an assessment. This is the link
    #: that turns the AI feature into part of the workflow rather than a
    #: separate demo: the doctor sees the transcript that led here.
    diagnosis_session_id: Mapped[str | None] = mapped_column(
        ForeignKey("diagnosis_sessions.id", ondelete="SET NULL"), nullable=True
    )

    #: Generated at booking for online consultations. Used in Phase 6.
    video_room_name: Mapped[str | None] = mapped_column(String(64), nullable=True)

    patient: Mapped[User] = relationship(foreign_keys=[patient_id])
    consultation: Mapped[Consultation | None] = relationship(
        back_populates="appointment", cascade="all, delete-orphan", uselist=False
    )


class Consultation(Base):
    """Record of an appointment that actually happened."""

    __tablename__ = "consultations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    appointment_id: Mapped[int] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    doctor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    appointment: Mapped[Appointment] = relationship(back_populates="consultation")
