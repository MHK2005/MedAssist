"""Free text to evidence codes.

Deliberately simple: normalised substring matching against each symptom's
name and synonym list, longest match first so "sore throat" is not
swallowed by "throat".

This is the RuleEngine's extractor. In Phase 3 the LlmEngine replaces this
step with a schema-constrained model call, and everything it returns is
validated against the same symptom table before it is accepted. The
downstream code does not change either way.
"""

from __future__ import annotations

import re

from app.diagnosis.interface import SessionState
from app.diagnosis.knowledge import KnowledgeBase

_NEGATIONS = ("no ", "not ", "without ", "don't have", "do not have", "haven't", "never had")

YES_WORDS = {"yes", "yeah", "yep", "y", "correct", "true", "i do", "i have"}
NO_WORDS = {"no", "nope", "n", "none", "negative", "i don't", "i do not"}


def normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9\s']", " ", text.lower()).strip()


def _is_negated(haystack: str, term: str) -> bool:
    """True if the term is preceded by a negation within a short window."""
    index = haystack.find(term)
    if index == -1:
        return False
    window = haystack[max(0, index - 20) : index]
    return any(negation in window for negation in _NEGATIONS)


def extract_evidence(text: str, kb: KnowledgeBase) -> tuple[dict[str, bool], list[str]]:
    """Return (present, absent) evidence codes found in the text."""
    haystack = f" {normalise(text)} "
    present: dict[str, bool] = {}
    absent: list[str] = []

    # Longest terms first so a specific phrase wins over a generic one.
    terms: list[tuple[str, str]] = []
    for code, symptom in kb.symptoms.items():
        for term in [symptom.name, *symptom.synonyms]:
            terms.append((normalise(term), code))
    terms.sort(key=lambda pair: len(pair[0]), reverse=True)

    matched_spans: list[tuple[int, int]] = []
    for term, code in terms:
        if not term or code in present or code in absent:
            continue
        index = haystack.find(f" {term} ")
        if index == -1:
            continue
        # Skip a term that sits inside an already matched longer phrase.
        if any(start <= index < end for start, end in matched_spans):
            continue
        matched_spans.append((index, index + len(term) + 2))

        if _is_negated(haystack, term):
            absent.append(code)
        else:
            present[code] = True

    return present, absent


def interpret_answer(
    text: str, state: SessionState, kb: KnowledgeBase
) -> tuple[dict[str, object], list[str]]:
    """Read one patient reply in the context of the question just asked."""
    cleaned = normalise(text)
    present: dict[str, object] = {}
    absent: list[str] = []
    asked = state.last_asked

    if asked and asked in kb.symptoms:
        symptom = kb.symptoms[asked]

        if state.last_asked_type == "yes_no":
            if cleaned in YES_WORDS or cleaned.startswith(("yes", "yeah", "yep")):
                present[asked] = True
                return present, absent
            if cleaned in NO_WORDS or cleaned.startswith(("no", "nope")):
                absent.append(asked)
                return present, absent

        if state.last_asked_type in ("choice", "multi_choice") and symptom.options:
            chosen = [
                value
                for value, label in symptom.options
                if cleaned == normalise(value) or normalise(label) in cleaned
            ]
            if chosen:
                present[asked] = chosen if state.last_asked_type == "multi_choice" else chosen[0]
                return present, absent

    # Either no question was pending or the reply was free text.
    found_present, found_absent = extract_evidence(text, kb)
    present.update(found_present)
    absent.extend(found_absent)

    # A reply to a binary question that mentioned nothing recognisable is
    # treated as a no, so the same question is not asked twice.
    if asked and asked not in present and asked not in absent and state.last_asked_type == "yes_no":
        absent.append(asked)

    return present, absent
