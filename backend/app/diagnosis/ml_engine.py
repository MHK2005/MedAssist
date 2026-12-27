"""MlEngine: trained classifier plus information gain question selection.

Inherits the whole turn loop from RuleEngine, including the order that
matters most: interpret the reply, run the deterministic red-flag check,
and only then score. Three methods are replaced:

    _score_conditions   classifier probabilities instead of weighted overlap
    _select_question    expected information gain instead of coverage
    _should_finish      stop on model confidence instead of score margin

Everything else, including extraction, emergency handling, explanation and
storage, is shared. That is what makes the two engines comparable.
"""

from __future__ import annotations

import numpy as np

from app.core.ddxplus import tokens_for
from app.core.information_gain import best_question
from app.core.model_artifact import ModelArtifact
from app.diagnosis.extract import normalise
from app.diagnosis.interface import QuestionOption, SessionState, TurnResult
from app.diagnosis.knowledge import KnowledgeBase
from app.diagnosis.rule_engine import LlmExtractor, RuleEngine

CHIEF_COMPLAINT = "__chief_complaint__"
MAX_TURNS = 15
MIN_TURNS = 3
CONFIDENT = 0.8

OPENING = (
    "What is bothering you most? Pick the closest match below, or describe it in "
    "your own words."
)


class MlEngine(RuleEngine):
    engine_type = "ml"

    def __init__(
        self,
        kb: KnowledgeBase,
        artifact: ModelArtifact,
        llm_extractor: LlmExtractor | None = None,
    ) -> None:
        super().__init__(kb, llm_extractor)
        self.art = artifact
        self.model_version = artifact.version

    # ---------------------------------------------------------------- turns

    def _opening_options(self) -> list[QuestionOption]:
        return [
            QuestionOption(value=code, label=self.kb.symptoms[code].name)
            for code in self.art.initial_top
            if code in self.kb.symptoms
        ][:10]

    def start(self, state: SessionState) -> TurnResult:
        state.last_asked = CHIEF_COMPLAINT
        state.last_asked_type = "free_text"
        return TurnResult(
            assistant_message=OPENING,
            input_type="free_text",
            state=state,
            is_complete=False,
            suggestions=self._opening_options(),
        )

    def handle_message(self, state: SessionState, message: str) -> TurnResult:
        if state.last_asked == CHIEF_COMPLAINT:
            picked = self._match_opening(message)
            if picked is not None:
                # Treat a tapped complaint as a yes to that question.
                state.last_asked = picked
                state.last_asked_type = "yes_no"
                return super().handle_message(state, "yes")
            state.last_asked = None

        turn = super().handle_message(state, message)

        # Nothing recognised yet: offer the complaint buttons again rather
        # than leaving the patient with an empty text box.
        if not turn.is_complete and not state.present_evidence:
            state.last_asked = CHIEF_COMPLAINT
            state.last_asked_type = "free_text"
            turn.suggestions = self._opening_options()
        return turn

    def _match_opening(self, message: str) -> str | None:
        cleaned = normalise(message)
        for option in self._opening_options():
            if cleaned in (normalise(option.value), normalise(option.label)):
                return option.value
        return None

    # -------------------------------------------------------------- scoring

    def _proba(self, state: SessionState) -> np.ndarray:
        return self.art.predict_proba(tokens_for(state.present_evidence))

    def _score_conditions(self, state: SessionState) -> dict[str, float]:
        proba = self._proba(state)
        return {
            code: float(p)
            for code, p in zip(self.art.conditions, proba, strict=True)
            if code in self.kb.conditions
        }

    def _select_question(self, state: SessionState) -> str | None:
        candidates = self.art.question_candidates(
            asked=set(state.asked_evidence),
            present_codes=set(state.present_evidence),
            allowed=set(self.kb.symptoms),
        )
        code, _gain = best_question(self._proba(state), candidates)
        return code

    def _should_finish(self, state: SessionState) -> bool:
        if state.turn >= MAX_TURNS:
            return True
        if state.turn < MIN_TURNS:
            return False
        return float(self._proba(state).max()) >= CONFIDENT
