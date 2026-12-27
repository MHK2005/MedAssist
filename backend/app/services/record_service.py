"""Medical record storage and access control.

Who can see a record:
    the patient it belongs to, always
    a doctor, only while they share a pending, confirmed or completed
    appointment with that patient
    nobody else, including other doctors

The file type is checked from the file's first bytes, not from its name
or the Content-Type header, both of which the client controls.
"""

from __future__ import annotations

import secrets
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.appointment import BLOCKING_STATUSES, Appointment
from app.models.record import MedicalRecord, RecordType
from app.models.user import User, UserRole
from app.services import blob_store

SIGNATURES: dict[bytes, tuple[str, str]] = {
    b"%PDF": ("application/pdf", ".pdf"),
    b"\x89PNG": ("image/png", ".png"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
}


class InvalidFile(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class RecordNotFound(Exception):
    pass


def upload_root() -> Path:
    root = Path(get_settings().UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sniff(head: bytes) -> tuple[str, str] | None:
    for signature, kind in SIGNATURES.items():
        if head.startswith(signature):
            return kind
    return None


def doctor_can_see(db: Session, doctor_id: int, patient_id: int) -> bool:
    return db.scalar(
        select(Appointment.id)
        .where(Appointment.doctor_id == doctor_id)
        .where(Appointment.patient_id == patient_id)
        .where(Appointment.status.in_(BLOCKING_STATUSES))
        .limit(1)
    ) is not None


def save(
    db: Session, patient: User, title: str, record_type: str, filename: str, content: bytes
) -> MedicalRecord:
    limit = get_settings().MAX_UPLOAD_MB * 1024 * 1024
    if len(content) == 0:
        raise InvalidFile("The file is empty.")
    if len(content) > limit:
        raise InvalidFile(f"Files must be {get_settings().MAX_UPLOAD_MB} MB or smaller.")

    kind = sniff(content[:8])
    if kind is None:
        raise InvalidFile("Only PDF, PNG and JPEG files are accepted.")
    mime, extension = kind

    try:
        rtype = RecordType(record_type)
    except ValueError:
        raise InvalidFile("Unknown record type.") from None

    stored = f"{secrets.token_hex(16)}{extension}"
    blob_store.put(db, f"{patient.id}/{stored}", content, encrypted=False)

    record = MedicalRecord(
        patient_id=patient.id,
        uploaded_by_id=patient.id,
        title=title.strip()[:160] or "Untitled",
        record_type=rtype,
        original_filename=Path(filename or "file").name[:255],
        stored_filename=stored,
        mime_type=mime,
        size_bytes=len(content),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_for_patient(db: Session, patient_id: int) -> list[MedicalRecord]:
    return list(db.scalars(
        select(MedicalRecord)
        .where(MedicalRecord.patient_id == patient_id)
        .order_by(MedicalRecord.created_at.desc())
    ))


def get_readable(db: Session, record_id: int, user: User) -> MedicalRecord:
    record = db.get(MedicalRecord, record_id)
    if record is None:
        raise RecordNotFound
    if user.id == record.patient_id:
        return record
    if user.role is UserRole.DOCTOR and doctor_can_see(db, user.id, record.patient_id):
        return record
    # Same error as not found, so ids cannot be probed.
    raise RecordNotFound


def read_file(db: Session, record: MedicalRecord) -> bytes:
    data = blob_store.get(db, f"{record.patient_id}/{record.stored_filename}", encrypted=False)
    if data is None:
        raise RecordNotFound
    return data


def delete(db: Session, record_id: int, user: User) -> None:
    record = db.get(MedicalRecord, record_id)
    if record is None or record.patient_id != user.id:
        raise RecordNotFound
    key = f"{record.patient_id}/{record.stored_filename}"
    db.delete(record)
    blob_store.delete(db, key)
    db.commit()
