"""PMDC credential checks.

The Pakistan Medical & Dental Council (https://www.pmdc.pk/) is the
authority. As far as this project can tell it offers no public, permitted
API for third parties, and scraping its site or getting around its
protections is not acceptable. So verification here is a *documented manual
check*: an admin looks the registration up on the official PMDC website and
records what they found, with a reference to the evidence.

What the software does is refuse to guess. It compares the submitted name
with the official name the admin typed, notices expired or suspended
registrations, and computes the result from what was recorded. Anything
missing makes the check INCONCLUSIVE, and an inconclusive or failed check
can never lead to approval.

If PMDC later publishes an API, add a provider that fills the same
`record_check` input; nothing else needs to change.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import DoctorProfile, User
from app.models.verification import (
    CheckResult,
    DoctorAuditLog,
    DoctorVerificationCheck,
    PmdcRegistrationStatus,
)

PMDC_URL = "https://www.pmdc.pk/"
GENERAL = "general_medicine"

_TITLES = {"dr", "doctor", "prof", "professor", "mr", "mrs", "ms", "miss", "mohammad", "muhammad"}


def _tokens(name: str) -> list[str]:
    words = re.sub(r"[^a-z\s]", " ", name.lower()).split()
    return [w for w in words if w not in _TITLES and len(w) > 1]


def names_match(submitted: str, official: str) -> bool:
    """Same person, allowing a dropped middle name, title or word order.

    Every word of the shorter name must appear in the longer one, or the two
    must be near-identical after sorting (spelling slips like Rehman/Rahman
    are NOT accepted: a near miss goes to a human).
    """
    a, b = set(_tokens(submitted)), set(_tokens(official))
    if not a or not b:
        return False
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    # At least two words in common, so "Ali" alone never matches "Ali Raza".
    return shorter <= longer and len(shorter) >= min(2, len(longer))


def record_check(
    db: Session, profile: DoctorProfile, user: User, admin: User, data: dict
) -> DoctorVerificationCheck:
    status = PmdcRegistrationStatus(data["registration_status"])
    official_name = (data.get("official_name") or "").strip() or None
    valid_until: date | None = data.get("valid_until")
    name_match = bool(official_name) and names_match(user.full_name, official_name)
    evidence = (data.get("evidence_reference") or "").strip() or (data.get("evidence_note") or "").strip()
    gp = profile.specialty == GENERAL

    failed: list[str] = []
    gaps: list[str] = []
    if status is PmdcRegistrationStatus.INVALID:
        failed.append("PMDC has no registration with this number.")
    elif status is PmdcRegistrationStatus.SUSPENDED:
        failed.append("The PMDC registration is suspended.")
    elif status is PmdcRegistrationStatus.EXPIRED:
        failed.append("The PMDC registration has expired.")
    elif status is PmdcRegistrationStatus.NOT_CHECKED:
        gaps.append("The PMDC register was not actually checked.")
    if valid_until and valid_until < date.today() and status is PmdcRegistrationStatus.VALID:
        failed.append(f"The registration expired on {valid_until}.")
    if status is PmdcRegistrationStatus.VALID:
        if not official_name:
            gaps.append("Enter the name PMDC shows for this number.")
        elif not name_match:
            failed.append(
                f"Name mismatch: applied as '{user.full_name}', PMDC shows '{official_name}'.")
        if not data.get("qualifications_confirmed"):
            gaps.append("Confirm the qualifications against the PMDC record.")
        if not gp and not data.get("specialty_confirmed"):
            gaps.append("Confirm the specialist qualification for the claimed specialty.")
        if not data.get("identity_reviewed"):
            gaps.append("Confirm the CNIC and photo were reviewed.")
        if not evidence:
            gaps.append("Record where you checked (a reference or note).")

    problems = failed + gaps
    if failed:
        result = CheckResult.FAILED
    elif gaps:
        result = CheckResult.INCONCLUSIVE
    else:
        result = CheckResult.PASSED

    check = DoctorVerificationCheck(
        doctor_id=profile.user_id, checked_by_id=admin.id,
        registration_status=status, official_name=official_name,
        official_qualifications=(data.get("official_qualifications") or None),
        valid_until=valid_until, name_match=name_match,
        qualifications_confirmed=bool(data.get("qualifications_confirmed")),
        specialty_confirmed=bool(data.get("specialty_confirmed")) or gp,
        identity_reviewed=bool(data.get("identity_reviewed")),
        evidence_reference=(data.get("evidence_reference") or None),
        evidence_note=(data.get("evidence_note") or None),
        result=result, problems=" ".join(problems) or None,
        checked_at=datetime.now(UTC),
    )
    db.add(check)
    if result is CheckResult.PASSED:
        profile.pmdc_valid_until = valid_until
    return check


def latest_check(db: Session, doctor_id: int) -> DoctorVerificationCheck | None:
    return db.scalar(
        select(DoctorVerificationCheck).where(DoctorVerificationCheck.doctor_id == doctor_id)
        .order_by(DoctorVerificationCheck.checked_at.desc(), DoctorVerificationCheck.id.desc())
    )


def readiness_problems(db: Session, profile: DoctorProfile) -> list[str]:
    """Why the latest PMDC check does not yet allow approval. Empty = ready."""
    check = latest_check(db, profile.user_id)
    if check is None:
        return ["No PMDC check has been recorded."]
    if check.result is not CheckResult.PASSED:
        return [f"The latest PMDC check is {check.result.value}: {check.problems or 'see details'}"]

    problems: list[str] = []
    user = db.get(User, profile.user_id)
    # The check must still describe this doctor: name, specialty and date.
    if user and check.official_name and not names_match(user.full_name, check.official_name):
        problems.append("The doctor's name changed since the check. Recheck PMDC.")
    if profile.specialty != GENERAL and not check.specialty_confirmed:
        problems.append("The specialty was not confirmed in the latest check.")
    if check.valid_until and check.valid_until < date.today():
        problems.append("The PMDC registration date in the latest check has passed.")
    change = db.scalar(
        select(DoctorAuditLog).where(DoctorAuditLog.doctor_id == profile.user_id)
        .where(DoctorAuditLog.action == "sensitive_change")
        .order_by(DoctorAuditLog.created_at.desc(), DoctorAuditLog.id.desc())
    )
    if change is not None:
        changed_at = change.created_at if change.created_at.tzinfo else change.created_at.replace(tzinfo=check.checked_at.tzinfo)
        checked_at = check.checked_at if check.checked_at.tzinfo else check.checked_at.replace(tzinfo=changed_at.tzinfo)
        if checked_at < changed_at:
            problems.append("Credentials changed after the last PMDC check. Recheck PMDC.")
    return problems
