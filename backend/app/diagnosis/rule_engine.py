"""RuleEngine: the guaranteed fallback.

No network, no model file, no API key. If this engine stops working the
diagnosis feature has no floor left, so it stays in the codebase for the
life of the project and is not deleted once the classifier lands.

How it works, in four steps per turn:

1. Interpret the reply into evidence codes (app/diagnosis/extract.py).
2. Check red flags deterministically. A hit halts the conversation.
3. Score every condition and pick the next question.
4. Stop when the scores are decisive, when nothing useful is left to ask,
   or at the turn cap.

Step 3's question choice is a coverage heuristic: ask about the evidence
that appears in the most conditions still in contention, weighted by how
plausible those conditions currently are. It is a deliberate stand-in for
the information gain policy in Phase 3, and the two are directly
comparable because both choose from the same candidate set and both are
measured by turns to a stable answer.
"""

from __future__ import annotations

from collections.abc import Callable

from app.diagnosis.explain import build_rationale
from app.diagnosis.interface import (
    Assessment,
    ConditionMatch,
    QuestionOption,
    SessionState,
    TurnResult,
)
from app.diagnosis.knowledge import ConditionInfo, KnowledgeBase
from app.diagnosis.red_flags import check as check_red_flags

MAX_TURNS = 10
MIN_TURNS_BEFORE_FINISH = 3
# Stop early when the leader is this far ahead of the runner-up.
DECISIVE_MARGIN = 0.35
MAX_RESULTS = 3

OPENING_QUESTION = (
    "Tell me what is bothering you. Describe your symptoms in your own words, "
    "for example: I have had a fever and a sore throat since yesterday."
)

NOTHING_MATCHED = (
    "I did not recognise a symptom in that. Could you name what you are feeling "
    "more directly, for example headache, cough, stomach pain or fever?"
)


LlmExtractor = Callable[[str, KnowledgeBase], "tuple[dict[str, object], list[str]] | None"]


