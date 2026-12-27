"""Where uploaded files live. One place, two backends.

disk      files under UPLOAD_DIR. Existing behaviour, used in development.
database  bytes in the stored_files table, always encrypted. The row is written in
          the same transaction as the record that points at it, so a record
          never exists without its file, and the host's disk is never used.

Keys look like "12/ab34.pdf" or "doctor_documents/7/cd56.enc".
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.models.stored_file import StoredFile


def _use_database() -> bool:
    return get_settings().STORAGE_BACKEND == "database"


def _root() -> Path:
    root = Path(get_settings().UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _disk_path(key: str) -> Path:
    path = (_root() / key).resolve()
    if _root() not in path.parents:
        raise ValueError("Invalid storage key.")
    return path


def put(db: Session, key: str, data: bytes, *, encrypted: bool) -> None:
    """Store bytes. `encrypted` says whether the caller already encrypted them.

    The database backend encrypts everything. The disk backend stores what it is given.
    """
    if _use_database():
        payload = data if encrypted else encrypt_bytes(data)
        existing = db.get(StoredFile, key)
        if existing:
            existing.data = payload
        else:
            db.add(StoredFile(key=key, data=payload))
        return
    path = _disk_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def get(db: Session, key: str, *, encrypted: bool) -> bytes | None:
    """Return the plain bytes, or None if the file is missing."""
    if _use_database():
        row = db.get(StoredFile, key)
        return decrypt_bytes(bytes(row.data)) if row else None
    path = _disk_path(key)
    if not path.exists():
        return None
    raw = path.read_bytes()
    return decrypt_bytes(raw) if encrypted else raw


def delete(db: Session, key: str) -> None:
    if _use_database():
        row = db.get(StoredFile, key)
        if row:
            db.delete(row)
        return
    _disk_path(key).unlink(missing_ok=True)
