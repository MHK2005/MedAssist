"""Request and response models for the diagnosis API."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

AnswerKind = Literal["free_text", "choice", "multi_choice", "yes_no"]


class MessageIn(BaseModel):
    content: Annotated[str, Field(min_length=1, max_length=1000)]


class QuestionOptionOut(BaseModel):
    value: str
    label: str


class EmergencyOut(BaseModel):
    message: str
    triggered_by: list[str]
    advice: str


class TurnOut(BaseModel):
    """Returned after starting a session and after every patient message.

    The disclaimer travels in the response body, not only in the UI, so it
    cannot be lost if a result is rendered somewhere else.
    """

    session_id: str
    assistant_message: str
    suggestions: list[QuestionOptionOut] = []
    input_type: AnswerKind
    is_complete: bool
    emergency: EmergencyOut | None = None
    collected: list[str] = []
    turn: int
    disclaimer: str


class ConditionMatchOut(BaseModel):
    condition_code: str
    condition_name: str
    score: float
    matched_evidence_labels: list[str]
    rationale: str
    specialty: str | None
    urgency_level: int


class AssessmentOut(BaseModel):
    session_id: str
    conditions: list[ConditionMatchOut]
    collected_evidence_labels: list[str]
    general_advice: str
    warning_signs: list[str]
    disclaimer: str
    disclaimer_version: str
    model_version: str
    engine_type: str
    # "demo" or "ddxplus". The UI shows a banner when this is "demo" so a
    # placeholder knowledge base is never mistaken for a trained model.
    knowledge_base: str
    emergency: EmergencyOut | None = None
    created_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role: str
    content: str
    created_at: datetime


class SessionSummaryOut(BaseModel):
    session_id: str
    status: str
    emergency_flagged: bool
    started_at: datetime
    completed_at: datetime | None
    top_condition: str | None = None


class SessionDetailOut(BaseModel):
    session_id: str
    status: str
    emergency_flagged: bool
    started_at: datetime
    completed_at: datetime | None
    messages: list[MessageOut]
    collected: list[str]
    turn: int
