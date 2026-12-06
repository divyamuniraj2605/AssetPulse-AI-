"""Minimal LLM client (Anthropic Messages API over HTTPS).

If ANTHROPIC_API_KEY is not set - or any call fails - functions return None and the
callers fall back to deterministic, data-grounded templates. The API key is read from
the environment only and is never sent to the browser or written to logs.
"""
from __future__ import annotations

import logging

import httpx

from app.config import settings

log = logging.getLogger("assetpulse.llm")
API_URL = "https://api.anthropic.com/v1/messages"


def is_enabled() -> bool:
    return bool(settings.LLM_API_KEY)


def complete(system: str, user: str, max_tokens: int = 600, temperature: float = 0.2) -> str | None:
    if not is_enabled():
        return None
    try:
        resp = httpx.post(
            API_URL,
            headers={"x-api-key": settings.LLM_API_KEY, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.LLM_MODEL, "max_tokens": max_tokens, "temperature": temperature,
                  "system": system, "messages": [{"role": "user", "content": user}]},
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        blocks = resp.json().get("content", [])
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        return text or None
    except Exception as exc:  # network error, quota, bad key ... -> offline fallback
        log.warning("LLM call failed (%s: %s) - using offline fallback", type(exc).__name__, exc)
        return None
