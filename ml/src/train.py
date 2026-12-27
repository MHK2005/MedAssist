"""Train and compare condition classifiers on DDXPlus.

    python ml/src/train.py --data-dir ml/data/raw

What it does, in order:

1. Loads a stratified subsample of the training split and the official
   validation and test splits, untouched.
2. Adds a masked copy of every training row. The model is trained on
   complete evidence sets, but at serving time it sees whatever three or
   seven answers have been collected so far. Without masking, a model that
   looks excellent on full records can be poor on partial ones. This is the
   single most important training decision; it is stated in the report.
3. Fits several baselines and picks one on VALIDATION top-3, using partial
   (masked) evidence, because that is the condition the model runs under.
4. Evaluates only the chosen model on TEST. The test split is touched once.
5. Builds the P(token | condition) table used for information gain, and
   writes the artifact, a version file and a metrics file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd  # noqa: F401  (loaders return DataFrames)
from scipy import sparse
from sklearn.naive_bayes import BernoulliNB
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

from common import (
    ARTIFACT_DIR,
    REPORTS,
    attach_codes,
    load_conditions,
    load_evidences,
    load_patients,
    parents_from,
    split_token,
)
from metrics import ddx_overlap_at_k, top_k

from app.core.model_artifact import ModelArtifact

MODELS = {
    "logreg": lambda seed: LogisticRegression(max_iter=500, C=1.0),
    "naive_bayes": lambda seed: BernoulliNB(alpha=1.0),
    "decision_tree": lambda seed: DecisionTreeClassifier(random_state=seed, min_samples_leaf=5),
    "random_forest": lambda seed: RandomForestClassifier(
        n_estimators=100, min_samples_leaf=2, n_jobs=-1, random_state=seed
    ),
}


def mask(evidence: list[str], initial: str, rng: np.random.Generator) -> list[str]:
    """Keep the opening complaint and a random 20 to 80 percent of the rest."""
    rest = [e for e in evidence if split_token(e)[0] != initial]
    keep = rng.uniform(0.2, 0.8)
    kept = [e for e in rest if rng.random() < keep]
    opening = [e for e in evidence if split_token(e)[0] == initial] or [initial]
    return opening + kept


def to_matrix(rows: list[list[str]], index: dict[str, int]) -> sparse.csr_matrix:
    """Sparse on purpose. Each patient has a few dozen evidences out of
    roughly a thousand tokens; a dense 300,000 row matrix would need over a
    gigabyte of memory for what is almost entirely zeros."""
    data, cols, indptr = [], [], [0]
    for tokens in rows:
        seen = {index[t] for t in tokens if t in index}
        cols.extend(sorted(seen))
        data.extend([1.0] * len(seen))
        indptr.append(len(cols))
    return sparse.csr_matrix(
        (np.asarray(data, dtype=np.float32), np.asarray(cols), np.asarray(indptr)),
        shape=(len(rows), len(index)),
    )


def likelihood_table(
    rows: list[list[str]], labels: list[str], tokens: list[str], classes: list[str]
) -> np.ndarray:
    """P(token | condition) with add-one smoothing, from UNMASKED training rows."""
    tok_index = {t: i for i, t in enumerate(tokens)}
    cls_index = {c: i for i, c in enumerate(classes)}
    counts = np.zeros((len(tokens), len(classes)))
    totals = np.zeros(len(classes))
    for evidence, label in zip(rows, labels, strict=True):
        c = cls_index[label]
        totals[c] += 1
        for tok in set(evidence):
            if tok in tok_index:
                counts[tok_index[tok], c] += 1
    return (counts + 1) / (totals + 2)


def evaluate(model, x, frame, classes) -> dict[str, float]:
    proba = model.predict_proba(x)
    truth = frame["CODE"].tolist()
    return {
        "top1": round(top_k(proba, classes, truth, 1), 4),
        "top3": round(top_k(proba, classes, truth, 3), 4),
        "ddx_overlap_at_5": round(ddx_overlap_at_k(proba, classes, frame["DDX_CODES"].tolist(), 5), 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("ml/data/raw"))
    parser.add_argument("--out", type=Path, default=ARTIFACT_DIR)
    parser.add_argument("--train-rows", type=int, default=150_000)
    parser.add_argument("--eval-rows", type=int, default=30_000)
    parser.add_argument("--models", default="logreg,naive_bayes,decision_tree,random_forest")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    started = time.time()

    evidences = load_evidences(args.data_dir)
    conditions = load_conditions(args.data_dir)
    print(f"{len(evidences)} evidences, {len(conditions)} conditions")

    train = attach_codes(load_patients(args.data_dir, "train", args.train_rows, args.seed), conditions)
    valid = attach_codes(load_patients(args.data_dir, "validate", args.eval_rows, args.seed), conditions)
    test = attach_codes(load_patients(args.data_dir, "test", args.eval_rows, args.seed), conditions)
    print(f"rows: train {len(train)}, validate {len(valid)}, test {len(test)}")

    train_rows = train["EVIDENCES"].tolist()
    masked_rows = [mask(e, i, rng) for e, i in zip(train_rows, train["INITIAL_EVIDENCE"], strict=True)]

    tokens = sorted({tok for row in train_rows for tok in row})
    index = {t: i for i, t in enumerate(tokens)}

    x_train = to_matrix(train_rows + masked_rows, index)
    y_train = train["CODE"].tolist() * 2

    x_valid_full = to_matrix(valid["EVIDENCES"].tolist(), index)
    valid_masked = [mask(e, i, rng) for e, i in zip(valid["EVIDENCES"], valid["INITIAL_EVIDENCE"], strict=True)]
    x_valid_masked = to_matrix(valid_masked, index)

    results: dict[str, dict] = {}
    fitted = {}
    for name in [m.strip() for m in args.models.split(",") if m.strip()]:
        t0 = time.time()
        model = MODELS[name](args.seed).fit(x_train, y_train)
        classes = list(model.classes_)
        results[name] = {
            "validation_full_evidence": evaluate(model, x_valid_full, valid, classes),
            "validation_partial_evidence": evaluate(model, x_valid_masked, valid, classes),
            "fit_seconds": round(time.time() - t0, 1),
        }
        fitted[name] = model
        print(f"{name:14s} {results[name]}")

    best = max(results, key=lambda n: (
        results[n]["validation_partial_evidence"]["top3"],
        results[n]["validation_partial_evidence"]["top1"],
    ))
    model = fitted[best]
    classes = list(model.classes_)
    print(f"\nselected: {best} (highest validation top-3 on partial evidence)")

    # The test split is used exactly once, on the chosen model.
    test_masked = [mask(e, i, rng) for e, i in zip(test["EVIDENCES"], test["INITIAL_EVIDENCE"], strict=True)]
    test_metrics = {
        "full_evidence": evaluate(model, to_matrix(test["EVIDENCES"].tolist(), index), test, classes),
        "partial_evidence": evaluate(model, to_matrix(test_masked, index), test, classes),
    }
    print(f"test: {test_metrics}")

    question_tokens: dict[str, list[str]] = {}
    for tok in tokens:
        code, _ = split_token(tok)
        question_tokens.setdefault(code, []).append(tok)

    initial_top = train["INITIAL_EVIDENCE"].value_counts().head(12).index.tolist()

    fingerprint = hashlib.sha1(
        json.dumps([best, args.train_rows, args.seed, len(tokens)]).encode()
    ).hexdigest()[:8]
    version = f"ddxplus-{best}-{datetime.now(UTC):%Y%m%d}-{fingerprint}"

    metrics = {
        "version": version,
        "selected_model": best,
        "selection_rule": "highest validation top-3 on partial evidence, then top-1",
        "comparison": results,
        "test": test_metrics,
        "rows": {"train": len(train), "validate": len(valid), "test": len(test)},
        "features": len(tokens),
        "conditions": len(classes),
        "seed": args.seed,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "caveat": (
            "DDXPlus is synthetic. These figures measure recovery of labels "
            "produced by the dataset's generator, not diagnostic accuracy."
        ),
    }

    artifact = ModelArtifact(
        model=model,
        version=version,
        feature_tokens=tokens,
        conditions=classes,
        likelihood=likelihood_table(train_rows, train["CODE"].tolist(), tokens, classes),
        question_tokens=question_tokens,
        parents=parents_from(evidences),
        initial_top=initial_top,
        metrics=metrics,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    artifact.save(args.out / "model.joblib")
    (args.out / "version.json").write_text(json.dumps({"version": version}, indent=2))
    (args.out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"metrics-{version}.json").write_text(json.dumps(metrics, indent=2))

    print(f"\nwrote {args.out / 'model.joblib'} in {time.time() - started:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
