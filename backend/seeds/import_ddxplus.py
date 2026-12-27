"""Replace the demo knowledge base with DDXPlus.

    cd backend
    python -m seeds.import_ddxplus --data-dir ../ml/data/raw

What it changes:

- Deletes demo conditions and demo symptoms. Red-flag rows are kept. They
  are curated emergency signs, not dataset content, and deleting them would
  switch off emergency detection.
- Inserts every DDXPlus evidence as a symptom, with its answer options and
  its parent question, and every pathology as a condition linked to the
  evidences the dataset lists for it.

What it does not do:

- Map DDXPlus severity to urgency. Which end of the scale is most severe has
  not been verified against the dataset documentation, so every imported
  condition gets urgency 2 until someone checks. Run ml/src/explore.py.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, select

from app.core.ddxplus import condition_code_map, short_label, slug, specialty_for_icd
from app.db.session import SessionLocal
from app.models.diagnosis import (
    Condition,
    ConditionSymptom,
    EvidenceType,
    KnowledgeSource,
    Symptom,
    SymptomOption,
)

TYPE_MAP = {"B": EvidenceType.BINARY, "C": EvidenceType.CATEGORICAL, "M": EvidenceType.MULTI_CHOICE}

_STOP = set("""a an the and or of in on at to for with your you do have has had any
ever been are is was were does did feel feeling there this that from into than more
most very other some which when where what how often recently currently""".split())


def keyword_synonyms(evidences: dict[str, dict]) -> dict[str, list[str]]:
    """Words that appear in exactly one evidence's question.

    DDXPlus has no synonym lists, so free text would match nothing. A word
    unique to one question ("diarrhea", "palpitations") is a safe signal
    for that question. Common words are skipped because they would match
    several questions. Coverage is partial by design; the optional LLM
    extractor exists to close that gap.
    """
    words_by_code = {
        code: {w for w in re.findall(r"[a-z]+", info.get("question_en", "").lower())
               if len(w) >= 5 and w not in _STOP}
        for code, info in evidences.items()
    }
    counts = Counter(w for words in words_by_code.values() for w in words)
    return {code: sorted(w for w in words if counts[w] == 1)[:3] for code, words in words_by_code.items()}


def value_label(info: dict, value: str) -> str:
    meaning = info.get("value_meaning", {}).get(str(value))
    if isinstance(meaning, dict):
        return str(meaning.get("en") or meaning.get("fr") or value)[:160]
    return str(value)[:160]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("../ml/data/raw"))
    args = parser.parse_args()

    evidence_file = next(args.data_dir.glob("*evidences*.json"), None)
    condition_file = next(args.data_dir.glob("*conditions*.json"), None)
    if evidence_file is None or condition_file is None:
        print(f"DDXPlus JSON files not found in {args.data_dir}. See ml/README.md.")
        return 1

    evidences = json.loads(evidence_file.read_text(encoding="utf-8"))
    conditions = json.loads(condition_file.read_text(encoding="utf-8"))
    synonyms = keyword_synonyms(evidences)
    codes = condition_code_map(conditions)

    with SessionLocal() as db:
        demo_symptom_ids = select(Symptom.id).where(
            Symptom.source == KnowledgeSource.DEMO, Symptom.is_red_flag.is_(False)
        )
        db.execute(delete(ConditionSymptom).where(ConditionSymptom.symptom_id.in_(demo_symptom_ids)))
        db.execute(delete(SymptomOption).where(SymptomOption.symptom_id.in_(demo_symptom_ids)))
        db.execute(delete(Condition).where(Condition.source.in_(
            [KnowledgeSource.DEMO, KnowledgeSource.DDXPLUS])))
        db.execute(delete(Symptom).where(
            (Symptom.source == KnowledgeSource.DDXPLUS)
            | ((Symptom.source == KnowledgeSource.DEMO) & Symptom.is_red_flag.is_(False))
        ))
        db.flush()

        by_code: dict[str, Symptom] = {}
        for code, info in evidences.items():
            question = info.get("question_en") or code
            parent = info.get("code_question")
            symptom = Symptom(
                code=code,
                name=short_label(question),
                question_text=question[:300],
                evidence_type=TYPE_MAP.get(info.get("data_type"), EvidenceType.BINARY),
                synonyms=synonyms.get(code, []),
                is_antecedent=bool(info.get("is_antecedent")),
                parent_code=parent if parent and parent != code else None,
                is_red_flag=False,
                source=KnowledgeSource.DDXPLUS,
            )
            db.add(symptom)
            by_code[code] = symptom
        db.flush()

        for code, info in evidences.items():
            if info.get("data_type") in ("C", "M"):
                for position, value in enumerate(info.get("possible-values") or []):
                    db.add(SymptomOption(symptom_id=by_code[code].id, value=str(value),
                                         label=value_label(info, value), position=position))

        linked = 0
        for key, info in conditions.items():
            english = info.get("cond-name-eng") or info.get("condition_name") or key
            icd = info.get("icd10-id")
            condition = Condition(
                code=codes.get(key, slug(english)),
                name=str(english)[:160],
                description=None,
                specialty=specialty_for_icd(icd if isinstance(icd, str) else None),
                urgency_level=2,
                general_advice=None,
                source=KnowledgeSource.DDXPLUS,
            )
            db.add(condition)
            db.flush()
            for evidence_code in {**info.get("symptoms", {}), **info.get("antecedents", {})}:
                if evidence_code in by_code:
                    db.add(ConditionSymptom(condition_id=condition.id,
                                            symptom_id=by_code[evidence_code].id,
                                            weight=Decimal("1.0")))
                    linked += 1

        db.commit()

    kept = "red-flag rows kept for deterministic emergency detection"
    print(f"Imported {len(evidences)} evidences, {len(conditions)} conditions, {linked} links. {kept}.")
    print("Urgency is 2 for every imported condition until severity is verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
