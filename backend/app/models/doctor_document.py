"""Identity and credential documents a doctor uploads.

Files are encrypted before they are written. The stored name is random and
the original name is kept for display only. The folder is private: nothing
serves it directly, and the API releases a file only to the doctor who
owns it, to an admin, or (profile picture only) to the public once the
doctor is Active.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DocumentKind(str, enum.Enum):
    CNIC_FRONT = "cnic_front"
    CNIC_BACK = "cnic_back"
    PMDC_CERTIFICATE = "pmdc_certificate"
    DEGREE = "degree"
    PROFILE_PICTURE = "profile_picture"
    SPECIALIZATION_CERTIFICATE = "specialization_certificate"
    EXPERIENCE_CERTIFICATE = "experience_certificate"


#: Changing one of these on a verified doctor sends them back to review.
RE_VERIFY_KINDS = (
    DocumentKind.CNIC_FRONT,
    DocumentKind.CNIC_BACK,
    DocumentKind.PMDC_CERTIFICATE,
)

#: Cannot be replaced by the doctor once verified.
LOCKED_AFTER_VERIFICATION = (DocumentKind.DEGREE,)

ALWAYS_REQUIRED = (
    DocumentKind.CNIC_FRONT,
    DocumentKind.CNIC_BACK,
    DocumentKind.PMDC_CERTIFICATE,
    DocumentKind.DEGREE,
    DocumentKind.PROFILE_PICTURE,
)


class DoctorDocument(Base):
    __tablename__ = "doctor_documents"
    __table_args__ = (UniqueConstraint("doctor_id", "kind", name="uq_doctor_document_kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[DocumentKind] = mapped_column(
        Enum(DocumentKind, name="documentkind", native_enum=False,
             values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(60), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
