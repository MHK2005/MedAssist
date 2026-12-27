"""Write a tiny FAKE dataset in DDXPlus's file format.

Made-up evidence codes, made-up conditions named Condition A to F, made-up
probabilities. It exists only to prove the training and simulation code
runs end to end. Nothing trained on it means anything, and no number it
produces may appear in a report.

    python ml/tests/make_fixture.py /tmp/fake_ddxplus
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def main(out: Path, rows_per_split: int = 1500, seed: int = 0) -> None:
    rng = np.random.default_rng(seed)
    out.mkdir(parents=True, exist_ok=True)

    evidences = {}
    for i in range(1, 26):
        evidences[f"E_{i}"] = {
            "name": f"E_{i}", "code_question": f"E_{i}",
            "question_en": f"Do you have fake symptom number {i}?",
            "is_antecedent": i > 22, "data_type": "B",
            "possible-values": [], "value_meaning": {}, "default_value": 0,
        }
    # One categorical evidence and one child nested under E_1.
    evidences["E_26"] = {
        "name": "E_26", "code_question": "E_26", "question_en": "How strong is the fake pain?",
        "is_antecedent": False, "data_type": "C", "possible-values": ["V_1", "V_2", "V_3"],
        "value_meaning": {f"V_{j}": {"en": f"level {j}"} for j in (1, 2, 3)}, "default_value": "V_1",
    }
    evidences["E_27"] = {
        "name": "E_27", "code_question": "E_1", "question_en": "Is fake symptom 1 worse at night?",
        "is_antecedent": False, "data_type": "B", "possible-values": [],
        "value_meaning": {}, "default_value": 0,
    }

    names = [f"Condition {c}" for c in "ABCDEF"]
    profiles = {name: rng.choice(np.arange(1, 26), size=7, replace=False) for name in names}
    conditions = {
        name: {"condition_name": name, "cond-name-eng": name, "cond-name-fr": name,
               "icd10-id": ["J06", "I20", "K52", "G43", "L20", "E11"][i], "severity": 3,
               "symptoms": {f"E_{e}": {} for e in profiles[name][:5]},
               "antecedents": {f"E_{e}": {} for e in profiles[name][5:]}}
        for i, name in enumerate(names)
    }
    (out / "release_evidences.json").write_text(json.dumps(evidences))
    (out / "release_conditions.json").write_text(json.dumps(conditions))

    for split in ("train", "validate", "test"):
        rows = []
        for _ in range(rows_per_split):
            name = str(rng.choice(names))
            ev = [f"E_{e}" for e in profiles[name] if rng.random() < 0.8]
            ev += [f"E_{e}" for e in rng.choice(np.arange(1, 26), 2) if rng.random() < 0.15]
            if "E_1" in ev and rng.random() < 0.6:
                ev.append("E_27")
            ev.append(f"E_26_@_V_{rng.integers(1, 4)}")
            ev = sorted({str(e) for e in ev}) or [f"E_{profiles[name][0]}"]
            initial = next(e for e in ev if "_@_" not in e) if any("_@_" not in e for e in ev) else "E_26"
            others = [n for n in names if n != name]
            ddx = [[name, 0.6]] + [[str(n), 0.1] for n in rng.choice(others, 3, replace=False)]
            rows.append({"AGE": int(rng.integers(18, 80)), "SEX": str(rng.choice(["M", "F"])),
                         "PATHOLOGY": name, "EVIDENCES": str(ev),
                         "INITIAL_EVIDENCE": initial, "DIFFERENTIAL_DIAGNOSIS": str(ddx)})
        pd.DataFrame(rows).to_csv(out / f"release_{split}_patients.csv", index=False)
    print(f"wrote a FAKE DDXPlus-format fixture to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/fake_ddxplus"))
