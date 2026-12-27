"""ORM models.

Every model module must be imported here. Alembic autogenerate reads
Base.metadata, and a model that is never imported produces an empty
migration with no warning.
"""

from app.models.appointment import (
    Appointment,
    AppointmentStatus,
    AvailabilityConsultType,
    ConsultType,
    Consultation,
    DoctorAvailability,
)
from app.models.diagnosis import (
    Condition,
    ConditionSymptom,
    DiagnosisMessage,
    DiagnosisResult,
    DiagnosisResultItem,
    DiagnosisSession,
    EvidenceType,
    KnowledgeSource,
    MessageRole,
    SessionStatus,
    Symptom,
    SymptomOption,
)
from app.models.doctor_document import DocumentKind, DoctorDocument
from app.models.verification import (
    AuthToken,
    CheckResult,
    DoctorAuditLog,
    DoctorReview,
    DoctorVerificationCheck,
    Notification,
    PmdcRegistrationStatus,
    TokenPurpose,
)
from app.models.record import MedicalRecord, RecordType
from app.models.stored_file import StoredFile
from app.models.user import (
    ApplicationStatus,
    DoctorProfile,
    PatientProfile,
    User,
    UserRole,
)

__all__ = [
    "AuthToken",
    "CheckResult",
    "DoctorAuditLog",
    "DoctorReview",
    "DoctorVerificationCheck",
    "Notification",
    "PmdcRegistrationStatus",
    "TokenPurpose",
    "ApplicationStatus",
    "DocumentKind",
    "DoctorDocument",
    "Appointment",
    "AppointmentStatus",
    "AvailabilityConsultType",
    "Condition",
    "ConditionSymptom",
    "DiagnosisMessage",
    "DiagnosisResult",
    "DiagnosisResultItem",
    "DiagnosisSession",
    "ConsultType",
    "Consultation",
    "DoctorAvailability",
    "DoctorProfile",
    "EvidenceType",
    "KnowledgeSource",
    "MedicalRecord",
    "MessageRole",
    "PatientProfile",
    "RecordType",
    "SessionStatus",
    "Symptom",
    "SymptomOption",
    "User",
    "UserRole",
]
