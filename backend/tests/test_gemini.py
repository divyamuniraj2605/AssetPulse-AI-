"""Gemini client: request format, model fallback and offline fallback (HTTP is stubbed, no key needed)."""
import json

import httpx
import pytest

from app.ai import llm
from app.config import settings


@pytest.fixture
def gemini(monkeypatch):
    calls, replies = [], []

    def post(url, json=None, headers=None, timeout=None):
        calls.append({"url": url, "json": json, "headers": headers})
        status, body = replies.pop(0)
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key", raising=False)
    monkeypatch.setattr(settings, "GEMINI_MODELS", ["model-a", "model-b"], raising=False)
    monkeypatch.setattr(llm.httpx, "post", post)
    return calls, replies


def ok(text, reason="STOP"):
    return 200, {"candidates": [{"finishReason": reason, "content": {"parts": [{"text": "hidden", "thought": True}, {"text": text}]}}]}


def test_request_and_answer(gemini):
    calls, replies = gemini
    replies.append(ok("**Hi** there"))
    assert llm.complete("SYS", "USER") == "Hi there"
    c = calls[0]
    assert "model-a:generateContent" in c["url"] and "test-key" not in c["url"]
    assert c["headers"]["x-goog-api-key"] == "test-key"
    assert c["json"]["contents"][0]["parts"][0]["text"] == "USER" and "SYS" in c["json"]["systemInstruction"]["parts"][0]["text"]


def test_next_model_when_quota_is_used_up(gemini):
    calls, replies = gemini
    replies += [(429, {"error": {}}), ok("fine")]
    assert llm.complete("s", "u") == "fine" and "model-b" in calls[1]["url"]


@pytest.mark.parametrize("reply", [(400, {"error": {}}), (200, {}), ok("half an ans", "MAX_TOKENS")])
def test_problems_return_none(gemini, reply):
    gemini[1].append(reply)
    assert llm.complete("s", "u") is None


def test_chat_uses_gemini_and_real_records(client, manager, gemini):
    calls, replies = gemini
    replies += [ok(json.dumps({"tool": "assets_by_condition", "args": {"condition": "Critical"}})), ok("Two machines are critical.")]
    r = client.post("/api/ai/chat", headers=manager, json={"message": "which kit is about to die?"}).json()
    assert r["engine"] == "gemini" and r["tool"] == "assets_by_condition" and r["answer"] == "Two machines are critical."
    assert r["data"] and all(d["asset_id"] in calls[1]["json"]["contents"][0]["parts"][0]["text"] for d in r["data"])
    assert client.get("/api/ai/status", headers=manager).json()["engine"].startswith("Gemini")


def test_chat_falls_back_offline(client, manager, gemini):
    gemini[1].extend([(429, {})] * 4)
    r = client.post("/api/ai/chat", headers=manager, json={"message": "Which machines have a critical status?"}).json()
    assert r["engine"] == "offline-template" and "Critical" in r["answer"]
