"""DEMO knowledge base. Placeholder content, not a trained model.

Read this before using anything here in a report.

Every row created by this script is stamped `source = "demo"`, and every
assessment produced from it carries `knowledge_base: "demo"` in the API
response, which the interface shows as a banner. This exists so the chat
flow, the API contract and the UI can be built and tested before DDXPlus
is imported.

The symptom and condition associations below are ordinary textbook
associations for a handful of common, low-controversy conditions. They
were not derived from data, they were not validated by a clinician, and
no accuracy claim of any kind may be made from them. They are scaffolding.

Phase 3 replaces this entirely with a DDXPlus import, at which point rows
here can be deleted by filtering on source.

    cd backend
    python -m seeds.demo_knowledge_base
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.diagnosis import (
    Condition,
    ConditionSymptom,
    EvidenceType,
    KnowledgeSource,
    Symptom,
    SymptomOption,
)

# code, name, question, synonyms, red flag, body system
SYMPTOMS: list[tuple[str, str, str, list[str], bool, str]] = [
    ("fever", "Fever", "Do you have a fever or feel hot and shivery?",
     ["temperature", "high temperature", "feverish", "hot", "chills"], False, "general"),
    ("cough", "Cough", "Do you have a cough?",
     ["coughing", "dry cough", "chesty cough"], False, "respiratory"),
    ("sore_throat", "Sore throat", "Is your throat sore or painful when you swallow?",
     ["throat pain", "painful throat", "scratchy throat"], False, "ent"),
    ("runny_nose", "Runny or blocked nose", "Do you have a runny or blocked nose?",
     ["blocked nose", "stuffy nose", "nasal congestion", "congestion", "snot"], False, "ent"),
    ("sneezing", "Sneezing", "Have you been sneezing a lot?",
     ["sneeze", "sneezes"], False, "ent"),
    ("headache", "Headache", "Do you have a headache?",
     ["head pain", "head ache", "migraine pain"], False, "neurological"),
    ("body_aches", "Body aches", "Are your muscles or body aching?",
     ["muscle pain", "aching muscles", "aches", "myalgia", "sore muscles"], False, "general"),
    ("fatigue", "Unusual tiredness", "Do you feel unusually tired or drained?",
     ["tired", "tiredness", "exhausted", "exhaustion", "no energy", "weak"], False, "general"),
    ("nausea", "Nausea", "Do you feel sick or nauseous?",
     ["feeling sick", "queasy", "sick to my stomach"], False, "digestive"),
    ("vomiting", "Vomiting", "Have you been vomiting?",
     ["throwing up", "being sick", "vomit", "puking"], False, "digestive"),
    ("diarrhoea", "Diarrhoea", "Do you have diarrhoea?",
     ["loose stools", "loose motions", "runny stools", "diarrhea"], False, "digestive"),
    ("abdominal_pain", "Stomach pain", "Do you have pain in your stomach or abdomen?",
     ["stomach ache", "belly pain", "tummy pain", "abdominal cramps", "stomach cramps"],
     False, "digestive"),
    ("itchy_eyes", "Itchy or watery eyes", "Are your eyes itchy or watery?",
     ["watery eyes", "eye irritation", "itching eyes"], False, "ent"),
    ("light_sensitivity", "Sensitivity to light", "Does bright light make things worse?",
     ["photophobia", "light hurts", "bright light bothers me"], False, "neurological"),
    ("throbbing_head_pain", "Throbbing head pain on one side",
     "Is the head pain throbbing, and mostly on one side?",
     ["pounding head", "one sided headache", "pulsating headache"], False, "neurological"),
    ("swollen_glands", "Swollen glands in the neck",
     "Do you have swollen or tender glands in your neck?",
     ["swollen neck glands", "swollen lymph nodes", "tender neck"], False, "ent"),
    ("loss_of_smell", "Loss of smell or taste", "Have you lost your sense of smell or taste?",
     ["cannot smell", "no taste", "lost taste", "anosmia"], False, "ent"),
    # Red flags. Ordinary emergency warning signs, checked deterministically.
    ("chest_pain", "Severe chest pain", "Do you have severe pain or tightness in your chest?",
     ["chest tightness", "crushing chest pain", "pain in my chest", "chest pressure"],
     True, "cardiac"),
    ("breathing_difficulty", "Difficulty breathing",
     "Are you struggling to breathe or short of breath at rest?",
     ["can't breathe", "cannot breathe", "shortness of breath", "breathless",
      "struggling to breathe", "gasping"], True, "respiratory"),
    ("confusion", "New confusion", "Are you confused, or is it hard to think clearly?",
     ["disoriented", "not making sense", "cannot think straight", "muddled"],
     True, "neurological"),
    ("one_sided_weakness", "Weakness on one side",
     "Do you have weakness or numbness on one side of your body, or a drooping face?",
     ["face drooping", "arm weakness", "cannot move one side", "numb on one side",
      "slurred speech"], True, "neurological"),
    ("severe_bleeding", "Severe bleeding", "Are you bleeding heavily, or bleeding that will not stop?",
     ["heavy bleeding", "bleeding heavily", "blood loss", "bleeding that won't stop"],
     True, "general"),
    ("stiff_neck_rash", "Stiff neck with a rash",
     "Do you have a stiff neck together with a rash that does not fade when pressed?",
     ["stiff neck", "neck stiffness with rash", "non blanching rash"], True, "general"),
]

# Categorical evidence, to exercise the non-binary path before DDXPlus.
DURATION_OPTIONS = [
    ("under_24h", "Less than a day"),
    ("1_3_days", "1 to 3 days"),
    ("4_7_days", "4 to 7 days"),
    ("over_week", "More than a week"),
]

# code, name, specialty, urgency, advice, {symptom: weight}
CONDITIONS: list[tuple[str, str, str, int, str, dict[str, float]]] = [
    (
        "common_cold", "Common cold", "general_medicine", 1,
        "Most colds settle on their own within a week or so.",
        {"runny_nose": 0.9, "sneezing": 0.8, "sore_throat": 0.7, "cough": 0.6,
         "headache": 0.3, "fatigue": 0.3, "fever": 0.2},
    ),
    (
        "influenza", "Influenza (flu)", "general_medicine", 2,
        "Flu usually improves within a week, though tiredness can linger longer.",
        {"fever": 0.9, "body_aches": 0.9, "fatigue": 0.8, "headache": 0.7,
         "cough": 0.7, "sore_throat": 0.5, "runny_nose": 0.3},
    ),
    (
        "acute_pharyngitis", "Throat infection (pharyngitis)", "ent", 2,
        "If a sore throat lasts more than a week or you cannot swallow fluids, see a doctor.",
        {"sore_throat": 0.95, "swollen_glands": 0.8, "fever": 0.6,
         "headache": 0.3, "cough": 0.2},
    ),
    (
        "allergic_rhinitis", "Seasonal allergy (allergic rhinitis)", "general_medicine", 1,
        "Symptoms often follow exposure to pollen, dust or animals rather than an infection.",
        {"sneezing": 0.9, "itchy_eyes": 0.9, "runny_nose": 0.85, "cough": 0.2},
    ),
    (
        "migraine", "Migraine", "neurology", 2,
        "A dark quiet room and rest often help during an attack.",
        {"throbbing_head_pain": 0.95, "light_sensitivity": 0.9, "headache": 0.8,
         "nausea": 0.6, "vomiting": 0.4},
    ),
    (
        "gastroenteritis", "Stomach bug (gastroenteritis)", "general_medicine", 2,
        "Small frequent sips of fluid matter more than food in the first day or two.",
        {"diarrhoea": 0.9, "vomiting": 0.85, "nausea": 0.8, "abdominal_pain": 0.7,
         "fever": 0.4, "fatigue": 0.3},
    ),
    (
        "viral_uri", "Viral upper respiratory infection", "general_medicine", 1,
        "Rest and fluids are usually enough for a mild viral infection.",
        {"cough": 0.7, "sore_throat": 0.6, "runny_nose": 0.6, "fever": 0.5,
         "fatigue": 0.5, "loss_of_smell": 0.3, "headache": 0.3},
    ),
]


def main() -> int:
    with SessionLocal() as db:
        # Only demo rows are removed. A DDXPlus import is never touched.
        db.execute(
            delete(ConditionSymptom).where(
                ConditionSymptom.condition_id.in_(
                    select(Condition.id).where(Condition.source == KnowledgeSource.DEMO)
                )
            )
        )
        db.execute(delete(Condition).where(Condition.source == KnowledgeSource.DEMO))
        db.execute(
            delete(SymptomOption).where(
                SymptomOption.symptom_id.in_(
                    select(Symptom.id).where(Symptom.source == KnowledgeSource.DEMO)
                )
            )
        )
        db.execute(delete(Symptom).where(Symptom.source == KnowledgeSource.DEMO))
        db.flush()

        by_code: dict[str, Symptom] = {}
        for code, name, question, synonyms, red_flag, system in SYMPTOMS:
            symptom = Symptom(
                code=code,
                name=name,
                question_text=question,
                evidence_type=EvidenceType.BINARY,
                synonyms=synonyms,
                is_red_flag=red_flag,
                body_system=system,
                source=KnowledgeSource.DEMO,
            )
            db.add(symptom)
            by_code[code] = symptom

        duration = Symptom(
            code="symptom_duration",
            name="How long symptoms have lasted",
            question_text="How long have you had these symptoms?",
            evidence_type=EvidenceType.CATEGORICAL,
            synonyms=[],
            is_red_flag=False,
            body_system="general",
            source=KnowledgeSource.DEMO,
        )
        db.add(duration)
        db.flush()
        for position, (value, label) in enumerate(DURATION_OPTIONS):
            db.add(
                SymptomOption(
                    symptom_id=duration.id, value=value, label=label, position=position
                )
            )

        db.flush()

        for code, name, specialty, urgency, advice, weights in CONDITIONS:
            condition = Condition(
                code=code,
                name=name,
                specialty=specialty,
                urgency_level=urgency,
                general_advice=advice,
                source=KnowledgeSource.DEMO,
            )
            db.add(condition)
            db.flush()
            for symptom_code, weight in weights.items():
                db.add(
                    ConditionSymptom(
                        condition_id=condition.id,
                        symptom_id=by_code[symptom_code].id,
                        weight=Decimal(str(weight)),
                    )
                )

        db.commit()

    print(
        f"Seeded {len(SYMPTOMS) + 1} symptoms and {len(CONDITIONS)} conditions, "
        "all marked source=demo."
    )
    print("This is placeholder content. It is replaced by the DDXPlus import in Phase 3.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
