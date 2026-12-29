"""One assistant turn: safety check, then the model with tools, looping until it answers."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.assistant import llm_client
from app.assistant.prompt import system_prompt
from app.assistant.safety import EMERGENCY_REPLY, looks_like_emergency
from app.assistant.tools import TOOLS, run_tool

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MAX_HISTORY = 10
MAX_CHARS = 2000



@dataclass
class Reply:
    text: str
    doctors: list[dict[str, Any]] = field(default_factory=list)
    emergency: bool = False


def _clean(content: str | None) -> str:
    """Drop invisible characters some models put inside page paths, which breaks the links."""
    return (content or "").replace("\u200b", "").replace("\ufeff", "").strip()


def respond(db: Session, history: list[dict[str, str]]) -> Reply:
    """history: alternating user/assistant messages, last one from the user."""
    history = [
        {"role": m["role"], "content": m["content"][:MAX_CHARS]}
        for m in history[-MAX_HISTORY:]
        if m["role"] in ("user", "assistant")
    ]
    last_user = history[-1]["content"]

    # Checked on the latest message and the one before it, never left to the model.
    recent = " ".join(m["content"] for m in history[-3:] if m["role"] == "user")
    if looks_like_emergency(recent):
        return Reply(EMERGENCY_REPLY, emergency=True)

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt()}, *history]
    cards: dict[int, dict[str, Any]] = {}

    for _ in range(MAX_TOOL_ROUNDS + 1):
        message = llm_client.chat(messages, TOOLS)
        calls = message.get("tool_calls") or []
        if not calls:
            text = _clean(message.get("content"))
            if not text:
                raise llm_client.LlmError("Empty answer.")
            return Reply(text, doctors=list(cards.values())[:6])

        messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
        for call in calls:
            fn = call.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            result = run_tool(db, fn.get("name", ""), args if isinstance(args, dict) else {}, cards)
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})

    # Out of rounds: ask for a plain answer from what was gathered.
    messages.append({"role": "user", "content": "Answer now using what you have found."})
    message = llm_client.chat(messages, None)
    text = _clean(message.get("content"))
    if not text:
        raise llm_client.LlmError("Empty answer.")
    return Reply(text, doctors=list(cards.values())[:6])
