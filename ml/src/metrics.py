"""Evaluation metrics.

Reported as retrieval of the label a synthetic generator assigned, never as
diagnostic accuracy. See docs/ai-safety.md.
"""

from __future__ import annotations

import numpy as np


def top_k(proba: np.ndarray, classes: list[str], truth: list[str], k: int) -> float:
    """Fraction of rows whose true code is among the k highest scores."""
    order = np.argsort(-proba, axis=1)[:, :k]
    labels = np.asarray(classes)[order]
    return float(np.mean([t in row for t, row in zip(truth, labels, strict=True)]))


def ddx_overlap_at_k(
    proba: np.ndarray, classes: list[str], ddx: list[list[tuple[str, float]]], k: int = 5
) -> float:
    """How much of the ground-truth differential the model recovers.

    For each patient: take the top k conditions of the dataset's own
    differential (by its probability) and the model's top k. Report the
    fraction of the former found in the latter, averaged over patients.
    """
    order = np.argsort(-proba, axis=1)[:, :k]
    predicted = np.asarray(classes)[order]
    scores = []
    for row, differential in zip(predicted, ddx, strict=True):
        truth = [code for code, _ in sorted(differential, key=lambda x: -x[1])[:k]]
        if truth:
            scores.append(len(set(truth) & set(row)) / len(truth))
    return float(np.mean(scores)) if scores else 0.0
