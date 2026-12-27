"""Next-question selection by expected information gain. Phase 3.

Given the classifier's current distribution over conditions, choose the
unasked evidence whose answer would reduce the entropy of that
distribution the most. This is what makes the classifier load-bearing
rather than decorative: remove it and the conversation has no policy.
"""

from app.diagnosis.interface import SessionState


def next_question(state: SessionState, distribution: dict[str, float]) -> str:
    raise NotImplementedError("Information gain selection is implemented in Phase 3.")


def entropy(distribution: dict[str, float]) -> float:
    raise NotImplementedError("Implemented in Phase 3.")
