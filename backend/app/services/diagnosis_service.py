"""Session orchestration for the diagnosis feature.

Owns persistence and the turn loop. The engine owns the reasoning. Keeping
those apart is what lets Phase 3 swap the engine without touching any of
this.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.diagnosis.engine import get_engine
from app.diagnosis.interface import Assessment, SessionState, TurnResult
from app.models.diagnosis import (
    Condition,
    DiagnosisMessage,
    DiagnosisResult,
    DiagnosisResultItem,
    DiagnosisSession,
    MessageRole,
    SessionStatus,
)


class SessionNotFound(Exception):
    pass


class SessionAlreadyComplete(Exception):
    pass


class KnowledgeBaseEmpty(Exception):
    pass


class ResultNotReady(Exception):
    pass


def _load(db: Session, session_id: str, patient_id: int) -> DiagnosisSession:
    """Load a session and confirm it belongs to this patient.

    The ownership check is here rather than in the router because every
    caller needs it. A role check alone would let any patient read any
    other patient's transcript by changing the id in the URL.
    """
    record = db.get(DiagnosisSession, session_id)
    if record is None or record.patient_id != patient_id:
        # Same error either way, so the API does not confirm that an id
        # exists for somebody else.
        raise SessionNotFound
    return record


def _record_message(db: Session, session_id: str, role: MessageRole, content: str) -> None:
    db.add(DiagnosisMessage(session_id=session_id, role=role, content=content))


def start_session(db: Session, patient_id: int) -> tuple[DiagnosisSession, TurnResult]:
    engine = get_engine(db)
    if getattr(engine, "kb", None) is not None and engine.kb.is_empty:
        raise KnowledgeBaseEmpty

    record = DiagnosisSession(patient_id=patient_id, engine_type=engine.engine_type)
    db.add(record)
    db.flush()

    state = SessionState(session_id=record.id)
    turn = engine.start(state)

    record.state = turn.state.to_dict()
    _record_message(db, record.id, MessageRole.ASSISTANT, turn.assistant_message)
    db.commit()
    db.refresh(record)
    return record, turn


def handle_message(
    db: Session, session_id: str, patient_id: int, content: str
) -> tuple[DiagnosisSession, TurnResult]:
    record = _load(db, session_id, patient_id)
    if record.status is not SessionStatus.ACTIVE:
        raise SessionAlreadyComplete

    engine = get_engine(db)
    state = SessionState.from_dict(record.state)
    state.session_id = record.id

    _record_message(db, record.id, MessageRole.USER, content)
    turn = engine.handle_message(state, content)

    record.state = turn.state.to_dict()
    _record_message(db, record.id, MessageRole.ASSISTANT, turn.assistant_message)

    if turn.emergency is not None:
        record.status = SessionStatus.ESCALATED
        record.emergency_flagged = True
        record.completed_at = datetime.now(UTC)
        _record_message(db, record.id, MessageRole.SYSTEM, turn.emergency.advice)
    elif turn.is_complete:
        record.status = SessionStatus.COMPLETED
        record.completed_at = datetime.now(UTC)
        _store_assessment(db, record, engine.assess(turn.state))

    db.commit()
    db.refresh(record)
    return record, turn


def complete_session(db: Session, session_id: str, patient_id: int) -> DiagnosisSession:
    """Finish early, from whatever has been collected so far."""
    record = _load(db, session_id, patient_id)
    if record.status is not SessionStatus.ACTIVE:
        return record

    engine = get_engine(db)
    state = SessionState.from_dict(record.state)
    state.session_id = record.id

    record.status = SessionStatus.COMPLETED
    record.completed_at = datetime.now(UTC)
    _store_assessment(db, record, engine.assess(state))

    db.commit()
    db.refresh(record)
    return record


def _store_assessment(db: Session, record: DiagnosisSession, assessment: Assessment) -> None:
    result = DiagnosisResult(
        session_id=record.id,
        model_version=assessment.model_version,
        engine_type=assessment.engine_type,
        knowledge_base=assessment.knowledge_base,
        disclaimer_version=assessment.disclaimer_version,
        general_advice=assessment.general_advice,
        warning_signs=assessment.warning_signs,
    )
    db.add(result)
    db.flush()

    codes = [match.condition_code for match in assessment.conditions]
    id_by_code = {
        row.code: row.id for row in db.scalars(select(Condition).where(Condition.code.in_(codes)))
    }

    for rank, match in enumerate(assessment.conditions, start=1):
        condition_id = id_by_code.get(match.condition_code)
        if condition_id is None:
            continue
        db.add(
            DiagnosisResultItem(
                result_id=result.id,
                condition_id=condition_id,
                score=Decimal(str(match.score)),
                rank=rank,
                matched_symptom_codes=match.matched_evidence,
                rationale=match.rationale,
            )
        )


def get_session(db: Session, session_id: str, patient_id: int) -> DiagnosisSession:
    record = _load(db, session_id, patient_id)
    db.refresh(record, ["messages"])
    return record


def get_result(db: Session, session_id: str, patient_id: int) -> DiagnosisResult:
    record = _load(db, session_id, patient_id)
    result = db.scalar(
        select(DiagnosisResult)
        .where(DiagnosisResult.session_id == record.id)
        .options(selectinload(DiagnosisResult.items).selectinload(DiagnosisResultItem.condition))
    )
    if result is None:
        raise ResultNotReady
    return result


def list_sessions(db: Session, patient_id: int) -> list[DiagnosisSession]:
    return list(
        db.scalars(
            select(DiagnosisSession)
            .where(DiagnosisSession.patient_id == patient_id)
            .order_by(DiagnosisSession.started_at.desc())
            .options(
                selectinload(DiagnosisSession.result).selectinload(DiagnosisResult.items),
            )
        )
    )
