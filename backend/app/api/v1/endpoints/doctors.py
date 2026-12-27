"""Doctor directory, profile and availability endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import SPECIALTIES, SPECIALTY_LABELS
from app.db.session import get_db
from app.dependencies import require_doctor
from app.core.crypto import DecryptionError
from app.models.doctor_document import DocumentKind
from app.models.user import DoctorProfile, User
from app.models.verification import DoctorReview
from app.schemas.doctor import (
    AvailabilityOut,
    AvailabilityReplaceIn,
    DoctorProfileUpdate,
    DoctorSearchOut,
    DoctorSummaryOut,
    SlotsOut,
    validate_schedule,
)
from app.services import application_service, availability_service, doctor_service

router = APIRouter(prefix="/doctors", tags=["doctors"])


@router.get("/specialties", tags=["doctors"])
def list_specialties() -> list[dict[str, str]]:
    """The fixed specialty vocabulary, for filter dropdowns."""
    return [{"value": value, "label": SPECIALTY_LABELS[value]} for value in SPECIALTIES]


@router.get("", response_model=DoctorSearchOut)
def search(
    q: str | None = None,
    specialty: str | None = None,
    city: str | None = None,
    consult_type: str | None = Query(default=None, pattern="^(in_person|online)$"),
    max_fee: float | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> DoctorSearchOut:
    """Public doctor search. Unverified doctors never appear here."""
    items, total = doctor_service.search_doctors(
        db,
        q=q,
        specialty=specialty,
        city=city,
        consult_type=consult_type,
        max_fee=max_fee,
        page=page,
        page_size=page_size,
    )
    return DoctorSearchOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/me")
def my_profile(db: Session = Depends(get_db), user: User = Depends(require_doctor)) -> dict:
    return doctor_service.my_profile_view(db, user.id)


@router.patch("/me")
@router.put("/me")
def update_my_profile(
    payload: DoctorProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_doctor),
) -> dict:
    """Edit own profile. Verification status is not editable here by design.

    Changing the name, PMDC number, qualifications or specialty of a verified
    doctor sends the profile back to review (the response says so).
    """
    try:
        return doctor_service.update_own_profile(db, user.id, payload)
    except doctor_service.ProfileConflict as exc:
        raise HTTPException(status_code=409, detail=exc.message) from None


def _own_profile(db: Session, user: User) -> DoctorProfile:
    profile = db.get(DoctorProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor profile not found.")
    return profile


def _file_response(content: bytes, mime: str, filename: str) -> Response:
    safe = filename.replace('"', "").replace("\r", "").replace("\n", "")
    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": f'inline; filename="{safe}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/me/application")
@router.get("/me/verification-status")
def my_application(
    db: Session = Depends(get_db), user: User = Depends(require_doctor)
) -> dict:
    """Review status, what is missing, and which documents are uploaded."""
    return application_service.doctor_view(db, _own_profile(db, user))


@router.post("/me/application/resubmit")
def resubmit_application(
    db: Session = Depends(get_db), user: User = Depends(require_doctor)
) -> dict:
    profile = _own_profile(db, user)
    try:
        application_service.resubmit(db, profile)
    except application_service.ApplicationIncomplete as exc:
        raise HTTPException(status_code=409, detail=exc.message) from None
    except application_service.ApplicationError as exc:
        raise HTTPException(status_code=409, detail=exc.message) from None
    return application_service.doctor_view(db, profile)


@router.post("/me/documents/{kind}", status_code=status.HTTP_201_CREATED)
async def upload_document(
    kind: DocumentKind,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_doctor),
) -> dict:
    """Upload or replace one document. PDF, PNG or JPEG, encrypted at rest."""
    profile = _own_profile(db, user)
    limit = application_service.get_settings().MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    try:
        application_service.save_document(db, profile, kind, file.filename or "file", content)
    except application_service.ApplicationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from None
    return application_service.doctor_view(db, profile)


@router.get("/me/documents/{kind}")
def download_own_document(
    kind: DocumentKind,
    db: Session = Depends(get_db),
    user: User = Depends(require_doctor),
) -> Response:
    try:
        content, mime, name = application_service.read_document(db, user.id, kind)
    except (application_service.DocumentNotFound, DecryptionError):
        raise HTTPException(status_code=404, detail="Document not found.") from None
    return _file_response(content, mime, name)


@router.get("/{doctor_id}/reviews")
def doctor_reviews(doctor_id: int, db: Session = Depends(get_db)) -> dict:
    """Public. Only for a live doctor. Patient names are reduced to a first name."""
    try:
        doctor_service.get_doctor(db, doctor_id)
    except doctor_service.DoctorNotFound:
        raise HTTPException(status_code=404, detail="Doctor not found.") from None
    rows = db.execute(
        select(DoctorReview, User.full_name).join(User, User.id == DoctorReview.patient_id)
        .where(DoctorReview.doctor_id == doctor_id)
        .order_by(DoctorReview.created_at.desc(), DoctorReview.id.desc()).limit(30)
    )
    stats = doctor_service.rating_stats(db, [doctor_id]).get(doctor_id)
    return {
        "average": stats[0] if stats else None,
        "count": stats[1] if stats else 0,
        "items": [
            {"rating": r.rating, "comment": r.comment, "created_at": r.created_at,
             "patient": name.split()[0] if name else "Patient"}
            for r, name in rows
        ],
    }


@router.get("/me/availability", response_model=list[AvailabilityOut])
def my_availability(
    db: Session = Depends(get_db), user: User = Depends(require_doctor)
) -> list[AvailabilityOut]:
    return availability_service.list_availability(db, user.id)


@router.put("/me/availability", response_model=list[AvailabilityOut])
def replace_my_availability(
    payload: AvailabilityReplaceIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_doctor),
) -> list[AvailabilityOut]:
    """Replace the whole weekly template. Existing bookings are untouched."""
    profile = _own_profile(db, user)
    try:
        validate_schedule(payload.entries, profile.consultation_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return availability_service.replace_availability(db, user.id, payload)


@router.get("/{doctor_id}/photo")
def doctor_photo(doctor_id: int, db: Session = Depends(get_db)) -> Response:
    """Profile picture. Public, but only for an Active doctor."""
    try:
        doctor_service.get_doctor(db, doctor_id)
        content, mime, name = application_service.read_document(
            db, doctor_id, DocumentKind.PROFILE_PICTURE
        )
    except (doctor_service.DoctorNotFound, application_service.DocumentNotFound, DecryptionError):
        raise HTTPException(status_code=404, detail="Photo not found.") from None
    return _file_response(content, mime, name)


@router.get("/{doctor_id}", response_model=DoctorSummaryOut)
def get_one(doctor_id: int, db: Session = Depends(get_db)) -> DoctorSummaryOut:
    try:
        return doctor_service.get_doctor(db, doctor_id)
    except doctor_service.DoctorNotFound:
        raise HTTPException(status_code=404, detail="Doctor not found.") from None


@router.get("/{doctor_id}/availability", response_model=list[AvailabilityOut])
def get_availability(doctor_id: int, db: Session = Depends(get_db)) -> list[AvailabilityOut]:
    try:
        doctor_service.get_doctor(db, doctor_id)
    except doctor_service.DoctorNotFound:
        raise HTTPException(status_code=404, detail="Doctor not found.") from None
    return availability_service.list_availability(db, doctor_id)


@router.get("/{doctor_id}/slots", response_model=SlotsOut)
def get_slots(
    doctor_id: int,
    on: date = Query(alias="date"),
    consult_type: str | None = Query(default=None, pattern="^(in_person|online)$"),
    db: Session = Depends(get_db),
) -> SlotsOut:
    """Free slots for one day, computed from the template minus bookings."""
    try:
        doctor_service.get_doctor(db, doctor_id)
    except doctor_service.DoctorNotFound:
        raise HTTPException(status_code=404, detail="Doctor not found.") from None

    try:
        slots = availability_service.free_slots(db, doctor_id, on, consult_type)
    except availability_service.InvalidDateRange:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Pick a date between today and "
                f"{availability_service.MAX_BOOKING_DAYS} days from now."
            ),
        ) from None

    return SlotsOut(doctor_id=doctor_id, date=on, slots=slots)
