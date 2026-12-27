"""Rationale generation.

Explanations are built from the evidence that actually contributed to a
condition's score. Every sentence traces to a row in condition_symptoms,
so there is nothing here a model invented.

In Phase 3 an LLM may rewrite this text for readability. It is passed the
condition list as fixed input and cannot add, remove or reorder
conditions.
"""

from __future__ import annotations

from app.diagnosis.knowledge import ConditionInfo, KnowledgeBase


def _join(labels: list[str]) -> str:
    if len(labels) == 1:
        return labels[0]
    return f"{', '.join(labels[:-1])} and {labels[-1]}"


def build_rationale(
    condition: ConditionInfo,
    matched_codes: list[str],
    missing_codes: list[str],
    kb: KnowledgeBase,
) -> str:
    if not matched_codes:
        return (
            f"{condition.name} was considered but little of what you described "
            "points towards it."
        )

    matched_labels = [kb.label_for(code).lower() for code in matched_codes]
    sentence = (
        f"You reported {_join(matched_labels)}, which {'are' if len(matched_labels) > 1 else 'is'} "
        f"commonly associated with {condition.name.lower()}."
    )

    # Naming what is missing is as useful as naming what matched, and it
    # keeps the output from reading as a confident verdict.
    if missing_codes:
        missing_labels = [kb.label_for(code).lower() for code in missing_codes[:3]]
        sentence += (
            f" Other features often seen with it, such as {_join(missing_labels)}, "
            "were not reported."
        )

    return sentence
