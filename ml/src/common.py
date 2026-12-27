"""Paths and DDXPlus file loading, shared by every ML script."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
ARTIFACT_DIR = BACKEND / "app" / "diagnosis" / "artifacts"
REPORTS = ROOT / "ml" / "reports"

# The format helpers live in the backend so the API and the training code
# cannot drift apart. They import nothing that needs a .env.
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.ddxplus import condition_code_map, split_token, token  # noqa: E402

EVIDENCE_FIELDS = ("question_en", "data_type", "is_antecedent")
PATIENT_COLUMNS = ("PATHOLOGY", "EVIDENCES", "INITIAL_EVIDENCE", "DIFFERENTIAL_DIAGNOSIS")


class FormatError(RuntimeError):
    pass


def _find(data_dir: Path, pattern: str) -> Path:
    matches = sorted(data_dir.glob(pattern))
    if not matches:
        raise FormatError(
            f"No file matching {pattern} in {data_dir}. "
            "Download DDXPlus from figshare and unzip it there. See ml/README.md."
        )
    return matches[0]


def load_evidences(data_dir: Path) -> dict[str, dict]:
    data = json.loads(_find(data_dir, "*evidences*.json").read_text(encoding="utf-8"))
    sample = next(iter(data.values()))
    missing = [f for f in EVIDENCE_FIELDS if f not in sample]
    if missing:
        raise FormatError(
            f"release_evidences.json is missing fields {missing}. "
            f"Fields present: {sorted(sample)}. Update app/core/ddxplus.py to match."
        )
    return data


def load_conditions(data_dir: Path) -> dict[str, dict]:
    return json.loads(_find(data_dir, "*conditions*.json").read_text(encoding="utf-8"))


def load_patients(data_dir: Path, split: str, limit: int | None = None, seed: int = 42) -> pd.DataFrame:
    """Load one split. Accepts the .csv or the .zip that contains it."""
    path = None
    for ext in ("csv", "zip"):
        found = sorted(data_dir.glob(f"*{split}*.{ext}"))
        if found:
            path = found[0]
            break
    if path is None:
        raise FormatError(f"No {split} patients file (.csv or .zip) in {data_dir}.")

    frame = pd.read_csv(path)
    missing = [c for c in PATIENT_COLUMNS if c not in frame.columns]
    if missing:
        raise FormatError(f"{path.name} is missing columns {missing}. Has: {list(frame.columns)}")

    if limit is not None and len(frame) > limit:
        # Stratified so rare conditions keep their share.
        # GroupBy.sample rather than groupby().apply(): pandas 3 drops the
        # grouping column from apply() results, which silently deleted
        # PATHOLOGY. Found by running this on a fixture.
        frame = (
            frame.groupby("PATHOLOGY", group_keys=False)
            .sample(frac=limit / len(frame), random_state=seed)
            .reset_index(drop=True)
        )

    frame["EVIDENCES"] = frame["EVIDENCES"].map(ast.literal_eval)
    frame["DIFFERENTIAL_DIAGNOSIS"] = frame["DIFFERENTIAL_DIAGNOSIS"].map(ast.literal_eval)
    return frame


def attach_codes(frame: pd.DataFrame, conditions: dict[str, dict]) -> pd.DataFrame:
    """Map PATHOLOGY and differential names to the shared condition codes."""
    mapping = condition_code_map(conditions)
    unknown = sorted(set(frame["PATHOLOGY"]) - set(mapping))
    if unknown:
        raise FormatError(f"Pathologies not found in the conditions file: {unknown[:5]}")

    frame = frame.copy()
    frame["CODE"] = frame["PATHOLOGY"].map(mapping)
    frame["DDX_CODES"] = frame["DIFFERENTIAL_DIAGNOSIS"].map(
        lambda ddx: [(mapping.get(name, name), prob) for name, prob in ddx]
    )
    return frame


def parents_from(evidences: dict[str, dict]) -> dict[str, str]:
    """Child question -> parent, from the code_question field."""
    out = {}
    for code, info in evidences.items():
        parent = info.get("code_question")
        if parent and parent != code:
            out[code] = parent
    return out


__all__ = [
    "ARTIFACT_DIR", "FormatError", "REPORTS", "attach_codes", "load_conditions",
    "load_evidences", "load_patients", "parents_from", "split_token", "token",
]
