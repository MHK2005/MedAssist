"""Everything a demo needs, in one command.

    cd backend
    python -m seeds.demo_all

Creates, if they do not already exist:
    the demo knowledge base and red flags   (skipped if DDXPlus is imported)
    7 demo doctors with weekly hours        (password demo1234)
    a demo patient                          patient@example.com / demo1234
    an admin                                admin@example.com   / demo1234
    a confirmed online appointment between the demo patient and
    Dr Sana Rehman, starting ten minutes from now, so the video room
    can be shown without waiting for a real slot

These are demo credentials for a local machine. Change them, or do not run
this script, anywhere another person can reach.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.appointment import Appointment, AppointmentStatus, ConsultType, generate_room_name
from app.models.diagnosis import Condition, KnowledgeSource
from app.models.user import PatientProfile, User, UserRole
from seeds import demo_doctors, demo_knowledge_base

PASSWORD = "demo1234"


def _user(db, email: str, role: UserRole, name: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=hash_password(PASSWORD), role=role, full_name=name)
        if role is UserRole.PATIENT:
            user.patient_profile = PatientProfile(city="Karachi")
        db.add(user)
        db.flush()
    return user


def main() -> int:
    with SessionLocal() as db:
        has_ddxplus = db.scalar(
            select(Condition.id).where(Condition.source == KnowledgeSource.DDXPLUS).limit(1)
        )
    if has_ddxplus:
        print("DDXPlus knowledge base present, leaving it alone.")
    else:
        demo_knowledge_base.main()

    demo_doctors.main()

    with SessionLocal() as db:
        patient = _user(db, "patient@example.com", UserRole.PATIENT, "Demo Patient")
        _user(db, "admin@example.com", UserRole.ADMIN, "Platform administrator")
        doctor = db.scalar(select(User).where(User.email == "sana.rehman@example.com"))

        start = (datetime.now(UTC) + timedelta(minutes=10)).replace(second=0, microsecond=0)
        exists = db.scalar(select(Appointment.id).where(
            Appointment.patient_id == patient.id,
            Appointment.consult_type == ConsultType.ONLINE,
            Appointment.status == AppointmentStatus.CONFIRMED,
            Appointment.scheduled_start > datetime.now(UTC) - timedelta(hours=1),
        ))
        if doctor and not exists:
            db.add(Appointment(
                patient_id=patient.id, doctor_id=doctor.id,
                scheduled_start=start, scheduled_end=start + timedelta(minutes=30),
                consult_type=ConsultType.ONLINE, status=AppointmentStatus.CONFIRMED,
                reason="Demo video consultation", video_room_name=generate_room_name(),
            ))
        db.commit()

    print("\nDemo accounts, all with password demo1234:")
    print("  patient  patient@example.com")
    print("  doctor   sana.rehman@example.com")
    print("  admin    admin@example.com")
    print("A confirmed video appointment starts in 10 minutes. Rerun this to create a fresh one.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
