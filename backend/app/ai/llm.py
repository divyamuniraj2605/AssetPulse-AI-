"""Minimal LLM client over HTTPS: Google Gemini (GEMINI_API_KEY) or Anthropic (ANTHROPIC_API_KEY).

If no key is set - or any call fails - functions return None and the callers fall back to
deterministic, data-grounded templates. Keys are read from the environment only and are never
sent to the browser or written to logs.
"""
from __future__ import annotations

import logging

import httpx

from app.config import settings

log = logging.getLogger("assetpulse.llm")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_TIMEOUT_SECONDS = 15
RETRY_NEXT_MODEL = {404, 429, 500, 503}      # model retired, quota used up, or overloaded


def provider() -> str | None:
    if settings.GEMINI_API_KEY:
        return "gemini"
    return "anthropic" if settings.LLM_API_KEY else None


def is_enabled() -> bool:
    return provider() is not None


def complete(system: str, user: str, max_tokens: int = 600, temperature: float = 0.2) -> str | None:
    name = provider()
    if name is None:
        return None
    try:
        text = _gemini(system, user, max_tokens) if name == "gemini" else _anthropic(system, user, max_tokens, temperature)
        return text or None
    except Exception as exc:  # network error, quota, bad key ... -> offline fallback
        log.warning("LLM call failed (%s: %s) - using offline fallback", type(exc).__name__, exc)
        return None


def _gemini(system: str, user: str, max_tokens: int) -> str:
    # Temperature stays at the model default. Any thinking tokens count towards maxOutputTokens, hence the
    # headroom; the prompts themselves keep the answers short.
    body = {"systemInstruction": {"parts": [{"text": system + "\nWrite plain text without Markdown bold or headings."}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": max_tokens + 1024}}
    resp = None
    for model in settings.GEMINI_MODELS:
        resp = httpx.post(GEMINI_URL.format(model=model), json=body, timeout=GEMINI_TIMEOUT_SECONDS,
                          headers={"x-goog-api-key": settings.GEMINI_API_KEY})
        if resp.status_code not in RETRY_NEXT_MODEL:
            break
        log.warning("Gemini model %s returned HTTP %s", model, resp.status_code)
    resp.raise_for_status()
    candidate = (resp.json().get("candidates") or [{}])[0]
    if candidate.get("finishReason") not in (None, "STOP"):     # cut off or blocked: do not show half an answer
        raise ValueError(f"Gemini stopped with {candidate.get('finishReason')}")
    parts = candidate.get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts if not p.get("thought")).replace("**", "").strip()


def _anthropic(system: str, user: str, max_tokens: int, temperature: float) -> str:
    resp = httpx.post(
        ANTHROPIC_URL,
        headers={"x-api-key": settings.LLM_API_KEY, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": settings.LLM_MODEL, "max_tokens": max_tokens, "temperature": temperature,
              "system": system, "messages": [{"role": "user", "content": user}]},
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    return "".join(b.get("text", "") for b in resp.json().get("content", []) if b.get("type") == "text").strip()
