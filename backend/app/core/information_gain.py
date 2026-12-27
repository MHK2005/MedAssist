"""Expected information gain for next-question selection.

Pure NumPy, no application imports, so the offline simulation in
ml/src/simulate.py runs exactly the code the API runs.

The idea in one paragraph, for the report and the viva:

The classifier gives a distribution P(c) over conditions from the evidence
collected so far. For a candidate question q with possible answers a, we
know from training data how likely each answer is under each condition,
P(a | c). Bayes gives the distribution we would have after hearing a:
P(c | a) proportional to P(c) P(a | c). The expected entropy after asking q
is the average of H(P(c | a)) weighted by how likely each answer is,
P(a) = sum over c of P(c) P(a | c). Information gain is the current entropy
minus that expectation. We ask the question with the largest gain: the one
that, on average, most reduces our uncertainty about the condition.
"""

from __future__ import annotations

import numpy as np

_EPS = 1e-12


def entropy(p: np.ndarray) -> float:
    """Shannon entropy in bits. Zero-probability entries contribute nothing."""
    p = np.asarray(p, dtype=float)
    total = p.sum()
    if total <= 0:
        return 0.0
    p = p / total
    nz = p[p > _EPS]
    return float(-(nz * np.log2(nz)).sum())


def expected_information_gain(prior: np.ndarray, outcome_likelihoods: np.ndarray) -> float:
    """Information gain of one question.

    prior               shape (n_conditions,)            current P(c)
    outcome_likelihoods shape (n_outcomes, n_conditions) P(answer | c)
    """
    prior = np.asarray(prior, dtype=float)
    prior = prior / max(prior.sum(), _EPS)
    lik = np.clip(np.asarray(outcome_likelihoods, dtype=float), 0.0, 1.0)

    joint = lik * prior  # P(a, c)
    p_answer = joint.sum(axis=1)  # P(a)

    expected = 0.0
    for a in range(lik.shape[0]):
        if p_answer[a] > _EPS:
            expected += p_answer[a] * entropy(joint[a] / p_answer[a])

    return entropy(prior) - expected


def outcome_matrix(value_tokens: list[str], likelihood_rows: np.ndarray) -> np.ndarray:
    """Build P(answer | c) for one question.

    likelihood_rows has one row per token of this question, holding
    P(token | c). A binary question has one token, so the answers are
    "present" (that row) and "absent" (one minus it). A categorical question
    has one row per value; "none of these" absorbs the remaining mass.

    Multi-choice values are not mutually exclusive, so treating them as
    exclusive outcomes is an approximation. The clip keeps it a valid
    distribution. Stated in the report.
    """
    rows = np.clip(np.asarray(likelihood_rows, dtype=float), 0.0, 1.0)
    remainder = np.clip(1.0 - rows.sum(axis=0), 0.0, 1.0)
    return np.vstack([rows, remainder])


def best_question(
    prior: np.ndarray, candidates: dict[str, np.ndarray], min_gain: float = 1e-3
) -> tuple[str | None, float]:
    """Pick the candidate with the highest gain, or None below min_gain.

    Ties break on the code, so the same state always yields the same
    question. A reproducible conversation is a testable one.
    """
    best_code: str | None = None
    best_gain = min_gain
    for code in sorted(candidates):
        gain = expected_information_gain(prior, candidates[code])
        if gain > best_gain + 1e-12:
            best_code, best_gain = code, gain
    return best_code, (best_gain if best_code else 0.0)
