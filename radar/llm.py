"""공용 AI 호출 (Google AI Studio 단일 체계). 키는 출력·예외에 넣지 않는다.

- GEMINI_API_KEY (헤더 x-goog-api-key, 모델 gemini-2.5-flash)
- 단순 채점(quality=False)은 thinkingConfig.thinkingBudget=0 으로 속도·토큰·429 최적화
- HTTP 429/5xx 지수 백오프 재시도 + 서킷 브레이커(연속 실패·401/403 시 즉시 차단)
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


class NoKey(RuntimeError):
    pass


_last = [0.0]
_circuit_open = [False]


def reset_circuit() -> None:
    """테스트 또는 새 실행 시작 시 서킷 브레이커 초기화."""
    _circuit_open[0] = False


def throttle() -> None:
    """호출 간 최소 간격 (env GEMINI_MIN_INTERVAL 초, 기본 4초)."""
    gap = float(os.environ.get("GEMINI_MIN_INTERVAL", "4"))
    wait = _last[0] + gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()


def available() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def _extract_json(text: str) -> dict:
    t = text.strip()
    if t.startswith("```"):
        lines = t.splitlines()
        if len(lines) > 1:
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            t = "\n".join(lines).strip()
        else:
            t = t.strip("`").strip()
            if t.lower().startswith("json"):
                t = t[4:].strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("JSON 없음")
    return json.loads(t[i:j + 1])


def gemini_json(
    prompt: str,
    temperature: float = 0.6,
    timeout: int = 120,
    thinking_budget: int | None = None,
) -> dict:
    """Google AI Studio generateContent 호출 (429/5xx 지수 백오프 + 서킷 브레이커)."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise NoKey("GEMINI_API_KEY 없음")
    if _circuit_open[0]:
        raise RuntimeError("Gemini circuit open (429/auth)")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    gen_cfg: dict = {"responseMimeType": "application/json", "temperature": temperature}
    if thinking_budget is not None:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": int(thinking_budget)}
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_cfg,
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    max_retries = int(os.environ.get("GEMINI_MAX_RETRIES", "3"))
    backoff_base = float(os.environ.get("GEMINI_BACKOFF_BASE", "2.0"))

    raw_resp = None
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
        throttle()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw_resp = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            code = e.code
            try:
                err = json.loads(e.read().decode("utf-8"))["error"]
                msg = f"{err.get('status', '')} {err.get('message', '')[:300]}"
            except Exception:  # noqa: BLE001
                msg = ""
            last_err = RuntimeError(f"Gemini HTTP {code} {msg}")
            if code in (401, 403):
                _circuit_open[0] = True
                raise last_err from None
            if code == 429 or code >= 500:
                if attempt < max_retries:
                    delay = backoff_base * (2 ** attempt)
                    if delay > 0:
                        time.sleep(delay)
                    continue
                _circuit_open[0] = True
            raise last_err from None
        except Exception as e:  # noqa: BLE001
            last_err = RuntimeError(f"Gemini 네트워크 오류: {type(e).__name__}")
            if attempt < max_retries:
                delay = backoff_base * (2 ** attempt)
                if delay > 0:
                    time.sleep(delay)
                continue
            _circuit_open[0] = True
            raise last_err from None

    if not isinstance(raw_resp, dict):
        raise RuntimeError(f"Gemini 비정상 응답: {type(raw_resp).__name__}")
    candidates = raw_resp.get("candidates") or []
    if not candidates:
        feedback = raw_resp.get("promptFeedback") or {}
        block = (feedback.get("blockReason") if isinstance(feedback, dict) else None) or "응답 없음"
        raise RuntimeError(f"Gemini 응답 없음 (사유: {block})")
    first = candidates[0]
    parts = (first.get("content") or {}).get("parts") if isinstance(first, dict) else None
    if not parts or not isinstance(parts, list) or not isinstance(parts[0], dict) or "text" not in parts[0]:
        reason = (first.get("finishReason") if isinstance(first, dict) else None) or "내용 없음"
        raise RuntimeError(f"Gemini 생성 차단/내용 없음 (사유: {reason})")
    raw_text = (parts[0].get("text") or "").strip()
    try:
        return _extract_json(raw_text)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"Gemini JSON 파싱 실패: {e}") from None


def ai_json(prompt: str, temperature: float = 0.6, quality: bool = False, timeout: int = 120) -> dict:
    """Google AI Studio Gemini 호출. quality=False 는 thinkingBudget=0 으로 최적화."""
    thinking = None if quality else 0
    d = gemini_json(prompt, temperature=temperature, timeout=timeout, thinking_budget=thinking)
    d["_model"] = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    return d
