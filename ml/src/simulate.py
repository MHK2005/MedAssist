"""Interactive evaluation: does information gain ask better questions?

    python ml/src/simulate.py --data-dir ml/data/raw

For each test patient, start from their opening complaint, then let a
policy choose questions one at a time. Each question is answered from the
patient's true evidence list. Stop when the model is confident or the turn
limit is reached. Compare three policies:

    information_gain  the policy the API uses
    most_common       ask the most frequent unasked evidence, a fixed order
    random            ask anything unasked

The same artifact, the same stopping rule, the same patients for all three.
The only difference is which question comes next. That isolates the
question policy, which is the claim being tested.

Uses app.core.information_gain and app.core.model_artifact, the same code
the API runs, so the simulated conversation and a real one choose the same
questions.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from common import ARTIFACT_DIR, REPORTS, attach_codes, load_conditions, load_patients, split_token

from app.core.information_gain import best_question, entropy
from app.core.model_artifact import ModelArtifact

POLICIES = ("information_gain", "most_common", "random")


def run_patient(art, evidence, initial, truth, policy, freq_order, rng, max_turns, stop_prob):
    by_code: dict[str, list[str]] = {}
    for tok in evidence:
        by_code.setdefault(split_token(tok)[0], []).append(tok)

    known = list(by_code.get(initial, [initial]))
    asked = {initial}
    present = {initial}
    trace = []

    for turn in range(max_turns + 1):
        proba = art.predict_proba(known)
        ranked = [art.conditions[i] for i in np.argsort(-proba)]
        trace.append(truth == ranked[0])
        if turn == max_turns or proba.max() >= stop_prob:
            break

        candidates = art.question_candidates(asked, present)
        if not candidates:
            break
        if policy == "information_gain":
            code, _ = best_question(proba, candidates)
        elif policy == "most_common":
            code = next((c for c in freq_order if c in candidates), None)
        else:
            code = rng.choice(sorted(candidates))
        if code is None:
            break

        asked.add(code)
        answer = by_code.get(code, [])
        if answer:
            known.extend(answer)
            present.add(code)

    return {
        "turns": len(trace) - 1,
        "top1": truth == ranked[0],
        "top3": truth in ranked[:3],
        "final_entropy": entropy(proba),
        "trace": trace,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("ml/data/raw"))
    parser.add_argument("--artifact", type=Path, default=ARTIFACT_DIR / "model.joblib")
    parser.add_argument("--patients", type=int, default=1000)
    parser.add_argument("--max-turns", type=int, default=15)
    parser.add_argument("--stop-prob", type=float, default=0.8)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    art = ModelArtifact.load(args.artifact)
    conditions = load_conditions(args.data_dir)
    test = attach_codes(load_patients(args.data_dir, "test", args.patients, args.seed), conditions)

    # Frequency order from the likelihood table: how often each question's
    # tokens appear across all conditions.
    weight = {code: float(art.likelihood[[art.token_index[t] for t in toks]].sum())
              for code, toks in art.question_tokens.items()}
    freq_order = sorted(weight, key=lambda c: -weight[c])

    summary = {}
    for policy in POLICIES:
        rng = np.random.default_rng(args.seed)
        runs = [
            run_patient(art, ev, init, code, policy, freq_order, rng, args.max_turns, args.stop_prob)
            for ev, init, code in zip(test["EVIDENCES"], test["INITIAL_EVIDENCE"], test["CODE"], strict=True)
        ]
        curve = np.zeros(args.max_turns + 1)
        for turn in range(args.max_turns + 1):
            # A finished conversation keeps its final answer for later turns.
            curve[turn] = np.mean([r["trace"][min(turn, len(r["trace"]) - 1)] for r in runs])
        summary[policy] = {
            "patients": len(runs),
            "mean_turns": round(float(np.mean([r["turns"] for r in runs])), 2),
            "top1": round(float(np.mean([r["top1"] for r in runs])), 4),
            "top3": round(float(np.mean([r["top3"] for r in runs])), 4),
            "mean_final_entropy_bits": round(float(np.mean([r["final_entropy"] for r in runs])), 3),
            "top1_by_turn": [round(float(v), 4) for v in curve],
        }
        s = summary[policy]
        print(f"{policy:17s} turns {s['mean_turns']:5.2f}  top1 {s['top1']:.3f}  top3 {s['top3']:.3f}")

    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"simulation-{art.version}.json"
    out.write_text(json.dumps({"artifact": art.version, "settings": vars(args) | {
        "data_dir": str(args.data_dir), "artifact": str(args.artifact)}, "results": summary}, indent=2))
    print(f"\nwrote {out}")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(7, 4))
        for policy in POLICIES:
            ax.plot(summary[policy]["top1_by_turn"], label=policy.replace("_", " "))
        ax.set_xlabel("Questions asked")
        ax.set_ylabel("Top-1 recovery of the dataset label")
        ax.set_title("Question policy comparison (synthetic DDXPlus test split)")
        ax.grid(alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(REPORTS / f"simulation-{art.version}.png", dpi=150)
        print(f"wrote {REPORTS / f'simulation-{art.version}.png'}")
    except ImportError:
        print("matplotlib not installed, skipped the plot")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
