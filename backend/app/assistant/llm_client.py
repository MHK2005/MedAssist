"""Minimal client for any OpenAI-compatible chat completions API."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings


class LlmError(Exception):
    """The language model could not be reached or answered badly."""


def configured() -> bool:
    return bool(get_settings().LLM_API_KEY)


def chat(messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Send one request and return the assistant message dict."""
    settings = get_settings()
    if not settings.LLM_API_KEY:
        raise LlmError("The assistant is not configured.")
    body: dict[str, Any] = {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "temperature": 0.3,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    try:
        response = httpx.post(
            settings.LLM_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
            json=body,
            timeout=settings.ASSISTANT_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise LlmError("The language model did not answer.") from exc
