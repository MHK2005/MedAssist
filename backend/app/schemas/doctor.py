"""Doctor directory, profile and availability schemas."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.constants import SPECIALTIES

AvailabilityType = Literal["in_person", "online", "both"]


class DoctorSummaryOut(BaseModel):
    id: int
    full_name: str
    specialty: str
    city: str | None
    experience_years: int | None
    consultation_fee: Decimal | None
    bio: str | None
    hospital_name: str | None = None
    clinic_address: str | None = None
    languages: str | None = None
    is_verified: bool
    offers_online: bool
    offers_in_person: bool
    public_id: str | None = None
    degree: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    postgraduate_qualifications: str | None = None
    additional_specialties: str | None = None
    previous_affiliations: str | None = None
    consultation_type: str | None = None
    rating_average: float | None = None
    rating_count: int = 0


class DoctorSearchOut(BaseModel):
    items: list[DoctorSummaryOut]
    total: int
    page: int
    page_size: int


class AvailabilitySlotIn(BaseModel):
    weekday: Annotated[int, Field(ge=0, le=6)]
    start_time: time
    end_time: time
    slot_minutes: Annotated[int, Field(ge=5, le=240)] = 30
    consult_type: AvailabilityType = "both"

    @model_validator(mode="after")
    def _ordered(self) -> AvailabilitySlotIn:
        if self.start_time >= self.end_time:
            raise ValueError("start_time must be before end_time.")
        return self


ConsultationType = Literal["online", "in_clinic", "both"]

_WINDOW_TYPES = {"online": {"online", "both"}, "in_clinic": {"in_person", "both"}}


def validate_schedule(
    entries: list[AvailabilitySlotIn], consultation_type: str | None, *, complete: bool = False
) -> None:
    """Raise ValueError when windows overlap or do not fit the consultation type.

    Windows on the same weekday may not overlap. A gap between two windows is
    a break, and a weekday with no window is an unavailable day.
    """
    by_day: dict[int, list[AvailabilitySlotIn]] = {}
    for entry in entries:
        by_day.setdefault(entry.weekday, []).append(entry)
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    for day, items in by_day.items():
        items.sort(key=lambda e: e.start_time)
        for earlier, later in zip(items, items[1:]):
            if later.start_time < earlier.end_time:
                raise ValueError(f"Time slots overlap on {names[day]}.")

    if consultation_type in _WINDOW_TYPES:
        allowed = _WINDOW_TYPES[consultation_type]
        if any(e.consult_type not in allowed for e in entries):
            raise ValueError(
                "Your consultation type does not match the time slots: "
                + ("online only." if consultation_type == "online" else "in-clinic only.")
            )
    # Registration needs a working schedule. Later edits may clear it (the
    # doctor then simply has nothing bookable).
    if complete and not entries:
        raise ValueError("Add at least one time slot.")
    if complete and consultation_type == "both":
        kinds = {e.consult_type for e in entries}
        if "both" not in kinds and not {"online", "in_person"} <= kinds:
            raise ValueError("Offering both needs online and in-clinic time slots.")


class AvailabilityReplaceIn(BaseModel):
    """The whole weekly template, replaced in one call.

    Replacing wholesale rather than patching individual rows avoids the
    class of bug where a half-applied edit leaves a doctor bookable at
    hours they removed.
    """

    entries: Annotated[list[AvailabilitySlotIn], Field(max_length=40)]

    @model_validator(mode="after")
    def _no_overlap(self) -> AvailabilityReplaceIn:
        validate_schedule(self.entries, None)
        return self


class AvailabilityOut(AvailabilitySlotIn):
    id: int


class SlotOut(BaseModel):
    start: datetime
    end: datetime
    consult_type: Literal["in_person", "online"]


class SlotsOut(BaseModel):
    doctor_id: int
    date: date
    slots: list[SlotOut]


class DoctorProfileUpdate(BaseModel):
    #: Editing any of these four asks for reverification on a verified doctor.
    full_name: Annotated[str | None, Field(default=None, min_length=3, max_length=120)]
    license_number: Annotated[str | None, Field(default=None, min_length=3, max_length=60)]
    degree: Literal["MBBS", "BDS"] | None = None
    university: Annotated[str | None, Field(default=None, min_length=3, max_length=160)]
    graduation_year: Annotated[int | None, Field(default=None, ge=1960)]
    postgraduate_qualifications: Annotated[str | None, Field(default=None, max_length=600)]
    additional_certifications: Annotated[str | None, Field(default=None, max_length=600)]
    additional_specialties: Annotated[str | None, Field(default=None, max_length=200)]
    previous_affiliations: Annotated[str | None, Field(default=None, max_length=600)]
    consultation_type: ConsultationType | None = None
    phone: Annotated[str | None, Field(default=None, min_length=10, max_length=32)]
    specialty: str | None = None
    bio: Annotated[str | None, Field(default=None, max_length=2000)]
    experience_years: Annotated[int | None, Field(default=None, ge=0, le=70)]
    consultation_fee: Annotated[Decimal | None, Field(default=None, ge=0, le=1_000_000)]
    city: Annotated[str | None, Field(default=None, max_length=80)]
    hospital_name: Annotated[str | None, Field(default=None, max_length=160)]
    clinic_address: Annotated[str | None, Field(default=None, max_length=300)]
    languages: Annotated[str | None, Field(default=None, max_length=160)]

    @field_validator("specialty")
    @classmethod
    def _known_specialty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalised = value.strip().lower()
        if normalised not in SPECIALTIES:
            raise ValueError(f"Specialty must be one of: {', '.join(SPECIALTIES)}")
        return normalised
