"""DDXPlus format helpers shared by training and serving.

Deliberately imports nothing from the application, so the training
scripts in ml/ can use it without a .env file or a database.

Token scheme, taken directly from how DDXPlus writes evidence lists:

    binary evidence present           E_91
    categorical or multi-choice value E_130_@_V_86

A patient's evidence is a set of these tokens. The classifier's features
are one column per token seen in training. Training and serving both go
through `tokens_for`, so the two cannot encode the same answer differently.

VERIFY against the real files: the field names used below
("question_en", "data_type", "possible-values", "value_meaning",
"code_question", "cond-name-eng", "icd10-id") follow the published
dataset description. Run ml/src/explore.py first; it fails loudly if any
of them is missing.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

SEPARATOR = "_@_"


def token(code: str, value: Any = True) -> str:
    if value is True or value is None:
        return code
    return f"{code}{SEPARATOR}{value}"


def tokens_for(present: dict[str, Any]) -> list[str]:
    """Session evidence (code -> True | value | [values]) to tokens."""
    out: list[str] = []
    for code, value in present.items():
        if value is True:
            out.append(code)
        elif isinstance(value, list):
            out.extend(token(code, v) for v in value)
        elif value not in (False, None, ""):
            out.append(token(code, value))
    return out


def split_token(tok: str) -> tuple[str, str | None]:
    if SEPARATOR in tok:
        code, value = tok.split(SEPARATOR, 1)
        return code, value
    return tok, None


def slug(name: str) -> str:
    """Stable condition code from a DDXPlus pathology name."""
    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    )
    return re.sub(r"[^a-z0-9]+", "_", ascii_name).strip("_")[:80]


_LEADS = (
    "do you have ", "have you ever had ", "have you ever been ", "have you had ",
    "have you been ", "have you ", "are you ", "do you ", "is your ", "is the ",
    "did you ", "does the ", "does your ", "have there been ", "is there ",
)


def short_label(question: str) -> str:
    """Readable label from a DDXPlus question, for chips and summaries.

    "Do you have a fever (either felt or measured with a thermometer)?"
    becomes "A fever".
    """
    text = re.sub(r"\([^)]*\)", "", question).strip().rstrip("?").strip()
    lowered = text.lower()
    for lead in _LEADS:
        if lowered.startswith(lead):
            text = text[len(lead):]
            break
    text = re.sub(r"\s+", " ", text).strip()
    return (text[:1].upper() + text[1:])[:150] if text else question[:150]


ICD_CHAPTER_TO_SPECIALTY = {
    "A": "general_medicine", "B": "general_medicine", "C": "oncology",
    "E": "endocrinology", "F": "psychiatry", "G": "neurology", "I": "cardiology",
    "J": "pulmonology", "K": "gastroenterology", "L": "dermatology",
    "M": "orthopedics", "N": "urology", "O": "gynecology", "T": "general_medicine",
}


def specialty_for_icd(icd10: str | None) -> str | None:
    """Coarse ICD-10 chapter to specialty, for the Consult a Doctor handoff.

    Upper respiratory infections (J00 to J06) go to ENT rather than
    pulmonology, because that is who sees them. H splits by range.
    """
    if not icd10:
        return None
    code = icd10.strip().upper()
    if code.startswith("J0"):
        return "ent"
    if code.startswith("H"):
        try:
            return "ophthalmology" if int(code[1:3]) < 60 else "ent"
        except ValueError:
            return None
    return ICD_CHAPTER_TO_SPECIALTY.get(code[:1], "general_medicine")


def condition_code_map(conditions: dict[str, dict[str, Any]]) -> dict[str, str]:
    """Every name variant of every condition, mapped to one stable code.

    The patient CSVs and the conditions file may not use the same name
    field. Mapping all variants to the English-name slug means training,
    import and serving agree on codes whichever variant a file uses.
    """
    mapping: dict[str, str] = {}
    for key, info in conditions.items():
        english = info.get("cond-name-eng") or info.get("condition_name") or key
        code = slug(english)
        for variant in (key, info.get("condition_name"), info.get("cond-name-eng"),
                        info.get("cond-name-fr")):
            if variant:
                mapping[variant] = code
                mapping[slug(variant)] = code
    return mapping
