"""User account and the two role profiles.

The split is deliberate. `users` holds authentication and identity only.
Anything specific to being a patient or a doctor lives in its own table
keyed on the same id, so adding a doctor field never touches the login
path and a patient row carries no unused doctor columns.
"""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class UserRole(str, enum.Enum):
    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"


class ApplicationStatus(str, enum.Enum):
    """Where a doctor's application stands.

    Only ACTIVE doctors are public. `DoctorProfile.is_verified` mirrors
    `status == ACTIVE` and is kept in step by application_service, so the
    existing search and booking queries need no change.
    """

    PENDING = "pending"  # shown as "Submitted"
    UNDER_REVIEW = "under_review"
    INFO_REQUIRED = "info_required"  # the admin asked for more information
    VERIFIED = "verified"  # intermediate; Active is the public state
    REJECTED = "rejected"
    ACTIVE = "active"  # shown as "Verified": the only bookable state
    SUSPENDED = "suspended"
    EXPIRED = "expired"  # PMDC registration lapsed; reverification needed


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Stored lowercased by the service layer so the unique index is
    # genuinely case-insensitive without needing the citext extension.
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # native_enum=False stores a VARCHAR with a CHECK constraint instead of a
    # Postgres ENUM type. Adding a role later is then an ordinary migration
    # rather than an ALTER TYPE that cannot run inside a transaction.
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        index=True,
    )

    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    patient_profile: Mapped[PatientProfile | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )
    doctor_profile: Mapped[DoctorProfile | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
        foreign_keys="DoctorProfile.user_id",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email} role={self.role.value}>"


class PatientProfile(TimestampMixin, Base):
    __tablename__ = "patient_profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)

    user: Mapped[User] = relationship(back_populates="patient_profile")


class DoctorProfile(TimestampMixin, Base):
    __tablename__ = "doctor_profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    specialty: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    license_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    consultation_fee: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)

    # New doctors are invisible to patient-facing search until an admin
    # verifies the licence. Enforced in the Phase 4 query, not here.
    # Mirrors application_status == ACTIVE. Never set it directly.
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # `license_number` above is the PMDC registration number.
    application_status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, name="applicationstatus", native_enum=False,
             values_callable=lambda e: [m.value for m in e]),
        default=ApplicationStatus.PENDING,
        nullable=False,
        index=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Identity. The CNIC is stored encrypted; the blind index enforces one
    # CNIC per doctor without being able to read it.
    cnic_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    cnic_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    cnic_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)

    # Qualifications. Locked after approval; only an admin changes them.
    degree: Mapped[str | None] = mapped_column(String(8), nullable=True)
    university: Mapped[str | None] = mapped_column(String(160), nullable=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Practice details, all optional, editable by the doctor.
    hospital_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    clinic_address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    languages: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # Onboarding additions.
    #: Human-readable unique doctor ID, e.g. MA-000042.
    public_id: Mapped[str | None] = mapped_column(String(16), unique=True, nullable=True)
    postgraduate_qualifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    additional_certifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    additional_specialties: Mapped[str | None] = mapped_column(String(200), nullable=True)
    previous_affiliations: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: online | in_clinic | both
    consultation_type: Mapped[str | None] = mapped_column(String(12), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: Expiry date of the PMDC registration, from the last passed check.
    pmdc_valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    #: Set when a verification-sensitive field changed on a verified doctor.
    reverify_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship(
        back_populates="doctor_profile", foreign_keys=[user_id]
    )
