"""The trained model plus everything needed to use it.

One joblib file holds the classifier, the feature vocabulary, the
P(token | condition) table for information gain, and the metadata that
gets stamped onto every result. Loading it needs NumPy, scikit-learn and
joblib, and nothing from the application, so the offline simulation and
the API use the same object.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.core.information_gain import outcome_matrix


@dataclass
class ModelArtifact:
    model: Any
    version: str
    feature_tokens: list[str]
    #: Condition codes in the column order of predict_proba.
    conditions: list[str]
    #: P(token | condition), shape (n_tokens, n_conditions).
    likelihood: np.ndarray
    #: Question code -> the tokens its answers produce.
    question_tokens: dict[str, list[str]]
    #: Child question code -> parent code. Children are only asked once the
    #: parent is known to be present.
    parents: dict[str, str] = field(default_factory=dict)
    #: Most common opening complaints in training, for the first turn.
    initial_top: list[str] = field(default_factory=list)
    trained_on: str = "ddxplus"
    metrics: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.token_index = {tok: i for i, tok in enumerate(self.feature_tokens)}

    # ------------------------------------------------------------ inference

    def encode(self, tokens: list[str]) -> np.ndarray:
        """One row, one column per training token. Unknown tokens are dropped.

        Dropping is correct rather than lossy: a token the model never saw
        carries no learned weight, and red-flag codes live outside the
        dataset vocabulary on purpose.
        """
        row = np.zeros((1, len(self.feature_tokens)), dtype=np.float32)
        for tok in tokens:
            index = self.token_index.get(tok)
            if index is not None:
                row[0, index] = 1.0
        return row

    def predict_proba(self, tokens: list[str]) -> np.ndarray:
        return self.model.predict_proba(self.encode(tokens))[0]

    # ------------------------------------------------------------ questions

    def question_candidates(
        self,
        asked: set[str],
        present_codes: set[str],
        allowed: set[str] | None = None,
    ) -> dict[str, np.ndarray]:
        """P(answer | condition) for every question still worth asking."""
        out: dict[str, np.ndarray] = {}
        for code, toks in self.question_tokens.items():
            if code in asked or code in present_codes:
                continue
            if allowed is not None and code not in allowed:
                continue
            parent = self.parents.get(code)
            if parent and parent not in present_codes:
                continue
            rows = [self.token_index[t] for t in toks if t in self.token_index]
            if rows:
                out[code] = outcome_matrix(toks, self.likelihood[rows])
        return out

    # ------------------------------------------------------------ storage

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Shallow on purpose. asdict() would deep-copy the fitted model.
        payload = {f.name: getattr(self, f.name) for f in fields(self)}
        joblib.dump(payload, path, compress=3)

    @classmethod
    def load(cls, path: Path) -> ModelArtifact:
        payload = joblib.load(path)
        return cls(**payload)
