"""Admin endpoints: statistics and the doctor application review."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.crypto import DecryptionError
from app.dependencies import require_admin
from app.models.doctor_document import DocumentKind
from app.models.appointment import Appointment
from app.models.diagnosis import DiagnosisResult, DiagnosisSession
from app.models.record import MedicalRecord
from app.models.user import ApplicationStatus, DoctorProfile, User, UserRole
from app.models.verification import DoctorVerificationCheck, PmdcRegistrationStatus
from app.services import application_service, pmdc_service

router = APIRouter(prefix="/admin", tags=["admin"])


class StatusIn(BaseModel):
    status: ApplicationStatus
    reason: str | None = Field(default=None, max_length=1000)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class PmdcCheckIn(BaseModel):
    registration_status: PmdcRegistrationStatus
    official_name: str | None = Field(default=None, max_length=160)
    official_qualifications: str | None = Field(default=None, max_length=600)
    valid_until: date | None = None
    qualifications_confirmed: bool = False
    specialty_confirmed: bool = False
    identity_reviewed: bool = False
    evidence_reference: str | None = Field(default=None, max_length=300)
    evidence_note: str | None = Field(default=None, max_length=1000)


def _count(db: Session, query) -> int:
    return db.scalar(select(func.count()).select_from(query.subquery())) or 0


@router.get("/stats")
def stats(db: Session = Depends(get_db), _admin: User = Depends(require_admin)) -> dict:
    """Platform numbers for the admin dashboard. All counts, no patient data."""

    def grouped(column, model) -> dict[str, int]:
        return {
            (k.value if hasattr(k, "value") else str(k)): v
            for k, v in db.execute(select(column, func.count()).select_from(model).group_by(column))
        }

    return {
        "patients": _count(db, select(User.id).where(User.role == UserRole.PATIENT)),
        "doctors": _count(db, select(DoctorProfile.user_id)),
        "doctors_pending_verification": _count(
            db, select(DoctorProfile.user_id).where(DoctorProfile.is_verified.is_(False))
        ),
        "doctors_by_status": grouped(DoctorProfile.application_status, DoctorProfile),
        "appointments_by_status": grouped(Appointment.status, Appointment),
        "assessments_by_status": grouped(DiagnosisSession.status, DiagnosisSession),
        "assessments_escalated": _count(
            db, select(DiagnosisSession.id).where(DiagnosisSession.emergency_flagged.is_(True))
        ),
        "results_by_engine": grouped(DiagnosisResult.engine_type, DiagnosisResult),
        "medical_records": _count(db, select(MedicalRecord.id)),
    }


def _summary(db: Session, profile: DoctorProfile, user: User) -> dict:
    return {
        "id": profile.user_id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "specialty": profile.specialty,
        "license_number": profile.license_number,
        "city": profile.city,
        "status": profile.application_status.value,
        "is_verified": profile.is_verified,
        "cnic_last4": profile.cnic_last4,
        "public_id": profile.public_id,
        "degree": profile.degree,
        "postgraduate_qualifications": profile.postgraduate_qualifications,
        "missing_documents": application_service.missing_documents(db, profile),
        "documents_complete": not application_service.missing_documents(db, profile),
        "submitted_at": profile.submitted_at,
        "registered_at": user.created_at,
        "reverify_reason": profile.reverify_reason,
        "latest_check": _check_out(pmdc_service.latest_check(db, profile.user_id)),
    }


def _check_out(check) -> dict | None:
    if check is None:
        return None
    return {
        "id": check.id, "result": check.result.value,
        "registration_status": check.registration_status.value,
        "official_name": check.official_name,
        "official_qualifications": check.official_qualifications,
        "valid_until": check.valid_until, "name_match": check.name_match,
        "qualifications_confirmed": check.qualifications_confirmed,
        "specialty_confirmed": check.specialty_confirmed,
        "identity_reviewed": check.identity_reviewed,
        "evidence_reference": check.evidence_reference, "evidence_note": check.evidence_note,
        "problems": check.problems, "checked_at": check.checked_at,
        "checked_by_id": check.checked_by_id, "source": check.source,
    }


def _get(db: Session, doctor_id: int) -> tuple[DoctorProfile, User]:
    profile = db.get(DoctorProfile, doctor_id)
    user = db.get(User, doctor_id)
    if profile is None or user is None:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    return profile, user


@router.get("/doctors")
def doctors(
    status: str = Query(default="needs_review", pattern="^(needs_review|all|pending|under_review|info_required|verified|rejected|active|suspended|expired)$"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[dict]:
    """Applications. `needs_review` is everything an admin still has to act on."""
    application_service.expire_overdue(db)
    query = select(DoctorProfile, User).join(User, User.id == DoctorProfile.user_id)
    if status == "needs_review":
        query = query.where(DoctorProfile.application_status.in_([
            ApplicationStatus.PENDING, ApplicationStatus.UNDER_REVIEW, ApplicationStatus.VERIFIED,
            ApplicationStatus.EXPIRED,
        ]))
    elif status != "all":
        query = query.where(DoctorProfile.application_status == ApplicationStatus(status))

    return [
        _summary(db, profile, user)
        for profile, user in db.execute(query.order_by(User.created_at.desc()))
    ]


@router.get("/doctors/{doctor_id}")
def doctor_detail(
    doctor_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict:
    """Everything the reviewer needs, including the full CNIC. Access is logged."""
    profile, user = _get(db, doctor_id)
    try:
        cnic = application_service.reveal_cnic(profile, admin)
    except DecryptionError:
        cnic = None
    return {
        **_summary(db, profile, user),
        "cnic": cnic,
        "degree": profile.degree,
        "university": profile.university,
        "graduation_year": profile.graduation_year,
        "experience_years": profile.experience_years,
        "consultation_fee": profile.consultation_fee,
        "hospital_name": profile.hospital_name,
        "clinic_address": profile.clinic_address,
        "languages": profile.languages,
        "bio": profile.bio,
        "rejection_reason": profile.rejection_reason,
        "reviewed_at": profile.reviewed_at,
        "additional_certifications": profile.additional_certifications,
        "additional_specialties": profile.additional_specialties,
        "previous_affiliations": profile.previous_affiliations,
        "consultation_type": profile.consultation_type,
        "email_verified": user.email_verified_at is not None,
        "phone_verified": user.phone_verified_at is not None,
        "consent_given_at": profile.consent_given_at,
        "pmdc_valid_until": profile.pmdc_valid_until,
        "pmdc_website": pmdc_service.PMDC_URL,
        "approval_blockers": application_service.approval_blockers(db, profile),
        "checks": [_check_out(c) for c in db.scalars(
            select(DoctorVerificationCheck).where(DoctorVerificationCheck.doctor_id == doctor_id)
            .order_by(DoctorVerificationCheck.checked_at.desc(), DoctorVerificationCheck.id.desc()))],
        "audit": application_service.audit_trail(db, doctor_id),
        "required_documents": [k.value for k in application_service.required_kinds(profile)],
        "documents": application_service.documents_out(db, doctor_id),
        "allowed_next": sorted(
            s.value for s in application_service.ADMIN_TRANSITIONS[profile.application_status]
        ),
    }


@router.get("/doctors/{doctor_id}/documents/{kind}")
def doctor_document(
    doctor_id: int,
    kind: DocumentKind,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Response:
    _get(db, doctor_id)
    try:
        content, mime, name = application_service.read_document(db, doctor_id, kind)
    except (application_service.DocumentNotFound, DecryptionError):
        raise HTTPException(status_code=404, detail="Document not found.") from None
    application_service.audit.info(
        "admin=%s viewed %s of doctor=%s", admin.id, kind.value, doctor_id
    )
    safe = name.replace('"', "")
    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": f'inline; filename="{safe}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _apply(db, profile, user, new_status, admin, reason=None, action=None) -> dict:
    try:
        application_service.set_status(db, profile, new_status, admin, reason, action=action)
    except application_service.ApplicationIncomplete as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": exc.message, "missing_documents": exc.missing},
        ) from None
    except application_service.ApprovalBlocked as exc:
        raise HTTPException(
            status_code=409, detail={"message": exc.message, "blockers": exc.blockers}
        ) from None
    except application_service.ApplicationError as exc:
        raise HTTPException(status_code=409, detail=exc.message) from None
    return _summary(db, profile, user)


@router.patch("/doctors/{doctor_id}/status")
def set_status(
    doctor_id: int,
    payload: StatusIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Move an application through review. Active is the only public state."""
    profile, user = _get(db, doctor_id)
    return _apply(db, profile, user, payload.status, admin, payload.reason)


