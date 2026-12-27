"""Emergency detection that does not depend on a language model.

Plain pattern matching on what the patient wrote, English and Roman Urdu.
It errs on the side of warning: a false alarm costs a sentence, a miss can
cost a life.
"""

from __future__ import annotations

import re

_PATTERNS = [
    r"chest (pain|tightness|pressure)|pain in (my )?chest|seene? (me|mein) dard|chhati (me|mein) dard",
    r"(can'?t|cannot|unable to|difficulty|trouble|hard to) breathe?|short(ness)? of breath|saans (nahi|nahin|phool|ruk)",
    r"stroke|face (is )?droop|slurred speech|sudden(ly)? (weakness|numbness)|one side (of (my )?body )?(weak|numb)|adha jism|lakwa",
    r"(coughing|vomiting|throwing up|vomit) (up )?blood|blood in (my )?(vomit|stool)|khoon (ki )?(ulti|qay)",
    r"unconscious|passed out|not waking|faint(ed|ing)|behosh",
    r"seizure|convulsion|fits\b|daura\b",
    r"suicid|kill myself|end my life|want to die|khud ?kushi|jaan dena",
    r"overdose|swallowed (poison|bleach)|poisoning",
    r"severe (allergic|bleeding)|swelling of (the )?(throat|tongue|face)|throat (is )?closing|anaphyla",
    r"heavy bleeding|bleeding (that )?(won'?t|will not) stop|bleeding heavily",
    r"worst headache of my life|sudden severe headache",
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in _PATTERNS]

EMERGENCY_REPLY = (
    "What you describe can be a medical emergency. Please do not wait: go to the nearest "
    "emergency department now or call an emergency number (in Pakistan: Edhi 115, Rescue 1122). "
    "If you can, ask someone to stay with you and do not drive yourself.\n\n"
    "If you are having thoughts of harming yourself, please tell someone you trust right now or "
    "call Umang helpline 0311-7786264.\n\n"
    "Once you are safe, I can help you find a doctor for follow-up."
)


def looks_like_emergency(text: str) -> bool:
    return any(p.search(text) for p in _COMPILED)
