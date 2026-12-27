"""What the assistant may look up. Every doctor fact comes from here, never from the model."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import SPECIALTIES, SPECIALTY_LABELS
from app.services import availability_service, doctor_service

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "find_doctors",
            "description": (
                "Search MedAssist's verified, active doctors. Use for any question about which "
                "doctors exist, by specialty, city, fee or consultation type."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "specialty": {"type": "string", "enum": list(SPECIALTIES)},
                    "city": {"type": "string"},
                    "name": {"type": "string", "description": "Part of the doctor's name."},
                    "consult_type": {"type": "string", "enum": ["online", "in_person"]},
                    "max_fee": {"type": "number", "description": "Maximum fee in PKR."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "doctor_availability",
            "description": (
                "Free appointment slots for one doctor. With a date, returns that day. "
                "Without a date, returns the first day in the next 14 days that has free slots."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "doctor_id": {"type": "integer"},
                    "date": {"type": "string", "description": "YYYY-MM-DD, 'today' or 'tomorrow'."},
                    "consult_type": {"type": "string", "enum": ["online", "in_person"]},
                },
                "required": ["doctor_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "doctor_details",
            "description": "Qualifications, experience, clinic, fee and rating of one doctor.",
            "parameters": {
                "type": "object",
                "properties": {"doctor_id": {"type": "integer"}},
                "required": ["doctor_id"],
            },
        },
    },
]


def _card(d: Any) -> dict[str, Any]:
    return {
        "id": d.id,
        "full_name": d.full_name,
        "specialty": d.specialty,
        "specialty_label": SPECIALTY_LABELS.get(d.specialty, d.specialty),
        "city": d.city,
        "fee": float(d.consultation_fee) if d.consultation_fee is not None else None,
        "rating": d.rating_average,
        "rating_count": d.rating_count,
        "online": d.offers_online,
        "in_person": d.offers_in_person,
    }


def _resolve_date(value: str | None) -> date | None:
    if not value:
        return None
    text = value.strip().lower()
    today = availability_service.local_today()
    if text == "today":
        return today
    if text == "tomorrow":
        return today + timedelta(days=1)
    return date.fromisoformat(text)


def _slot_text(slots: list[Any]) -> list[str]:
    tz = availability_service.clinic_tz()
    return [
        f"{s.start.astimezone(tz).strftime('%H:%M')} ({'online' if s.consult_type == 'online' else 'in clinic'})"
        for s in slots
    ]


def run_tool(db: Session, name: str, args: dict[str, Any], cards: dict[int, dict[str, Any]]) -> str:
    """Execute one tool call and return JSON text for the model. Doctors found are added to cards."""
    try:
        if name == "find_doctors":
            specialty = args.get("specialty")
            if specialty and specialty not in SPECIALTIES:
                return json.dumps({"error": "Unknown specialty.", "allowed": list(SPECIALTIES)})
            consult = args.get("consult_type")
            doctors, total = doctor_service.search_doctors(
                db,
                q=args.get("name") or None,
                specialty=specialty,
                city=args.get("city") or None,
                consult_type=consult,
                max_fee=args.get("max_fee"),
                page=1,
                page_size=6,
            )
            found = [_card(d) for d in doctors]
            for card in found:
                cards[card["id"]] = card
            return json.dumps({"total_matching": total, "doctors": found})

        if name == "doctor_availability":
            doctor_id = int(args["doctor_id"])
            doctor_service.get_doctor(db, doctor_id)  # only verified, active doctors
            consult = args.get("consult_type")
            on = _resolve_date(args.get("date"))
            if on is not None:
                slots = availability_service.free_slots(db, doctor_id, on, consult)
                return json.dumps({"date": on.isoformat(), "free_slots": _slot_text(slots)[:16],
                                   "total_free": len(slots)})
            today = availability_service.local_today()
            for offset in range(15):
                day = today + timedelta(days=offset)
                slots = availability_service.free_slots(db, doctor_id, day, consult)
                if slots:
                    return json.dumps({"first_free_date": day.isoformat(),
                                       "free_slots": _slot_text(slots)[:16], "total_free": len(slots)})
            return json.dumps({"free_slots": [], "note": "No free slots in the next 14 days."})

        if name == "doctor_details":
            d = doctor_service.get_doctor(db, int(args["doctor_id"]))
            cards[d.id] = _card(d)
            return json.dumps({
                **_card(d),
                "qualifications": ", ".join(x for x in [d.degree, d.postgraduate_qualifications] if x),
                "experience_years": d.experience_years,
                "clinic": ", ".join(x for x in [d.hospital_name, d.clinic_address] if x),
                "bio": d.bio,
            })
    except doctor_service.DoctorNotFound:
        return json.dumps({"error": "That doctor is not available on MedAssist."})
    except availability_service.InvalidDateRange:
        return json.dumps({"error": "Dates must be between today and 60 days ahead."})
    except (ValueError, KeyError, TypeError):
        return json.dumps({"error": "Invalid arguments."})
    return json.dumps({"error": "Unknown tool."})
