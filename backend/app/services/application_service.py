"""Doctor application: documents, completeness, review status and the audit trail.

Status flow (Active is displayed as "Verified" and is the only public state):

    pending ──> under_review ──> active
       │            │  ▲            │
       │            ▼  │            ├──> suspended ──> under_review
       │       info_required        ├──> expired   ──> under_review
       ▼            │               └──> under_review (recheck / sensitive change)
    rejected <──────┘
       └──> pending (the doctor corrects the problem and resubmits)

A doctor becomes Active only when an admin approves AND the latest recorded
PMDC check passed (see pmdc_service). `DoctorProfile.is_verified` mirrors
`status == active`, is written only here, and is what search and booking read.

Every move writes one row to doctor_audit_logs (who, which doctor, from, to,
why, when) and notifies the doctor.
"""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, decrypt_text, encrypt_bytes
from app.models.doctor_document import (
    ALWAYS_REQUIRED,
    LOCKED_AFTER_VERIFICATION,
    RE_VERIFY_KINDS,
    DoctorDocument,
    DocumentKind,
)
from app.models.user import ApplicationStatus, DoctorProfile, User
from app.models.verification import CheckResult, DoctorAuditLog, DoctorVerificationCheck
from app.services import blob_store, notification_service, pmdc_service, record_service

audit = logging.getLogger("medassist.audit")

S = ApplicationStatus

#: Which moves an admin may make.
ADMIN_TRANSITIONS: dict[ApplicationStatus, set[ApplicationStatus]] = {
    S.PENDING: {S.UNDER_REVIEW, S.INFO_REQUIRED, S.REJECTED},
    S.UNDER_REVIEW: {S.VERIFIED, S.ACTIVE, S.INFO_REQUIRED, S.REJECTED, S.SUSPENDED},
    S.INFO_REQUIRED: {S.UNDER_REVIEW, S.REJECTED},
    S.VERIFIED: {S.ACTIVE, S.UNDER_REVIEW, S.REJECTED, S.SUSPENDED},
    S.ACTIVE: {S.UNDER_REVIEW, S.REJECTED, S.SUSPENDED, S.EXPIRED},
    S.SUSPENDED: {S.UNDER_REVIEW, S.REJECTED},
    S.EXPIRED: {S.UNDER_REVIEW, S.SUSPENDED, S.REJECTED},
    S.REJECTED: {S.PENDING},
}

#: Moves that need the admin to write a reason the doctor can read.
NEEDS_REASON = {S.REJECTED, S.INFO_REQUIRED, S.SUSPENDED}

#: States a doctor can resubmit from, once they have fixed the problem.
DOCTOR_RESUBMIT_FROM = {S.REJECTED, S.INFO_REQUIRED, S.EXPIRED}

NEEDS_COMPLETE = {S.UNDER_REVIEW, S.VERIFIED, S.ACTIVE}
PUBLIC_STATES = {S.ACTIVE}

#: Fields whose change on a verified doctor sends them back to review.
SENSITIVE_FIELDS = (
    "full_name", "license_number", "degree", "university", "graduation_year",
    "postgraduate_qualifications", "additional_certifications", "specialty",
    "additional_specialties",
)


class ApplicationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ApplicationIncomplete(ApplicationError):
    def __init__(self, missing: list[str]) -> None:
        super().__init__("The application is missing: " + ", ".join(missing) + ".")
        self.missing = missing


class ApprovalBlocked(ApplicationError):
    def __init__(self, blockers: list[str]) -> None:
        super().__init__("Cannot approve yet: " + " ".join(blockers))
        self.blockers = blockers


class DocumentNotFound(Exception):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


def _sync_visibility(profile: DoctorProfile) -> None:
    profile.is_verified = profile.application_status in PUBLIC_STATES


def log_event(
    db: Session, profile: DoctorProfile, action: str, *, actor: str = "admin",
    admin: User | None = None, previous: str | None = None, new: str | None = None,
    reason: str | None = None,
) -> None:
    """Add an audit row. The caller commits."""
    db.add(DoctorAuditLog(
        doctor_id=profile.user_id, admin_id=admin.id if admin else None, actor=actor,
        action=action, previous_status=previous, new_status=new, reason=reason,
        # Set here, not by the database, so ordering against checks keeps
        # microsecond precision.
        created_at=_now(),
    ))


def required_kinds(profile: DoctorProfile) -> list[DocumentKind]:
    kinds = list(ALWAYS_REQUIRED)
    if profile.specialty != "general_medicine":
        kinds.append(DocumentKind.SPECIALIZATION_CERTIFICATE)
    return kinds


def uploaded_kinds(db: Session, doctor_id: int) -> set[DocumentKind]:
    return set(db.scalars(
        select(DoctorDocument.kind).where(DoctorDocument.doctor_id == doctor_id)
    ))


