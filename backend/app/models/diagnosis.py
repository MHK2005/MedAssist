"""Diagnosis knowledge base and session records.

Schema notes:

The `symptoms` table is modelled on DDXPlus evidences, not on the binary
symptom flags used by simpler datasets. Evidences there can be binary,
categorical or multi-choice, and some are nested under a parent. Building
that in now means the DDXPlus seed in Phase 3 is an import rather than a
schema rewrite.

`sa.JSON` rather than JSONB, so the test suite keeps running on SQLite.
Switch to JSONB if a query ever needs to index inside the document.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class EvidenceType(str, enum.Enum):
    BINARY = "binary"
    CATEGORICAL = "categorical"
    MULTI_CHOICE = "multi_choice"


class KnowledgeSource(str, enum.Enum):
    DEMO = "demo"
    DDXPLUS = "ddxplus"


class SessionStatus(str, enum.Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ESCALATED = "escalated"
    ABANDONED = "abandoned"


class MessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


def _enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        values_callable=lambda e: [m.value for m in e],
    )


class Symptom(TimestampMixin, Base):
    """One piece of evidence that can be collected from a patient."""

    __tablename__ = "symptoms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)

    # Shown to the patient when this evidence is the next question.
    question_text: Mapped[str] = mapped_column(String(300), nullable=False)

    evidence_type: Mapped[EvidenceType] = mapped_column(
        _enum(EvidenceType, "evidencetype"), nullable=False, default=EvidenceType.BINARY
    )

    # Terms the extractor matches against, as a JSON list of strings.
    synonyms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    # Medical history rather than a current symptom. Never a red flag.
    is_antecedent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # DDXPlus nests some evidences under a parent. A child is only asked
    # once its parent is known to be present.
    parent_code: Mapped[str | None] = mapped_column(String(80), nullable=True)

    is_red_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    body_system: Mapped[str | None] = mapped_column(String(60), nullable=True)

    source: Mapped[KnowledgeSource] = mapped_column(
        _enum(KnowledgeSource, "knowledgesource"), nullable=False, default=KnowledgeSource.DEMO
    )

    options: Mapped[list[SymptomOption]] = relationship(
        back_populates="symptom", cascade="all, delete-orphan", order_by="SymptomOption.position"
    )


class SymptomOption(Base):
    """Answer choices for a categorical or multi-choice evidence."""

    __tablename__ = "symptom_options"
    __table_args__ = (UniqueConstraint("symptom_id", "value", name="uq_symptom_option_value"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symptom_id: Mapped[int] = mapped_column(
        ForeignKey("symptoms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    value: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    symptom: Mapped[Symptom] = relationship(back_populates="options")


class Condition(TimestampMixin, Base):
    """A condition the system can list as a possible match."""

    __tablename__ = "conditions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Which specialty to suggest on the Consult a Doctor handoff.
    # Matches app/core/constants.py SPECIALTIES.
    specialty: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # 1 self-care, 2 see a doctor soon, 3 urgent.
    urgency_level: Mapped[int] = mapped_column(SmallInteger, default=1, nullable=False)
    general_advice: Mapped[str | None] = mapped_column(Text, nullable=True)

    source: Mapped[KnowledgeSource] = mapped_column(
        _enum(KnowledgeSource, "knowledgesource"), nullable=False, default=KnowledgeSource.DEMO
    )

    symptom_links: Mapped[list[ConditionSymptom]] = relationship(
        back_populates="condition", cascade="all, delete-orphan"
    )


class ConditionSymptom(Base):
    """Weighted association between a condition and one evidence."""

    __tablename__ = "condition_symptoms"

    condition_id: Mapped[int] = mapped_column(
        ForeignKey("conditions.id", ondelete="CASCADE"), primary_key=True
    )
    symptom_id: Mapped[int] = mapped_column(
        ForeignKey("symptoms.id", ondelete="CASCADE"), primary_key=True
    )

    # 0 to 1. How strongly this evidence points at this condition.
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, default=Decimal("0.5"))

    # For categorical evidence: which answer counts as a match.
    expected_value: Mapped[str | None] = mapped_column(String(80), nullable=True)

    condition: Mapped[Condition] = relationship(back_populates="symptom_links")
    symptom: Mapped[Symptom] = relationship()


class DiagnosisSession(Base):
    """One assessment conversation."""

    __tablename__ = "diagnosis_sessions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    status: Mapped[SessionStatus] = mapped_column(
        _enum(SessionStatus, "sessionstatus"), nullable=False, default=SessionStatus.ACTIVE
    )

    # The serialised SessionState. Everything the engine knows so far.
    state: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    emergency_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    engine_type: Mapped[str] = mapped_column(String(20), nullable=False, default="rule")

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    messages: Mapped[list[DiagnosisMessage]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DiagnosisMessage.id",
    )
    result: Mapped[DiagnosisResult | None] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )


class DiagnosisMessage(Base):
    __tablename__ = "diagnosis_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("diagnosis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[MessageRole] = mapped_column(_enum(MessageRole, "messagerole"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[DiagnosisSession] = relationship(back_populates="messages")


class DiagnosisResult(Base):
    """The stored preliminary assessment.

    model_version, engine_type and knowledge_base are recorded on every
    result so any output in the database can be traced to the code and
    data that produced it. A demo-knowledge-base result is distinguishable
    from a DDXPlus one without reading the rows.
    """

    __tablename__ = "diagnosis_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("diagnosis_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    engine_type: Mapped[str] = mapped_column(String(20), nullable=False)
    knowledge_base: Mapped[str] = mapped_column(String(20), nullable=False)
    disclaimer_version: Mapped[str] = mapped_column(String(10), nullable=False)
    general_advice: Mapped[str] = mapped_column(Text, nullable=False)
    warning_signs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[DiagnosisSession] = relationship(back_populates="result")
    items: Mapped[list[DiagnosisResultItem]] = relationship(
        back_populates="result", cascade="all, delete-orphan", order_by="DiagnosisResultItem.rank"
    )


class DiagnosisResultItem(Base):
    __tablename__ = "diagnosis_result_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("diagnosis_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    condition_id: Mapped[int] = mapped_column(ForeignKey("conditions.id"), nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    rank: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    matched_symptom_codes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    result: Mapped[DiagnosisResult] = relationship(back_populates="items")
    condition: Mapped[Condition] = relationship()
