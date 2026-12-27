"""Deterministic emergency detection.

Plain Python against the `is_red_flag` column. Runs before any scoring
and can halt the assessment on its own. No model participates in this
decision, and that is the point: an emergency must not depend on a
classifier behaving well or on a language model staying on task.
"""

from __future__ import annotations

from app.diagnosis.interface import EmergencyNotice, SessionState
from app.diagnosis.knowledge import KnowledgeBase

EMERGENCY_MESSAGE = (
    "Some of what you have described can be a sign of a serious problem "
    "that needs to be looked at straight away."
)

EMERGENCY_ADVICE = (
    "Please stop this assessment and seek urgent medical care now. Go to the "
    "nearest emergency department or call your local emergency number. Do not "
    "wait to see whether the symptoms settle, and do not drive yourself if you "
    "feel faint or short of breath."
)


def check(state: SessionState, kb: KnowledgeBase) -> EmergencyNotice | None:
    """Return a notice if any present evidence is marked as a red flag."""
    triggered = [
        code
        for code, value in state.present_evidence.items()
        if value and kb.symptoms.get(code) is not None and kb.symptoms[code].is_red_flag
    ]

    if not triggered:
        return None

    return EmergencyNotice(
        message=EMERGENCY_MESSAGE,
        triggered_by=[kb.label_for(code) for code in triggered],
        advice=EMERGENCY_ADVICE,
    )