def missing_documents(db: Session, profile: DoctorProfile) -> list[str]:
    have = uploaded_kinds(db, profile.user_id)
    return [kind.value for kind in required_kinds(profile) if kind not in have]


def _key(doctor_id: int, stored: str) -> str:
    return f"doctor_documents/{doctor_id}/{stored}"


def save_document(
    db: Session, profile: DoctorProfile, kind: DocumentKind, filename: str, content: bytes
) -> DoctorDocument:
    limit_mb = get_settings().MAX_UPLOAD_MB
    if not content:
        raise ApplicationError("The file is empty.")
    if len(content) > limit_mb * 1024 * 1024:
        raise ApplicationError(f"Files must be {limit_mb} MB or smaller.")

    detected = record_service.sniff(content[:8])
    if detected is None:
        raise ApplicationError("Only PDF, PNG and JPEG files are accepted.")
    mime, _ = detected
    if kind is DocumentKind.PROFILE_PICTURE and not mime.startswith("image/"):
        raise ApplicationError("The profile picture must be a PNG or JPEG image.")

    status = profile.application_status
    if kind in LOCKED_AFTER_VERIFICATION and status in (S.VERIFIED, S.ACTIVE):
        raise ApplicationError(
            "The degree cannot be changed after verification. Contact the administrator."
        )

    stored = f"{secrets.token_hex(16)}.enc"
    blob_store.put(db, _key(profile.user_id, stored), encrypt_bytes(content), encrypted=True)

    existing = db.scalar(
        select(DoctorDocument)
        .where(DoctorDocument.doctor_id == profile.user_id)
        .where(DoctorDocument.kind == kind)
    )
    old_key = _key(existing.doctor_id, existing.stored_filename) if existing else None
    if existing:
        existing.original_filename = Path(filename or "file").name[:255]
        existing.stored_filename = stored
        existing.mime_type = mime
        existing.size_bytes = len(content)
        existing.created_at = _now()
        document = existing
    else:
        document = DoctorDocument(
            doctor_id=profile.user_id, kind=kind,
            original_filename=Path(filename or "file").name[:255],
            stored_filename=stored, mime_type=mime, size_bytes=len(content),
        )
        db.add(document)

    # Replacing an identity or registration document on a verified doctor
    # sends the application back to review. They are hidden until rechecked.
    if kind in RE_VERIFY_KINDS and status in (S.VERIFIED, S.ACTIVE):
        profile.application_status = S.UNDER_REVIEW
        profile.reverify_reason = f"Replaced document: {kind.value}."
        _sync_visibility(profile)
        log_event(db, profile, "reverification_required", actor="system",
                  previous=status.value, new="under_review", reason=profile.reverify_reason)

    db.commit()
    if old_key is not None:
        blob_store.delete(db, old_key)
        db.commit()
    db.refresh(document)
    return document


def read_document(db: Session, doctor_id: int, kind: DocumentKind) -> tuple[bytes, str, str]:
    document = db.scalar(
        select(DoctorDocument)
        .where(DoctorDocument.doctor_id == doctor_id)
        .where(DoctorDocument.kind == kind)
    )
    if document is None:
        raise DocumentNotFound
    data = blob_store.get(db, _key(document.doctor_id, document.stored_filename), encrypted=True)
    if data is None:
        raise DocumentNotFound
    return data, document.mime_type, document.original_filename


def documents_out(db: Session, doctor_id: int) -> list[dict]:
    rows = db.scalars(select(DoctorDocument).where(DoctorDocument.doctor_id == doctor_id))
    return [
        {
            "kind": row.kind.value,
            "filename": row.original_filename,
            "size_bytes": row.size_bytes,
            "uploaded_at": row.created_at,
        }
        for row in rows
    ]


def doctor_view(db: Session, profile: DoctorProfile) -> dict:
    """What a doctor sees about their own application."""
    expire_overdue(db)
    db.refresh(profile)
    missing = missing_documents(db, profile)
    history = db.scalars(
        select(DoctorAuditLog).where(DoctorAuditLog.doctor_id == profile.user_id)
        .order_by(DoctorAuditLog.created_at.desc(), DoctorAuditLog.id.desc()).limit(20)
    )
    return {
        "status": profile.application_status.value,
        "is_public": profile.is_verified,
        "public_id": profile.public_id,
        "rejection_reason": profile.rejection_reason,
        "reverify_reason": profile.reverify_reason,
        "pmdc_valid_until": profile.pmdc_valid_until,
        "submitted_at": profile.submitted_at,
        "missing_documents": missing,
        "required_documents": [kind.value for kind in required_kinds(profile)],
        "documents": documents_out(db, profile.user_id),
        "complete": not missing,
        "can_resubmit": profile.application_status in DOCTOR_RESUBMIT_FROM,
        "history": [
            {"action": row.action, "previous_status": row.previous_status,
             "new_status": row.new_status, "reason": row.reason if row.actor == "admin" else None,
             "actor": row.actor, "at": row.created_at}
            for row in history
        ],
    }


