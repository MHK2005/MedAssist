"""Diagnosis endpoints.

Every route is patient-only and every one checks that the session belongs
to the caller. The ownership check lives in the service layer so it cannot
be forgotten by a new route.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from sqlalchemy import select

from app.db.session import get_db
from app.dependencies import require_patient
from app.diagnosis.interface import DISCLAIMER, SessionState, TurnResult
from app.models.diagnosis import DiagnosisResult, DiagnosisSession, Symptom
from app.models.user import User
from app.schemas.diagnosis import (
    AssessmentOut,
    ConditionMatchOut,
    MessageIn,
    MessageOut,
    SessionDetailOut,
    SessionSummaryOut,
    TurnOut,
)
from app.services import diagnosis_service as service

router = APIRouter(prefix="/diagnosis", tags=["diagnosis"])


def _turn_out(record: DiagnosisSession, turn: TurnResult) -> TurnOut:
    return TurnOut(
        session_id=record.id,
        assistant_message=turn.assistant_message,
        suggestions=[{"value": o.value, "label": o.label} for o in turn.suggestions],
        input_type=turn.input_type,
        is_complete=turn.is_complete,
        emergency=(
            {
                "message": turn.emergency.message,
                "triggered_by": turn.emergency.triggered_by,
                "advice": turn.emergency.advice,
            }
            if turn.emergency
            else None
        ),
        collected=list(turn.state.present_evidence),
        turn=turn.state.turn,
        disclaimer=DISCLAIMER,
    )


def _symptom_labels(db: Session) -> dict[str, str]:
    """code -> display name, so stored codes are never shown to a patient.

    Codes are what gets stored, because they stay stable and traceable
    when the knowledge base is replaced. Labels are a presentation
    concern and are resolved here, at the edge.
    """
    return {code: name for code, name in db.execute(select(Symptom.code, Symptom.name))}


def _assessment_out(
    result: DiagnosisResult, record: DiagnosisSession, labels: dict[str, str]
) -> AssessmentOut:
    state = SessionState.from_dict(record.state)
    return AssessmentOut(
        session_id=record.id,
        conditions=[
            ConditionMatchOut(
                condition_code=item.condition.code,
                condition_name=item.condition.name,
                score=float(item.score),
                matched_evidence_labels=[
                    labels.get(code, code) for code in item.matched_symptom_codes
                ],
                rationale=item.rationale,
                specialty=item.condition.specialty,
                urgency_level=item.condition.urgency_level,
            )
            for item in result.items
        ],
        collected_evidence_labels=[labels.get(code, code) for code in state.present_evidence],
        general_advice=result.general_advice,
        warning_signs=list(result.warning_signs),
        disclaimer=DISCLAIMER,
        disclaimer_version=result.disclaimer_version,
        model_version=result.model_version,
        engine_type=result.engine_type,
        knowledge_base=result.knowledge_base,
        created_at=result.created_at,
    )


@router.post("/sessions", response_model=TurnOut, status_code=status.HTTP_201_CREATED)
def start_session(db: Session = Depends(get_db), user: User = Depends(require_patient)) -> TurnOut:
    """Open an assessment and return the first question."""
    try:
        record, turn = service.start_session(db, user.id)
    except service.KnowledgeBaseEmpty:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "The symptom knowledge base has not been seeded. "
                "Run: python -m seeds.demo_knowledge_base"
            ),
        ) from None
    return _turn_out(record, turn)


@router.post("/sessions/{session_id}/messages", response_model=TurnOut)
def send_message(
    session_id: str,
    payload: MessageIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> TurnOut:
    """Send one patient reply and get the next question or the completion flag."""
    try:
        record, turn = service.handle_message(db, session_id, user.id, payload.content)
    except service.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found.") from None
    except service.SessionAlreadyComplete:
        raise HTTPException(
            status_code=409,
            detail="This assessment is already finished. Start a new one.",
        ) from None
    return _turn_out(record, turn)


@router.post("/sessions/{session_id}/complete", response_model=AssessmentOut)
def complete(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> AssessmentOut:
    """Finish early and assess from whatever has been collected."""
    try:
        record = service.complete_session(db, session_id, user.id)
        result = service.get_result(db, session_id, user.id)
    except service.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found.") from None
    except service.ResultNotReady:
        raise HTTPException(status_code=409, detail="No assessment was produced.") from None
    return _assessment_out(result, record, _symptom_labels(db))


@router.get("/sessions/{session_id}/result", response_model=AssessmentOut)
def get_result(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> AssessmentOut:
    try:
        record = service.get_session(db, session_id, user.id)
        result = service.get_result(db, session_id, user.id)
    except service.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found.") from None
    except service.ResultNotReady:
        raise HTTPException(
            status_code=409,
            detail="This assessment has not finished yet.",
        ) from None
    return _assessment_out(result, record, _symptom_labels(db))


@router.get("/sessions/{session_id}", response_model=SessionDetailOut)
def get_session(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_patient),
) -> SessionDetailOut:
    try:
        record = service.get_session(db, session_id, user.id)
    except service.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found.") from None

    state = SessionState.from_dict(record.state)
    return SessionDetailOut(
        session_id=record.id,
        status=record.status.value,
        emergency_flagged=record.emergency_flagged,
        started_at=record.started_at,
        completed_at=record.completed_at,
        messages=[MessageOut(role=m.role.value, content=m.content, created_at=m.created_at) for m in record.messages],
        collected=list(state.present_evidence),
        turn=state.turn,
    )


@router.get("/sessions", response_model=list[SessionSummaryOut])
def list_sessions(
    db: Session = Depends(get_db), user: User = Depends(require_patient)
) -> list[SessionSummaryOut]:
    records = service.list_sessions(db, user.id)
    return [
        SessionSummaryOut(
            session_id=record.id,
            status=record.status.value,
            emergency_flagged=record.emergency_flagged,
            started_at=record.started_at,
            completed_at=record.completed_at,
            top_condition=(
                record.result.items[0].condition.name
                if record.result and record.result.items
                else None
            ),
        )
        for record in records
    ]
