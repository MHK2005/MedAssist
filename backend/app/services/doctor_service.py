"""Doctor directory and profile."""

from __future__ import annotations

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models.appointment import AvailabilityConsultType, DoctorAvailability
from app.models.user import ApplicationStatus, DoctorProfile, User
from app.models.verification import DoctorReview
from app.schemas.doctor import DoctorProfileUpdate, DoctorSummaryOut
from app.services import application_service


class DoctorNotFound(Exception):
    pass


class SpecialtyChangeNeedsApproval(Exception):
    pass


class ProfileConflict(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def rating_stats(db: Session, doctor_ids: list[int]) -> dict[int, tuple[float, int]]:
    if not doctor_ids:
        return {}
    rows = db.execute(
        select(DoctorReview.doctor_id, func.avg(DoctorReview.rating), func.count())
        .where(DoctorReview.doctor_id.in_(doctor_ids)).group_by(DoctorReview.doctor_id)
    )
    return {doctor_id: (round(float(avg), 1), count) for doctor_id, avg, count in rows}


def _base_query() -> Select:
    return select(DoctorProfile, User).join(User, User.id == DoctorProfile.user_id)


def _consult_types(db: Session, doctor_ids: list[int]) -> dict[int, set[str]]:
    """Which consultation types each doctor currently offers.

    Read from the availability template rather than stored on the profile,
    so a doctor who removes all their online hours stops showing as
    offering online without a second field to keep in step.
    """
    if not doctor_ids:
        return {}

    rows = db.execute(
        select(DoctorAvailability.doctor_id, DoctorAvailability.consult_type)
        .where(DoctorAvailability.doctor_id.in_(doctor_ids))
        .where(DoctorAvailability.is_active.is_(True))
        .distinct()
    )

    offered: dict[int, set[str]] = {doctor_id: set() for doctor_id in doctor_ids}
    for doctor_id, consult_type in rows:
        if consult_type is AvailabilityConsultType.BOTH:
            offered[doctor_id].update({"in_person", "online"})
        else:
            offered[doctor_id].add(consult_type.value)
    return offered


def _to_summary(
    profile: DoctorProfile, user: User, offered: set[str],
    rating: tuple[float, int] | None = None,
) -> DoctorSummaryOut:
    return DoctorSummaryOut(
        public_id=profile.public_id,
        degree=profile.degree,
        university=profile.university,
        graduation_year=profile.graduation_year,
        postgraduate_qualifications=profile.postgraduate_qualifications,
        additional_specialties=profile.additional_specialties,
        previous_affiliations=profile.previous_affiliations,
        consultation_type=profile.consultation_type,
        rating_average=rating[0] if rating else None,
        rating_count=rating[1] if rating else 0,
        id=profile.user_id,
        full_name=user.full_name,
        specialty=profile.specialty,
        city=profile.city,
        experience_years=profile.experience_years,
        consultation_fee=profile.consultation_fee,
        bio=profile.bio,
        hospital_name=profile.hospital_name,
        clinic_address=profile.clinic_address,
        languages=profile.languages,
        is_verified=profile.is_verified,
        offers_online="online" in offered,
        offers_in_person="in_person" in offered,
    )


def search_doctors(
    db: Session,
    *,
    q: str | None = None,
    specialty: str | None = None,
    city: str | None = None,
    consult_type: str | None = None,
    max_fee: float | None = None,
    page: int = 1,
    page_size: int = 12,
) -> tuple[list[DoctorSummaryOut], int]:
    """Public doctor search.

    Unverified doctors are excluded here and nowhere else, so there is one
    place to check when asking whether an unverified account can be found.
    """
    application_service.expire_overdue(db)
    query = _base_query().where(
        DoctorProfile.is_verified.is_(True),
        User.is_active.is_(True),
    )

    if q:
        term = f"%{q.strip().lower()}%"
        query = query.where(
            or_(func.lower(User.full_name).like(term), func.lower(DoctorProfile.bio).like(term))
        )
    if specialty:
        query = query.where(DoctorProfile.specialty == specialty.strip().lower())
    if city:
        query = query.where(func.lower(DoctorProfile.city) == city.strip().lower())
    if max_fee is not None:
        query = query.where(DoctorProfile.consultation_fee <= max_fee)

    if consult_type in ("online", "in_person"):
        wanted = (
            AvailabilityConsultType.ONLINE
            if consult_type == "online"
            else AvailabilityConsultType.IN_PERSON
        )
        query = query.where(
            select(DoctorAvailability.id)
            .where(DoctorAvailability.doctor_id == DoctorProfile.user_id)
            .where(DoctorAvailability.is_active.is_(True))
            .where(
                DoctorAvailability.consult_type.in_([wanted, AvailabilityConsultType.BOTH])
            )
            .exists()
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    rows = db.execute(
        query.order_by(DoctorProfile.is_verified.desc(), User.full_name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    ids = [profile.user_id for profile, _ in rows]
    offered = _consult_types(db, ids)
    ratings = rating_stats(db, ids)
    return [
        _to_summary(profile, user, offered.get(profile.user_id, set()), ratings.get(profile.user_id))
        for profile, user in rows
    ], total


def get_doctor(db: Session, doctor_id: int, *, require_verified: bool = True) -> DoctorSummaryOut:
    row = db.execute(_base_query().where(DoctorProfile.user_id == doctor_id)).first()
    if row is None:
        raise DoctorNotFound

    profile, user = row
    if require_verified and (not profile.is_verified or not user.is_active):
        raise DoctorNotFound

    offered = _consult_types(db, [doctor_id])
    return _to_summary(profile, user, offered.get(doctor_id, set()),
                       rating_stats(db, [doctor_id]).get(doctor_id))


def my_profile_view(db: Session, doctor_id: int) -> dict:
    """The doctor's own full profile, including account and review state."""
    application_service.expire_overdue(db)
    summary = get_doctor(db, doctor_id, require_verified=False)
    profile = db.get(DoctorProfile, doctor_id)
    user = db.get(User, doctor_id)
    db.refresh(profile)
    return {
        **summary.model_dump(mode="json"),
        "email": user.email,
        "phone": user.phone,
        "email_verified": user.email_verified_at is not None,
        "phone_verified": user.phone_verified_at is not None,
        "license_number": profile.license_number,
        "cnic_last4": profile.cnic_last4,
        "additional_certifications": profile.additional_certifications,
        "status": profile.application_status.value,
        "reverify_reason": profile.reverify_reason,
        "pmdc_valid_until": profile.pmdc_valid_until,
        "has_photo": db.scalar(
            select(application_service.DoctorDocument.id)
            .where(application_service.DoctorDocument.doctor_id == doctor_id)
            .where(application_service.DoctorDocument.kind
                   == application_service.DocumentKind.PROFILE_PICTURE)
        ) is not None,
    }


def update_own_profile(db: Session, doctor_id: int, data: DoctorProfileUpdate) -> dict:
    """Edit own profile.

    Fee, hours, biography and clinic details change freely. Changing the
    legal name, PMDC number, qualifications or specialty on a verified doctor
    sends them back to review, because those are what verification vouched for.
    """
    profile = db.get(DoctorProfile, doctor_id)
    user = db.get(User, doctor_id)
    if profile is None or user is None:
        raise DoctorNotFound

    changes = data.model_dump(exclude_unset=True)
    sensitive: list[str] = []

    if "full_name" in changes:
        name = (changes.pop("full_name") or "").strip()
        if name and name != user.full_name:
            user.full_name = name
            sensitive.append("full_name")
    if "phone" in changes:
        phone = changes.pop("phone")
        if phone and phone != user.phone:
            user.phone = phone
            user.phone_verified_at = None
    if "license_number" in changes:
        number = (changes.pop("license_number") or "").strip()
        if number and number != profile.license_number:
            taken = db.scalar(select(DoctorProfile.user_id)
                              .where(DoctorProfile.license_number == number))
            if taken is not None:
                raise ProfileConflict("This PMDC number is already registered.")
            profile.license_number = number
            sensitive.append("license_number")
    if "specialty" in changes:
        specialty = changes.pop("specialty")
        if specialty and specialty != profile.specialty:
            profile.specialty = specialty
            sensitive.append("specialty")

    for field, value in changes.items():
        # "" and nothing are the same thing, so an untouched blank box is not a change.
        if isinstance(value, str):
            value = value.strip() or None
        if field in application_service.SENSITIVE_FIELDS and getattr(profile, field) != value:
            sensitive.append(field)
        setattr(profile, field, value)

    # A new consultation type must still fit the hours already on file.
    if "consultation_type" in changes and changes["consultation_type"]:
        from app.schemas.doctor import AvailabilitySlotIn, validate_schedule
        from app.services import availability_service

        current = availability_service.list_availability(db, doctor_id)
        try:
            validate_schedule(
                [AvailabilitySlotIn(**row.model_dump(exclude={"id"})) for row in current],
                profile.consultation_type,
            )
        except ValueError:
            db.rollback()
            raise ProfileConflict(
                "Your current hours do not fit that consultation type. Update your availability first."
            ) from None

    # Cross-field rules still hold after an edit.
    if profile.specialty != "general_medicine" and not (profile.postgraduate_qualifications or "").strip():
        raise ProfileConflict("A specialist needs a postgraduate qualification.")
    if profile.consultation_type in ("in_clinic", "both") and not (
        (profile.hospital_name or "").strip() and (profile.clinic_address or "").strip()
        and (profile.city or "").strip()
    ):
        raise ProfileConflict("In-clinic consultation needs the clinic name, address and city.")

    reverify = False
    if sensitive:
        reverify = application_service.flag_sensitive_change(db, profile, sensitive)
    db.commit()
    return {**my_profile_view(db, doctor_id), "reverification_triggered": reverify,
            "sensitive_fields_changed": sensitive}