def expire_overdue(db: Session) -> int:
    """Move Active doctors whose PMDC registration date has passed to Expired.

    Run before reads that depend on visibility, so a lapsed doctor drops out
    of search without waiting for an admin to notice.
    """
    today = date.today()
    rows = list(db.scalars(
        select(DoctorProfile)
        .where(DoctorProfile.application_status == S.ACTIVE)
        .where(DoctorProfile.pmdc_valid_until.is_not(None))
        .where(DoctorProfile.pmdc_valid_until < today)
    ))
    for profile in rows:
        profile.application_status = S.EXPIRED
        _sync_visibility(profile)
        log_event(db, profile, "registration_expired", actor="system",
                  previous="active", new="expired",
                  reason=f"PMDC registration valid until {profile.pmdc_valid_until} has passed.")
        notification_service.notify(
            db, profile.user_id, "PMDC registration expired",
            "Your profile is hidden until your registration is renewed and rechecked.",
            "/doctor/application")
        notification_service.notify_admins(
            db, "Doctor registration expired",
            f"{profile.public_id} PMDC registration has expired.", "/admin/dashboard")
    if rows:
        db.commit()
    return len(rows)


def approval_blockers(db: Session, profile: DoctorProfile) -> list[str]:
    """Everything that stops this doctor being approved right now."""
    blockers: list[str] = []
    missing = missing_documents(db, profile)
    if missing:
        blockers.append("Missing documents: " + ", ".join(missing) + ".")
    blockers += pmdc_service.readiness_problems(db, profile)
    return blockers


def set_status(
    db: Session,
    profile: DoctorProfile,
    new_status: ApplicationStatus,
    admin: User,
    reason: str | None = None,
    *,
    action: str | None = None,
) -> DoctorProfile:
    current = profile.application_status
    if new_status not in ADMIN_TRANSITIONS[current]:
        raise ApplicationError(
            f"An application cannot move from {current.value} to {new_status.value}."
        )

    if new_status in NEEDS_COMPLETE:
        missing = missing_documents(db, profile)
        if missing:
            raise ApplicationIncomplete(missing)

    # Only a passed PMDC check, recorded by an admin, makes a doctor public.
    if new_status in (S.VERIFIED, S.ACTIVE):
        blockers = approval_blockers(db, profile)
        if blockers:
            raise ApprovalBlocked(blockers)

    reason = (reason or "").strip()
    if new_status in NEEDS_REASON and len(reason) < 5:
        raise ApplicationError("Write a reason the doctor can read (at least 5 characters).")

    if new_status is S.REJECTED:
        profile.rejection_reason = reason[:1000]
    elif new_status in (S.INFO_REQUIRED, S.SUSPENDED):
        profile.rejection_reason = reason[:1000]
    else:
        profile.rejection_reason = None
    if new_status in (S.ACTIVE, S.VERIFIED):
        profile.reverify_reason = None

    profile.application_status = new_status
    profile.reviewed_by_id = admin.id
    profile.reviewed_at = _now()
    _sync_visibility(profile)

    log_event(db, profile, action or f"status_{new_status.value}", admin=admin,
              previous=current.value, new=new_status.value, reason=reason or None)
    notification_service.notify(
        db, profile.user_id, _NOTICE_TITLE[new_status],
        reason or _NOTICE_BODY[new_status], "/doctor/application")
    db.commit()
    audit.info("admin=%s moved doctor=%s %s -> %s", admin.id, profile.user_id,
               current.value, new_status.value)
    return profile


_NOTICE_TITLE = {
    S.PENDING: "Application resubmitted",
    S.UNDER_REVIEW: "Your application is under review",
    S.INFO_REQUIRED: "More information needed",
    S.VERIFIED: "Your credentials are verified",
    S.ACTIVE: "You are verified. Your profile is live",
    S.REJECTED: "Your application was not approved",
    S.SUSPENDED: "Your account was suspended",
    S.EXPIRED: "Your PMDC registration expired",
}
_NOTICE_BODY = {
    S.PENDING: "Your application is back in the review queue.",
    S.UNDER_REVIEW: "An administrator is checking your documents and PMDC registration.",
    S.INFO_REQUIRED: "Open your application to see what is needed.",
    S.VERIFIED: "The last step is activating your profile.",
    S.ACTIVE: "Patients can now find and book you.",
    S.REJECTED: "Open your application to see why.",
    S.SUSPENDED: "Your profile is hidden. Contact the administrator.",
    S.EXPIRED: "Renew your registration and resubmit your application.",
}


