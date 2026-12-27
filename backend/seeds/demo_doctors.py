"""Demo doctor accounts for development and the demo run.

Fabricated people with fabricated licence numbers. Nothing here refers to
a real clinician. Run after migrating:

    cd backend
    python -m seeds.demo_doctors

All accounts use the same password so the demo is not a typing exercise:
    demo1234
"""

from __future__ import annotations

from datetime import time
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.appointment import AvailabilityConsultType, DoctorAvailability
from app.models.user import ApplicationStatus, DoctorProfile, User, UserRole

PASSWORD = "demo1234"

# name, email, specialty, licence, city, years, fee, bio, verified
DOCTORS = [
    ("Dr Sana Rehman", "sana.rehman@example.com", "cardiology", "DEMO-CARD-001",
     "Karachi", 12, "3500", "Consultant cardiologist with an interest in preventive care.", True),
    ("Dr Imran Qureshi", "imran.qureshi@example.com", "general_medicine", "DEMO-GEN-002",
     "Karachi", 8, "1500", "General physician. Sees adults for everyday illness.", True),
    ("Dr Ayesha Malik", "ayesha.malik@example.com", "ent", "DEMO-ENT-003",
     "Lahore", 6, "2000", "ENT specialist. Throat, ear and sinus problems.", True),
    ("Dr Bilal Ahmed", "bilal.ahmed@example.com", "neurology", "DEMO-NEU-004",
     "Karachi", 15, "4500", "Neurologist. Headache and migraine clinics.", True),
    ("Dr Hina Shah", "hina.shah@example.com", "pediatrics", "DEMO-PED-005",
     "Islamabad", 9, "2200", "Paediatrician for newborns through to teenagers.", True),
    ("Dr Usman Tariq", "usman.tariq@example.com", "dermatology", "DEMO-DER-006",
     "Lahore", 4, "1800", "Dermatology. Skin, hair and nail conditions.", True),
    # Left unverified on purpose: proves unverified doctors stay out of search.
    ("Dr Nadia Farooq", "nadia.farooq@example.com", "gynecology", "DEMO-GYN-007",
     "Karachi", 3, "2000", "Awaiting licence verification.", False),
]

# doctor index -> weekly template
TEMPLATES: dict[int, list[tuple[int, time, time, int, AvailabilityConsultType]]] = {
    0: [(d, time(9, 0), time(13, 0), 30, AvailabilityConsultType.BOTH) for d in (0, 1, 2, 3)],
    1: [(d, time(10, 0), time(16, 0), 20, AvailabilityConsultType.BOTH) for d in (0, 2, 4)],
    2: [(d, time(14, 0), time(18, 0), 30, AvailabilityConsultType.ONLINE) for d in (1, 3)],
    3: [(d, time(9, 0), time(12, 0), 45, AvailabilityConsultType.IN_PERSON) for d in (0, 1, 2, 3, 4)],
    4: [(d, time(11, 0), time(15, 0), 30, AvailabilityConsultType.BOTH) for d in (5, 6)],
    5: [(d, time(16, 0), time(20, 0), 20, AvailabilityConsultType.ONLINE) for d in (0, 1, 2, 3, 4)],
}


def main() -> int:
    created = 0

    with SessionLocal() as db:
        for index, (name, email, specialty, licence, city, years, fee, bio, verified) in enumerate(
            DOCTORS
        ):
            existing = db.scalar(select(User).where(User.email == email))
            if existing is not None:
                continue

            user = User(
                email=email,
                password_hash=hash_password(PASSWORD),
                role=UserRole.DOCTOR,
                full_name=name,
            )
            user.doctor_profile = DoctorProfile(
                specialty=specialty,
                license_number=licence,
                bio=bio,
                experience_years=years,
                consultation_fee=Decimal(fee),
                city=city,
                is_verified=verified,
                application_status=ApplicationStatus.ACTIVE if verified else ApplicationStatus.PENDING,
            )
            db.add(user)
            db.flush()
            user.doctor_profile.public_id = f"MA-{user.id:06d}"
            user.doctor_profile.consultation_type = "both"

            for weekday, start, end, minutes, consult_type in TEMPLATES.get(index, []):
                db.add(
                    DoctorAvailability(
                        doctor_id=user.id,
                        weekday=weekday,
                        start_time=start,
                        end_time=end,
                        slot_minutes=minutes,
                        consult_type=consult_type,
                    )
                )
            created += 1

        db.commit()

    print(f"Created {created} demo doctors. Password for all of them: {PASSWORD}")
    print("Dr Nadia Farooq is unverified and will not appear in search. That is deliberate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
