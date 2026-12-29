import io
import json
import urllib.error

import pytest

from radar import llm


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_available_checks_only_gemini_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert llm.available() is False
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert llm.available() is True


def test_gemini_json_uses_header_and_thinking_budget(monkeypatch):
    llm.reset_circuit()
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET-KEY-999")
    monkeypatch.setenv("GEMINI_MIN_INTERVAL", "0")
    captured = {}

    def fake_open(req, timeout=120):
        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp(json.dumps({"candidates": [{"content": {"parts": [{"text": '{"ok": 1}'}]}}]}).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", fake_open)
    out = llm.ai_json("prompt", quality=False)
    assert out["ok"] == 1 and out["_model"] == "gemini-2.5-flash"
    assert "SECRET-KEY-999" not in captured["url"]
    assert captured["headers"].get("X-goog-api-key") == "SECRET-KEY-999"
    assert captured["body"]["generationConfig"]["thinkingConfig"] == {"thinkingBudget": 0}


def test_gemini_json_quality_omits_zero_thinking(monkeypatch):
    llm.reset_circuit()
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MIN_INTERVAL", "0")
    captured = {}

    def fake_open(req, timeout=120):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp(json.dumps({"candidates": [{"content": {"parts": [{"text": '{"ok": 2}'}]}}]}).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", fake_open)
    out = llm.ai_json("prompt", quality=True)
    assert out["ok"] == 2
    assert "thinkingConfig" not in captured["body"]["generationConfig"]


def test_gemini_429_retries_then_opens_circuit(monkeypatch):
    llm.reset_circuit()
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MIN_INTERVAL", "0")
    monkeypatch.setenv("GEMINI_BACKOFF_BASE", "0")
    monkeypatch.setenv("GEMINI_MAX_RETRIES", "2")
    calls = {"n": 0}

    def boom(req, timeout=120):
        calls["n"] += 1
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, io.BytesIO(b'{"error":{"status":"RESOURCE_EXHAUSTED","message":"quota"}}'))

    monkeypatch.setattr("urllib.request.urlopen", boom)
    with pytest.raises(RuntimeError, match="HTTP 429"):
        llm.gemini_json("x")
    assert calls["n"] == 3
    with pytest.raises(RuntimeError, match="circuit open"):
        llm.gemini_json("x")
    assert calls["n"] == 3
    llm.reset_circuit()


def test_gemini_429_recovers_on_retry(monkeypatch):
    llm.reset_circuit()
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MIN_INTERVAL", "0")
    monkeypatch.setenv("GEMINI_BACKOFF_BASE", "0")
    calls = {"n": 0}

    def flaky(req, timeout=120):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "Unavailable", {}, io.BytesIO(b"{}"))
        return _FakeResp(json.dumps({"candidates": [{"content": {"parts": [{"text": '{"recovered": true}'}]}}]}).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", flaky)
    assert llm.gemini_json("x")["recovered"] is True
    assert calls["n"] == 2
    llm.reset_circuit()


def test_extract_json_handles_fences():
    assert llm._extract_json('```json\n{"a": 1}\n```') == {"a": 1}
