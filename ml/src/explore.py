"""First look at DDXPlus. Run this before anything else.

    python ml/src/explore.py --data-dir ml/data/raw

Prints the facts the schema was designed around, so they are checked
against the real files rather than assumed. If a field name in
app/core/ddxplus.py is wrong, this is where it shows up.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from common import load_conditions, load_evidences, load_patients, parents_from


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("ml/data/raw"))
    args = parser.parse_args()

    evidences = load_evidences(args.data_dir)
    conditions = load_conditions(args.data_dir)

    types = Counter(info["data_type"] for info in evidences.values())
    antecedents = sum(bool(info["is_antecedent"]) for info in evidences.values())
    parents = parents_from(evidences)

    print(f"evidences: {len(evidences)}")
    print(f"  by type (B binary, C categorical, M multi-choice): {dict(types)}")
    print(f"  antecedents: {antecedents}, symptoms: {len(evidences) - antecedents}")
    print(f"  nested under a parent question: {len(parents)}")
    print(f"conditions: {len(conditions)}")

    sample_key = next(iter(conditions))
    print(f"  fields on a condition: {sorted(conditions[sample_key])}")
    severities = Counter(info.get("severity") for info in conditions.values())
    print(f"  severity values: {dict(sorted(severities.items(), key=str))}")
    print("  CHECK: is severity 1 the most or the least severe? The importer does not map it yet.")

    for code in list(evidences)[:3]:
        info = evidences[code]
        print(f"\n  {code} [{info['data_type']}] {info['question_en']}")
        if info.get("possible-values"):
            print(f"    values: {info['possible-values'][:6]}")

    train = load_patients(args.data_dir, "train", limit=20_000)
    lengths = train["EVIDENCES"].map(len)
    print(f"\ntrain sample: {len(train)} rows")
    print(f"  evidences per patient: min {lengths.min()}, median {lengths.median()}, max {lengths.max()}")
    print(f"  most common opening complaints: {train['INITIAL_EVIDENCE'].value_counts().head(8).to_dict()}")
    print(f"  pathology balance, largest and smallest: "
          f"{train['PATHOLOGY'].value_counts().iloc[[0, -1]].to_dict()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
