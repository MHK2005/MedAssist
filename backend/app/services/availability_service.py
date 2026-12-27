"""Availability template and computed free slots.

Slots are never stored. A doctor's weekly template minus their booked
appointments, generated on request. See app/models/appointment.py for why.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings

from app.models.appointment import (
    BLOCKING_STATUSES,
    Appointment,
    AvailabilityConsultType,
    DoctorAvailability,
)
from app.schemas.doctor import AvailabilityOut, AvailabilityReplaceIn, SlotOut

#: How far ahead a patient may book.
MAX_BOOKING_DAYS = 60


class InvalidDateRange(Exception):
    pass


def clinic_tz() -> ZoneInfo:
    """Availability is entered in clinic-local time.

    A doctor who types 09:00 means 09:00 in Karachi, not 09:00 UTC. Every
    conversion between the template and a stored timestamp goes through
    this zone. Stored timestamps are always UTC.
    """
    return ZoneInfo(get_settings().CLINIC_TIMEZONE)


def local_today() -> date:
    return datetime.now(clinic_tz()).date()


def list_availability(db: Session, doctor_id: int) -> list[AvailabilityOut]:
    rows = db.scalars(
        select(DoctorAvailability)
        .where(DoctorAvailability.doctor_id == doctor_id)
        .where(DoctorAvailability.is_active.is_(True))
        .order_by(DoctorAvailability.weekday, DoctorAvailability.start_time)
    ).all()

    return [
        AvailabilityOut(
            id=row.id,
            weekday=row.weekday,
            start_time=row.start_time,
            end_time=row.end_time,
            slot_minutes=row.slot_minutes,
            consult_type=row.consult_type.value,
        )
        for row in rows
    ]


def replace_availability(
    db: Session, doctor_id: int, payload: AvailabilityReplaceIn
) -> list[AvailabilityOut]:
    """Replace the whole weekly template in one transaction.

    Existing appointments are untouched. Removing an hour from the
    template stops new bookings; it does not cancel a booking already
    made, which would be a surprise to both sides.
    """
    db.execute(delete(DoctorAvailability).where(DoctorAvailability.doctor_id == doctor_id))

    for entry in payload.entries:
        db.add(
            DoctorAvailability(
                doctor_id=doctor_id,
                weekday=entry.weekday,
                start_time=entry.start_time,
                end_time=entry.end_time,
                slot_minutes=entry.slot_minutes,
                consult_type=AvailabilityConsultType(entry.consult_type),
            )
        )

    db.commit()
    return list_availability(db, doctor_id)


def _slot_starts(start: time, end: time, minutes: int, on: date) -> list[datetime]:
    """Slot starts for one template on one local date, returned in UTC."""
    tz = clinic_tz()
    cursor = datetime.combine(on, start, tzinfo=tz)
    finish = datetime.combine(on, end, tzinfo=tz)
    step = timedelta(minutes=minutes)

    starts: list[datetime] = []
    while cursor + step <= finish:
        starts.append(cursor.astimezone(UTC))
        cursor += step
    return starts


def free_slots(
    db: Session, doctor_id: int, on: date, consult_type: str | None = None
) -> list[SlotOut]:
    today = local_today()
    if on < today or on > today + timedelta(days=MAX_BOOKING_DAYS):
        raise InvalidDateRange

    templates = db.scalars(
        select(DoctorAvailability)
        .where(DoctorAvailability.doctor_id == doctor_id)
        .where(DoctorAvailability.weekday == on.weekday())
        .where(DoctorAvailability.is_active.is_(True))
    ).all()
    if not templates:
        return []

    day_start = datetime.combine(on, time.min, tzinfo=clinic_tz()).astimezone(UTC)
    taken = {
        row.scheduled_start.replace(tzinfo=UTC) if row.scheduled_start.tzinfo is None
        else row.scheduled_start
        for row in db.scalars(
            select(Appointment)
            .where(Appointment.doctor_id == doctor_id)
            .where(Appointment.scheduled_start >= day_start)
            .where(Appointment.scheduled_start < day_start + timedelta(days=1))
            .where(Appointment.status.in_(BLOCKING_STATUSES))
        )
    }

    now = datetime.now(UTC)
    slots: list[SlotOut] = []
    seen: set[tuple[datetime, str]] = set()

    for template in templates:
        offered = (
            ["in_person", "online"]
            if template.consult_type is AvailabilityConsultType.BOTH
            else [template.consult_type.value]
        )
        if consult_type:
            offered = [kind for kind in offered if kind == consult_type]

        for start in _slot_starts(
            template.start_time, template.end_time, template.slot_minutes, on
        ):
            if start in taken or start <= now:
                continue
            for kind in offered:
                key = (start, kind)
                if key in seen:
                    continue
                seen.add(key)
                slots.append(
                    SlotOut(
                        start=start,
                        end=start + timedelta(minutes=template.slot_minutes),
                        consult_type=kind,
                    )
                )

    return sorted(slots, key=lambda slot: (slot.start, slot.consult_type))


def slot_length_for(db: Session, doctor_id: int, start: datetime) -> int | None:
    """Minutes for the template covering this instant, or None if uncovered."""
    local = start.astimezone(clinic_tz())
    template = db.scalar(
        select(DoctorAvailability)
        .where(DoctorAvailability.doctor_id == doctor_id)
        .where(DoctorAvailability.weekday == local.weekday())
        .where(DoctorAvailability.is_active.is_(True))
        .where(DoctorAvailability.start_time <= local.time())
        .where(DoctorAvailability.end_time > local.time())
    )
    return template.slot_minutes if template else None