def record_pmdc_check(db: Session, profile: DoctorProfile, admin: User, data: dict) -> DoctorVerificationCheck:
    """Record a PMDC check and react to a bad result on a live doctor."""
    user = db.get(User, profile.user_id)
    check = pmdc_service.record_check(db, profile, user, admin, data)
    previous = profile.application_status

    # Recheck of a live doctor: a failed result takes them offline.
    if previous is S.ACTIVE and check.result is not CheckResult.PASSED:
        target = {"expired": S.EXPIRED, "suspended": S.SUSPENDED}.get(
            check.registration_status.value, S.UNDER_REVIEW)
        profile.application_status = target
        profile.rejection_reason = (check.problems or "")[:1000] or None
        _sync_visibility(profile)
        log_event(db, profile, "recheck_failed", admin=admin, previous=previous.value,
                  new=target.value, reason=check.problems)
        notification_service.notify(
            db, profile.user_id, _NOTICE_TITLE[target],
            check.problems or _NOTICE_BODY[target], "/doctor/application")
    else:
        log_event(db, profile, "pmdc_check", admin=admin, previous=previous.value,
                  new=previous.value, reason=f"{check.result.value}: {check.problems or 'no problems'}")
    db.commit()
    db.refresh(check)
    return check


def doctor_resubmit(db: Session, profile: DoctorProfile) -> DoctorProfile:
    """The doctor corrected the problem and asks for another look."""
    current = profile.application_status
    if current not in DOCTOR_RESUBMIT_FROM:
        raise ApplicationError(
            "Only a rejected, expired or information-required application can be resubmitted."
        )
    missing = missing_documents(db, profile)
    if missing:
        raise ApplicationIncomplete(missing)
    profile.application_status = S.PENDING
    profile.rejection_reason = None
    profile.submitted_at = _now()
    _sync_visibility(profile)
    log_event(db, profile, "resubmitted", actor="doctor", previous=current.value, new="pending")
    notification_service.notify_admins(
        db, "Application resubmitted",
        f"Doctor {profile.public_id} resubmitted their application.", "/admin/dashboard")
    notification_service.notify(
        db, profile.user_id, "Application resubmitted",
        "An administrator will review it again.", "/doctor/application")
    db.commit()
    return profile


# Kept for existing callers and tests.
resubmit = doctor_resubmit


def flag_sensitive_change(
    db: Session, profile: DoctorProfile, changed: list[str]
) -> bool:
    """A verification-sensitive field changed. Send a live doctor back to review.

    Returns True when the doctor was taken offline. Doctors who are not live
    keep their current status; the change is still logged.
    """
    reason = "Changed after verification: " + ", ".join(changed) + "."
    previous = profile.application_status
    log_event(db, profile, "sensitive_change", actor="doctor", previous=previous.value,
              new=previous.value, reason=reason)
    if previous not in (S.ACTIVE, S.VERIFIED):
        return False
    profile.application_status = S.UNDER_REVIEW
    profile.reverify_reason = reason
    _sync_visibility(profile)
    log_event(db, profile, "reverification_required", actor="system", previous=previous.value,
              new="under_review", reason=reason)
    notification_service.notify_admins(
        db, "Reverification required",
        f"Doctor {profile.public_id} changed credentials. {reason}", "/admin/dashboard")
    notification_service.notify(
        db, profile.user_id, "Reverification required",
        reason + " Your profile is hidden until an administrator rechecks it.",
        "/doctor/application")
    return True


def audit_trail(db: Session, doctor_id: int) -> list[dict]:
    rows = db.execute(
        select(DoctorAuditLog, User.full_name)
        .outerjoin(User, User.id == DoctorAuditLog.admin_id)
        .where(DoctorAuditLog.doctor_id == doctor_id)
        .order_by(DoctorAuditLog.created_at.desc(), DoctorAuditLog.id.desc())
    )
    return [
        {"admin_id": log.admin_id, "admin_name": name, "actor": log.actor, "action": log.action,
         "previous_status": log.previous_status, "new_status": log.new_status,
         "reason": log.reason, "at": log.created_at}
        for log, name in rows
    ]


def reveal_cnic(profile: DoctorProfile, admin: User) -> str | None:
    """Full CNIC, for an admin reviewing the application. Logged."""
    if not profile.cnic_encrypted:
        return None
    audit.info("admin=%s viewed the CNIC of doctor=%s", admin.id, profile.user_id)
    return decrypt_text(profile.cnic_encrypted)
