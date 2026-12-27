"""Optional Gemini extraction of symptom codes from free text.

Off unless LLM_EXTRACTION_ENABLED is true and GEMINI_API_KEY is set.

The model gets exactly one job: map the patient's words to codes that
already exist in the knowledge base. Two layers keep it inside that job.
The request schema lists the allowed codes as an enum, so the model is
structurally unable to invent one. The response is then validated again in
Python, and anything unknown is dropped.

It never sees the condition list, never ranks anything, never chooses a
question, and never decides an emergency. Any failure returns None and the
turn continues on rule-based extraction alone.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

import httpx

from app.core.config import Settings
from app.diagnosis.knowledge import KnowledgeBase
from app.models.diagnosis import EvidenceType

logger = logging.getLogger(__name__)

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

PROMPT = """You map a patient's description to symptom codes. You do not diagnose.

Allowed codes, one per line as CODE: meaning
{catalogue}

Patient wrote:
\"\"\"{text}\"\"\"

Return the codes the patient clearly says they HAVE in "present" and clearly
say they do NOT have in "absent". Leave out anything uncertain or not
mentioned. Use only codes from the list."""


def make_gemini_extractor(
    settings: Settings,
) -> Callable[[str, KnowledgeBase], tuple[dict[str, object], list[str]] | None] | None:
    if not settings.LLM_EXTRACTION_ENABLED or not settings.GEMINI_API_KEY:
        return None

    def extract(text: str, kb: KnowledgeBase) -> tuple[dict[str, object], list[str]] | None:
        # Binary evidence only. A categorical answer needs its value, which
        # the follow-up question collects.
        allowed = sorted(
            code for code, s in kb.symptoms.items() if s.evidence_type is EvidenceType.BINARY
        )
        if not allowed:
            return None

        catalogue = "\n".join(f"{code}: {kb.symptoms[code].name}" for code in allowed)
        body = {
            "contents": [{"role": "user", "parts": [{"text": PROMPT.format(
                catalogue=catalogue, text=text[:1000])}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": {
                    "type": "OBJECT",
                    "properties": {
                        "present": {"type": "ARRAY", "items": {"type": "STRING", "enum": allowed}},
                        "absent": {"type": "ARRAY", "items": {"type": "STRING", "enum": allowed}},
                    },
                    "required": ["present", "absent"],
                },
            },
        }

        try:
            response = httpx.post(
                ENDPOINT.format(model=settings.GEMINI_MODEL),
                # Header rather than query string, so the key never lands in
                # a URL that a proxy or log might record.
                headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                json=body,
                timeout=settings.LLM_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            raw = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(raw)
        except Exception:
            logger.warning("Gemini extraction failed; continuing with rule extraction.", exc_info=True)
            return None

        known = set(allowed)
        present = {code: True for code in data.get("present", []) if code in known}
        absent = [code for code in data.get("absent", []) if code in known and code not in present]
        dropped = [c for c in data.get("present", []) + data.get("absent", []) if c not in known]
        if dropped:
            logger.warning("Dropped %d unknown codes returned by Gemini: %s", len(dropped), dropped[:5])
        return present, absent

    return extract
