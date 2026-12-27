"""Diagnosis package.

Responsibility split, fixed by design and not to be changed casually:

    RuleEngine        guaranteed fallback, no network, always available
    LlmEngine         optional, Phase 3. Extracts evidence codes from free
                      text and rewrites rationale prose. Never selects
                      questions, ranks conditions, or decides emergencies.
    classifier        Phase 3. Ranks conditions from collected evidence.
    question_policy   Phase 3. Selects the next question by expected
                      information gain.
    red_flags         deterministic emergency detection, runs before scoring
    explain           rationale text built from matched evidence only

See docs/ai-safety.md for why these boundaries exist.
"""

from app.diagnosis.engine import get_engine, get_fallback_engine
from app.diagnosis.interface import (
    Assessment,
    ConditionMatch,
    DiagnosisEngine,
    EmergencyNotice,
    QuestionOption,
    SessionState,
    TurnResult,
)

__all__ = [
    "Assessment",
    "ConditionMatch",
    "DiagnosisEngine",
    "EmergencyNotice",
    "QuestionOption",
    "SessionState",
    "TurnResult",
    "get_engine",
    "get_fallback_engine",
]
