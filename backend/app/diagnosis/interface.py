"""The contract between the API layer and any diagnosis engine.

The frontend chat UI is built against these shapes, so an engine can be
replaced without touching a React component.

Nothing here performs medical reasoning. These are data shapes and a
Protocol.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Protocol

AnswerKind = Literal["free_text", "choice", "multi_choice", "yes_no"]

DISCLAIMER_VERSION = "v1"
DISCLAIMER = (
    "This is a preliminary assessment based on the information provided. "
    "It is not a medical diagnosis and does not replace a qualified "
    "healthcare professional. Please consult a doctor for proper diagnosis "
    "and treatment."
)


@dataclass
class QuestionOption:
    value: str
    label: str


@dataclass
class SessionState:
    """Everything the engine knows about one assessment so far.

    Persisted as JSON on the diagnosis_sessions row, so every field must
    be serialisable. No ORM objects here.
    """

    session_id: str
    # code -> answer. True for a present binary evidence, a string for a
    # categorical one, a list for multi-choice.
    present_evidence: dict[str, Any] = field(default_factory=dict)
    absent_evidence: list[str] = field(default_factory=list)
    asked_evidence: list[str] = field(default_factory=list)
    # Which evidence the last assistant question was about, so a bare
    # "yes" or "no" can be interpreted.
    last_asked: str | None = None
    last_asked_type: AnswerKind = "free_text"
    age: int | None = None
    sex: str | None = None
    turn: int = 0
    #: One entry per free-text turn: which extractor found which codes.
    extraction_log: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SessionState:
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)


@dataclass
class EmergencyNotice:
    """Produced by deterministic code only. Never by a model."""

    message: str
    triggered_by: list[str]
    advice: str


@dataclass
class ConditionMatch:
    condition_code: str
    condition_name: str
    score: float
    matched_evidence: list[str]
    matched_evidence_labels: list[str]
    rationale: str
    specialty: str | None
    urgency_level: int


@dataclass
class Assessment:
    """The structured result shown to the patient.

    Wording stays at "possible condition" and "preliminary assessment".
    This object never carries a definitive diagnosis or a prescription.
    """

    conditions: list[ConditionMatch]
    collected_evidence_labels: list[str]
    general_advice: str
    warning_signs: list[str]
    disclaimer: str = DISCLAIMER
    disclaimer_version: str = DISCLAIMER_VERSION
    model_version: str = "none"
    engine_type: str = "rule"
    knowledge_base: str = "demo"


@dataclass
class TurnResult:
    """What the API returns after one patient message."""

    assistant_message: str
    input_type: AnswerKind
    state: SessionState
    is_complete: bool
    suggestions: list[QuestionOption] = field(default_factory=list)
    emergency: EmergencyNotice | None = None


class DiagnosisEngine(Protocol):
    """Implemented by RuleEngine (Phase 2) and LlmEngine (Phase 3)."""

    engine_type: str

    def start(self, state: SessionState) -> TurnResult:
        """Open the assessment and ask the first question."""
        ...

    def handle_message(self, state: SessionState, message: str) -> TurnResult:
        """Process one patient reply and decide what to ask next."""
        ...

    def assess(self, state: SessionState) -> Assessment:
        """Produce the ranked preliminary assessment from current state."""
        ...
