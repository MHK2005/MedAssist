"""In-memory snapshot of the knowledge base.

The engine reads the symptom and condition tables once per request rather
than issuing a query per scoring step. At demo size this is a few hundred
rows; at DDXPlus size (49 conditions, 223 evidences) it is still small
enough to load eagerly.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.diagnosis import Condition, EvidenceType, Symptom


@dataclass
class SymptomInfo:
    code: str
    name: str
    question_text: str
    evidence_type: EvidenceType
    synonyms: list[str]
    is_red_flag: bool
    is_antecedent: bool
    parent_code: str | None
    options: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ConditionInfo:
    code: str
    name: str
    description: str | None
    specialty: str | None
    urgency_level: int
    general_advice: str | None
    # symptom code -> (weight, expected_value)
    weights: dict[str, tuple[float, str | None]] = field(default_factory=dict)

    @property
    def total_weight(self) -> float:
        return sum(weight for weight, _ in self.weights.values())


@dataclass
class KnowledgeBase:
    symptoms: dict[str, SymptomInfo]
    conditions: dict[str, ConditionInfo]
    source: str

    def label_for(self, code: str) -> str:
        symptom = self.symptoms.get(code)
        return symptom.name if symptom else code

    def red_flag_codes(self) -> set[str]:
        return {code for code, s in self.symptoms.items() if s.is_red_flag}

    @property
    def is_empty(self) -> bool:
        return not self.symptoms or not self.conditions


def load_knowledge_base(db: Session) -> KnowledgeBase:
    symptom_rows = db.scalars(select(Symptom).options(selectinload(Symptom.options))).all()
    condition_rows = db.scalars(
        select(Condition).options(selectinload(Condition.symptom_links))
    ).all()

    symptoms = {
        row.code: SymptomInfo(
            code=row.code,
            name=row.name,
            question_text=row.question_text,
            evidence_type=row.evidence_type,
            synonyms=list(row.synonyms or []),
            is_red_flag=row.is_red_flag,
            is_antecedent=row.is_antecedent,
            parent_code=row.parent_code,
            options=[(o.value, o.label) for o in row.options],
        )
        for row in symptom_rows
    }

    symptom_code_by_id = {row.id: row.code for row in symptom_rows}

    conditions: dict[str, ConditionInfo] = {}
    for row in condition_rows:
        weights: dict[str, tuple[float, str | None]] = {}
        for link in row.symptom_links:
            code = symptom_code_by_id.get(link.symptom_id)
            if code is not None:
                weights[code] = (float(link.weight), link.expected_value)
        conditions[row.code] = ConditionInfo(
            code=row.code,
            name=row.name,
            description=row.description,
            specialty=row.specialty,
            urgency_level=row.urgency_level,
            general_advice=row.general_advice,
            weights=weights,
        )

    source = condition_rows[0].source.value if condition_rows else "demo"
    return KnowledgeBase(symptoms=symptoms, conditions=conditions, source=source)