class RuleEngine:
    engine_type = "rule"
    model_version = "rule-1.0"

    def __init__(self, kb: KnowledgeBase, llm_extractor: LlmExtractor | None = None) -> None:
        self.kb = kb
        self.llm_extractor = llm_extractor

    # ---------------------------------------------------------------- turns

    def start(self, state: SessionState) -> TurnResult:
        state.last_asked = None
        state.last_asked_type = "free_text"
        return TurnResult(
            assistant_message=OPENING_QUESTION,
            input_type="free_text",
            state=state,
            is_complete=False,
        )

    def handle_message(self, state: SessionState, message: str) -> TurnResult:
        from app.diagnosis.extract import interpret_answer

        was_free_text = state.last_asked_type == "free_text"
        present, absent = interpret_answer(message, state, self.kb)

        if was_free_text:
            log: dict[str, object] = {"turn": state.turn + 1, "rule": sorted(present)}
            if self.llm_extractor is not None:
                llm = self.llm_extractor(message, self.kb)
                if llm is None:
                    log["llm"] = "failed, rule extraction used alone"
                else:
                    llm_present, llm_absent = llm
                    log["llm"] = sorted(llm_present)
                    # The LLM can add evidence. It can never remove what the
                    # rule extractor found, so it cannot suppress a red flag.
                    for code, value in llm_present.items():
                        present.setdefault(code, value)
                    absent = sorted(set(absent) | {c for c in llm_absent if c not in present})
            state.extraction_log.append(log)

        newly_noted = [
            self.kb.label_for(code)
            for code in present
            if code not in state.present_evidence and was_free_text
        ]

        for code, value in present.items():
            state.present_evidence[code] = value
            if code in state.absent_evidence:
                state.absent_evidence.remove(code)
        for code in absent:
            if code not in state.present_evidence and code not in state.absent_evidence:
                state.absent_evidence.append(code)

        for code in list(present) + absent:
            if code not in state.asked_evidence:
                state.asked_evidence.append(code)

        state.turn += 1

        # Step 2. Deterministic, before any scoring.
        emergency = check_red_flags(state, self.kb)
        if emergency is not None:
            state.last_asked = None
            return TurnResult(
                assistant_message=emergency.message,
                input_type="free_text",
                state=state,
                is_complete=True,
                emergency=emergency,
            )

        if not state.present_evidence:
            state.last_asked = None
            state.last_asked_type = "free_text"
            return TurnResult(
                assistant_message=NOTHING_MATCHED,
                input_type="free_text",
                state=state,
                is_complete=False,
            )

        if self._should_finish(state):
            return TurnResult(
                assistant_message=(
                    "Thank you. Based on what you have told me, here is a preliminary "
                    "assessment."
                ),
                input_type="free_text",
                state=state,
                is_complete=True,
            )

        turn = self._ask_next(state)
        if newly_noted and not turn.is_complete:
            turn.assistant_message = f"Noted: {', '.join(newly_noted)}. {turn.assistant_message}"
        return turn

    # ------------------------------------------------------------- questions

    def _ask_next(self, state: SessionState) -> TurnResult:
        code = self._select_question(state)
        if code is None:
            return TurnResult(
                assistant_message=(
                    "Thank you. Based on what you have told me, here is a preliminary "
                    "assessment."
                ),
                input_type="free_text",
                state=state,
                is_complete=True,
            )

        symptom = self.kb.symptoms[code]
        state.last_asked = code
        state.asked_evidence.append(code)

        if symptom.options:
            kind = "multi_choice" if symptom.evidence_type.value == "multi_choice" else "choice"
            suggestions = [QuestionOption(value=v, label=l) for v, l in symptom.options]
        else:
            kind = "yes_no"
            suggestions = [
                QuestionOption(value="yes", label="Yes"),
                QuestionOption(value="no", label="No"),
            ]

        state.last_asked_type = kind
        return TurnResult(
            assistant_message=symptom.question_text,
            input_type=kind,
            state=state,
            is_complete=False,
            suggestions=suggestions,
        )

    def _select_question(self, state: SessionState) -> str | None:
        """Pick the unasked evidence that best separates the live candidates."""
        scores = self._score_conditions(state)
        if not scores:
            return None

        top = max(scores.values())
        # Conditions still worth distinguishing between.
        live = {code: score for code, score in scores.items() if score >= top * 0.4 and score > 0}

        value: dict[str, float] = {}
        for condition_code, plausibility in live.items():
            condition = self.kb.conditions[condition_code]
            for symptom_code, (weight, _) in condition.weights.items():
                if symptom_code in state.asked_evidence:
                    continue
                if symptom_code in state.present_evidence or symptom_code in state.absent_evidence:
                    continue
                symptom = self.kb.symptoms.get(symptom_code)
                if symptom is None:
                    continue
                # A child evidence is only asked once its parent is present.
                if symptom.parent_code and symptom.parent_code not in state.present_evidence:
                    continue
                value[symptom_code] = value.get(symptom_code, 0.0) + weight * plausibility

        if not value:
            return None

        # Sort by value, then by code, so the same state always produces the
        # same question. A reproducible conversation is testable.
        return max(sorted(value), key=lambda code: value[code])

    def _should_finish(self, state: SessionState) -> bool:
        if state.turn >= MAX_TURNS:
            return True
        if state.turn < MIN_TURNS_BEFORE_FINISH:
            return False

        ranked = sorted(self._score_conditions(state).values(), reverse=True)
        if len(ranked) < 2:
            return bool(ranked)
        return (ranked[0] - ranked[1]) >= DECISIVE_MARGIN

    # --------------------------------------------------------------- scoring

    def _score_conditions(self, state: SessionState) -> dict[str, float]:
        """Fraction of each condition's expected evidence that is present,
        reduced by evidence the patient explicitly denied."""
        scores: dict[str, float] = {}

        for code, condition in self.kb.conditions.items():
            if condition.total_weight == 0:
                continue

            matched = 0.0
            denied = 0.0
            for symptom_code, (weight, expected) in condition.weights.items():
                if symptom_code in state.present_evidence:
                    answer = state.present_evidence[symptom_code]
                    if expected is None or answer is True or answer == expected:
                        matched += weight
                    elif isinstance(answer, list) and expected in answer:
                        matched += weight
                elif symptom_code in state.absent_evidence:
                    denied += weight

            raw = (matched - 0.5 * denied) / condition.total_weight
            scores[code] = max(0.0, min(1.0, raw))

        return scores

    # ------------------------------------------------------------ assessment

    def assess(self, state: SessionState) -> Assessment:
        scores = self._score_conditions(state)
        ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
        top = [(code, score) for code, score in ranked if score > 0][:MAX_RESULTS]

        matches: list[ConditionMatch] = []
        for code, score in top:
            condition = self.kb.conditions[code]
            matched_codes = [
                symptom_code
                for symptom_code in condition.weights
                if symptom_code in state.present_evidence
            ]
            missing_codes = [
                symptom_code
                for symptom_code in condition.weights
                if symptom_code not in state.present_evidence
            ]
            matches.append(
                ConditionMatch(
                    condition_code=code,
                    condition_name=condition.name,
                    score=round(score, 4),
                    matched_evidence=matched_codes,
                    matched_evidence_labels=[self.kb.label_for(c) for c in matched_codes],
                    rationale=build_rationale(condition, matched_codes, missing_codes, self.kb),
                    specialty=condition.specialty,
                    urgency_level=condition.urgency_level,
                )
            )

        return Assessment(
            conditions=matches,
            collected_evidence_labels=[
                self.kb.label_for(code) for code in state.present_evidence
            ],
            general_advice=self._advice(matches),
            warning_signs=self._warning_signs(),
            model_version=self.model_version,
            engine_type=self.engine_type,
            knowledge_base=self.kb.source,
        )

    def _advice(self, matches: list[ConditionMatch]) -> str:
        if not matches:
            return (
                "There was not enough information to suggest anything specific. "
                "If your symptoms continue or get worse, please see a doctor."
            )

        urgency = max(match.urgency_level for match in matches)
        lines = [
            "Rest, drink fluids, and keep track of how your symptoms change.",
            "See a doctor within the next few days if this does not start improving.",
            "Arrange to see a doctor soon rather than waiting for this to pass.",
        ]
        base = lines[min(urgency, 3) - 1]

        specific = next(
            (
                self.kb.conditions[match.condition_code].general_advice
                for match in matches
                if self.kb.conditions[match.condition_code].general_advice
            ),
            None,
        )
        return f"{base} {specific}" if specific else base

    def _warning_signs(self) -> list[str]:
        return [
            self.kb.symptoms[code].name
            for code in sorted(self.kb.red_flag_codes())
        ]
