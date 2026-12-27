"""LlmEngine: optional. Implemented in Phase 3.

Scope is deliberately narrow. The language model gets two jobs:

  1. map free text to evidence codes that already exist in the database
  2. rewrite rationale text that has already been generated from data

It does not choose questions, rank conditions, or decide emergencies.
Any code it returns that is not in the evidence table is discarded, and
any failure falls back to RuleEngine for that turn.
"""

from app.diagnosis.interface import Assessment, SessionState, TurnResult


class LlmEngine:
    engine_type = "llm"

    def start(self, state: SessionState) -> TurnResult:
        raise NotImplementedError("LlmEngine is implemented in Phase 3.")

    def handle_message(self, state: SessionState, message: str) -> TurnResult:
        raise NotImplementedError("LlmEngine is implemented in Phase 3.")

    def assess(self, state: SessionState) -> Assessment:
        raise NotImplementedError("LlmEngine is implemented in Phase 3.")
