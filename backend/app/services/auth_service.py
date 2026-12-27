"""Registration and login logic.

Kept out of the router so the rules are testable without HTTP and so the
router stays about status codes and shapes.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.crypto import blind_index, encrypt_text
from app.core.security import hash_password, verify_password
from app.models.appointment import AvailabilityConsultType, DoctorAvailability
from app.models.user import ApplicationStatus, DoctorProfile, PatientProfile, User, UserRole
from app.schemas.auth import DoctorRegisterRequest, PatientRegisterRequest
from app.services import application_service, notification_service


class EmailAlreadyRegistered(Exception):
    pass


class LicenseAlreadyRegistered(Exception):
    pass


class CnicAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InactiveAccount(Exception):
    pass


def normalise_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalise_email(email)))


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def register_patient(db: Session, data: PatientRegisterRequest) -> User:
    user = User(
        email=normalise_email(data.email),
        password_hash=hash_password(data.password),
        role=UserRole.PATIENT,
        full_name=data.full_name.strip(),
        phone=data.phone,
    )
    user.patient_profile = PatientProfile(
        date_of_birth=data.date_of_birth,
        gender=data.gender,
        city=data.city,
    )
    return _persist(db, user)


def register_doctor(db: Session, data: DoctorRegisterRequest) -> User:
    existing_license = db.scalar(
        select(DoctorProfile).where(DoctorProfile.license_number == data.license_number.strip())
    )
    if existing_license is not None:
        raise LicenseAlreadyRegistered

    cnic_hash = blind_index(data.cnic, "cnic")
    if db.scalar(select(DoctorProfile).where(DoctorProfile.cnic_hash == cnic_hash)) is not None:
        raise CnicAlreadyRegistered

    full_name = data.full_name.strip()
    if data.surname and data.surname.strip().lower() not in full_name.lower():
        full_name = f"{full_name} {data.surname.strip()}"

    now = datetime.now(UTC)
    user = User(
        email=normalise_email(data.email),
        password_hash=hash_password(data.password),
        role=UserRole.DOCTOR,
        full_name=full_name,
        phone=data.phone,
    )
    user.doctor_profile = DoctorProfile(
        specialty=data.specialty,
        license_number=data.license_number.strip(),
        bio=data.bio,
        experience_years=data.experience_years,
        consultation_fee=data.consultation_fee,
        city=data.city,
        cnic_encrypted=encrypt_text(data.cnic),
        cnic_hash=cnic_hash,
        cnic_last4=data.cnic[-4:],
        degree=data.degree,
        university=data.university.strip(),
        graduation_year=data.graduation_year,
        postgraduate_qualifications=data.postgraduate_qualifications,
        additional_certifications=data.additional_certifications,
        additional_specialties=data.additional_specialties,
        previous_affiliations=data.previous_affiliations,
        hospital_name=data.hospital_name,
        clinic_address=data.clinic_address,
        languages=data.languages,
        consultation_type=data.consultation_type,
        application_status=ApplicationStatus.PENDING,
        submitted_at=now,
        consent_given_at=now,
        # Doctors always start unverified. A registration request cannot
        # set this field, which is why it is not on the schema.
        is_verified=False,
    )
    _persist(db, user)

    profile = user.doctor_profile
    profile.public_id = f"MA-{user.id:06d}"
    for entry in data.availability:
        db.add(DoctorAvailability(
            doctor_id=user.id, weekday=entry.weekday, start_time=entry.start_time,
            end_time=entry.end_time, slot_minutes=entry.slot_minutes,
            consult_type=AvailabilityConsultType(entry.consult_type),
        ))
    application_service.log_event(db, profile, "submitted", actor="doctor",
                                  new="pending", reason="Application submitted.")
    notification_service.notify(
        db, user.id, "Application submitted",
        f"Your doctor ID is {profile.public_id}. Upload any missing documents; an "
        "administrator will review your PMDC registration.", "/doctor/application")
    notification_service.notify_admins(
        db, "New doctor application",
        f"{full_name} ({profile.public_id}) applied as {data.specialty.replace('_', ' ')}.",
        "/admin/dashboard")
    db.commit()
    db.refresh(user)
    return user


def _persist(db: Session, user: User) -> User:
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # The pre-checks above catch the common cases; this catches the
        # race between two simultaneous registrations of the same email.
        message = str(exc.orig).lower()
        if "license_number" in message:
            raise LicenseAlreadyRegistered from exc
        if "cnic_hash" in message:
            raise CnicAlreadyRegistered from exc
        raise EmailAlreadyRegistered from exc
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, email)

    if user is None:
        # Hash anyway so that a missing account and a wrong password take
        # roughly the same time. Without this the response time tells an
        # attacker which emails are registered.
        verify_password(password, "$2b$12$" + "x" * 53)
        raise InvalidCredentials

    if not verify_password(password, user.password_hash):
        raise InvalidCredentials

    if not user.is_active:
        raise InactiveAccount

    return user
