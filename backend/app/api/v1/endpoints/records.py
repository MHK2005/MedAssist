"""Medical record endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from urllib.parse import quote
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.dependencies import get_current_user, require_doctor, require_patient
from app.models.user import User
from app.schemas.record import RecordOut
from app.services import record_service as service

router = APIRouter(prefix="/records", tags=["records"])


def _out(record) -> RecordOut:
    return RecordOut(
        id=record.id,
        patient_id=record.patient_id,
        title=record.title,
        record_type=record.record_type.value,
        original_filename=record.original_filename,
        mime_type=record.mime_type,
        size_bytes=record.size_bytes,
        created_at=record.created_at,
    )


@router.post("", response_model=RecordOut, status_code=status.HTTP_201_CREATED)
async def upload(
    title: str = Form(..., max_length=160),
    record_type: str = Form("other"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> RecordOut:
    # Read one byte past the limit so an oversized file is detected without
    # reading all of it into memory.
    limit = get_settings().MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    try:
        record = service.save(db, user, title, record_type, file.filename or "file", content)
    except service.InvalidFile as exc:
        raise HTTPException(status_code=422, detail=exc.reason) from None
    return _out(record)


@router.get("", response_model=list[RecordOut])
def list_mine(
    db: Session = Depends(get_db), user: User = Depends(require_patient)
) -> list[RecordOut]:
    return [_out(r) for r in service.list_for_patient(db, user.id)]


@router.get("/patient/{patient_id}", response_model=list[RecordOut])
def list_for_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_doctor),
) -> list[RecordOut]:
    """A doctor viewing a patient's records. Needs a shared appointment."""
    if not service.doctor_can_see(db, user.id, patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    return [_out(r) for r in service.list_for_patient(db, patient_id)]


@router.get("/{record_id}/download")
def download(
    record_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    try:
        record = service.get_readable(db, record_id, user)
    except service.RecordNotFound:
        raise HTTPException(status_code=404, detail="Record not found.") from None
    try:
        content = service.read_file(db, record)
    except service.RecordNotFound:
        raise HTTPException(status_code=404, detail="The file is missing from storage.") from None
    return Response(
        content,
        media_type=record.mime_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(record.original_filename)}"},
    )


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(
    record_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> None:
    try:
        service.delete(db, record_id, user)
    except service.RecordNotFound:
        raise HTTPException(status_code=404, detail="Record not found.") from None
