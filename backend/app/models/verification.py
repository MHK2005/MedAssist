"""Verification checks, audit trail, notifications, one-time tokens, reviews.

Kept apart from user.py so the account tables stay small. None of these
tables holds a secret in the clear: tokens are stored as hashes.
"""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PmdcRegistrationStatus(str, enum.Enum):
    VALID = "valid"
    EXPIRED = "expired"
    SUSPENDED = "suspended"
    INVALID = "invalid"  # no such registration number
    NOT_CHECKED = "not_checked"


class CheckResult(str, enum.Enum):
    PASSED = "passed"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"


class DoctorVerificationCheck(Base):
    """One recorded PMDC check.

    PMDC publishes no public API for third parties, so a check is done by an
    admin on the official PMDC website and recorded here with the evidence.
    The system never invents a result: `result` is computed from what the
    admin recorded, and anything incomplete is INCONCLUSIVE.
    """

    __tablename__ = "doctor_verification_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), index=True, nullable=False
    )
    checked_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(40), default="pmdc_website_manual", nullable=False)
    registration_status: Mapped[PmdcRegistrationStatus] = mapped_column(
        Enum(PmdcRegistrationStatus, name="pmdcregistrationstatus", native_enum=False,
             values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    official_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    official_qualifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    name_match: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    qualifications_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    specialty_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    identity_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    evidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[CheckResult] = mapped_column(
        Enum(CheckResult, name="checkresult", native_enum=False,
             values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    problems: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DoctorAuditLog(Base):
    """Every status decision: who, which doctor, from, to, why, when."""

    __tablename__ = "doctor_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), index=True, nullable=False
    )
    #: Null when the system or the doctor acted.
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor: Mapped[str] = mapped_column(String(10), default="admin", nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(String(200), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TokenPurpose(str, enum.Enum):
    EMAIL_VERIFY = "email_verify"
    PASSWORD_RESET = "password_reset"
    PHONE_OTP = "phone_otp"


class AuthToken(Base):
    """A one-time code or link token. Only its hash is stored."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    purpose: Mapped[TokenPurpose] = mapped_column(
        Enum(TokenPurpose, name="tokenpurpose", native_enum=False,
             values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DoctorReview(Base):
    """A patient's rating of a doctor. One per completed appointment."""

    __tablename__ = "doctor_reviews"
    __table_args__ = (UniqueConstraint("appointment_id", name="uq_review_appointment"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), index=True, nullable=False
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[int] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(600), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