@router.post("/doctors/{doctor_id}/pmdc-check")
def pmdc_check(
    doctor_id: int,
    payload: PmdcCheckIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Record the result of looking the doctor up on the official PMDC website.

    The result (passed, failed, inconclusive) is computed from what is
    recorded, never taken on trust. A recheck of a live doctor that does not
    pass takes them offline.
    """
    profile, user = _get(db, doctor_id)
    application_service.record_pmdc_check(db, profile, admin, payload.model_dump())
    return doctor_detail(doctor_id, db, admin)


@router.post("/doctors/{doctor_id}/approve")
def approve(
    doctor_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict:
    """Approve: needs complete documents and a passed PMDC check. Makes the doctor Active."""
    profile, user = _get(db, doctor_id)
    return _apply(db, profile, user, ApplicationStatus.ACTIVE, admin, None, "approved")


@router.post("/doctors/{doctor_id}/reject")
def reject(
    doctor_id: int, payload: ReasonIn, db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    profile, user = _get(db, doctor_id)
    return _apply(db, profile, user, ApplicationStatus.REJECTED, admin, payload.reason, "rejected")


@router.post("/doctors/{doctor_id}/request-info")
def request_info(
    doctor_id: int, payload: ReasonIn, db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    profile, user = _get(db, doctor_id)
    return _apply(db, profile, user, ApplicationStatus.INFO_REQUIRED, admin, payload.reason,
                  "info_requested")


@router.post("/doctors/{doctor_id}/suspend")
def suspend(
    doctor_id: int, payload: ReasonIn, db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    profile, user = _get(db, doctor_id)
    return _apply(db, profile, user, ApplicationStatus.SUSPENDED, admin, payload.reason, "suspended")


@router.post("/doctors/{doctor_id}/start-review")
def start_review(
    doctor_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict:
    profile, user = _get(db, doctor_id)
    return _apply(db, profile, user, ApplicationStatus.UNDER_REVIEW, admin, None, "review_started")
