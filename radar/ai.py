"""외부 AI·검색 연동 (키가 있을 때만 동작).

- Gemini (GEMINI_API_KEY, gemini-2.5-flash, thinkingBudget=0): 적합도 0~20 + 그룹 판정 → ai_teardown 캐시
- Brave Search (BRAVE_API_KEY): 지난 24시간 웹/뉴스 언급 수 → ai_teardown 병합 (기존 fit/model 보존)
두 API 모두 호출마다 quota_log 에 기록하고 하루/월 상한을 넘기지 않는다.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from . import config

GEMINI_DAILY_CAP = int(os.environ.get("RADAR_GEMINI_CAP", str(config.SCORING["quota"]["gemini_daily_cap"])))
BRAVE_DAILY_CAP = int(os.environ.get("RADAR_BRAVE_CAP", str(config.SCORING["quota"]["brave_daily_cap"])))
BRAVE_MONTHLY_CAP = int(config.SCORING["quota"]["brave_monthly_cap"])


def load_bibles() -> dict[str, str]:
    return config.load_kv_yaml(config.BIBLES_PATH)


def _log(con, date: str, endpoint: str) -> None:
    con.execute(
        """INSERT INTO quota_log(date, job, endpoint, units, calls) VALUES (?, 'ai', ?, 0, 1)
           ON CONFLICT(date, job, endpoint) DO UPDATE SET calls=calls+1""",
        (date, endpoint),
    )


def _calls(con, date_prefix: str, endpoint: str) -> int:
    r = con.execute(
        "SELECT COALESCE(SUM(calls),0) FROM quota_log WHERE date LIKE ? AND endpoint=?",
        (date_prefix + "%", endpoint),
    ).fetchone()
    return int(r[0])


def _get(url: str, headers: dict, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}") from None


FIT_PROMPT = """너는 유튜브 다채널 운영사의 편성 PD다. 아래 '터진 영상'을 우리 채널 중 하나로 재가공(원본 재사용 금지, 주제·구조만 차용)할 때
가장 맞는 채널과 적합도를 판정해라. 얼굴 출연·현장 촬영이 필수면 적합도를 낮춰라. 맞는 채널이 없으면 group 은 null.

[우리 채널]
{bibles}

[터진 영상]
제목: {title}
채널: {channel}
태그: {tags}
길이: {dur}초 · {fmt}

JSON 만 출력: {{"group": "채널명 또는 null", "fit": 0~20 정수, "angle": "우리 채널용 각도 한 문장", "reason": "판정 이유 한 문장"}}"""


def gemini_fit(con, today: str, videos: list[dict]) -> int:
    from .llm import available, gemini_json

    if not available():
        return 0
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    bibles_map = load_bibles()
    bibles = "\n".join(f"- {k}: {v}" for k, v in bibles_map.items())
    done = 0
    for v in videos:
        if _calls(con, today, "gemini") >= GEMINI_DAILY_CAP:
            break
        existing_row = con.execute("SELECT model, json FROM ai_teardown WHERE video_id=?", (v["video_id"],)).fetchone()
        existing_data: dict = {}
        if existing_row:
            try:
                existing_data = json.loads(existing_row[1] or "{}")
            except json.JSONDecodeError:
                existing_data = {}
            if isinstance(existing_data, dict) and existing_data.get("fit") is not None:
                continue  # Gemini 적합도가 이미 채점됨 → 캐시 재사용 (Brave만 있는 행은 채점 진행)
        try:
            tags_list = json.loads(v.get("tags") or "[]")
            if not isinstance(tags_list, list):
                tags_list = []
        except (TypeError, json.JSONDecodeError):
            tags_list = []
        prompt = FIT_PROMPT.format(
            bibles=bibles,
            title=v["title"],
            channel=v.get("channel_title") or "",
            tags=", ".join(str(x) for x in tags_list[:10]),
            dur=v.get("duration_s") or 0,
            fmt="쇼츠" if v.get("is_short") else "롱폼",
        )
        try:
            d = gemini_json(prompt, temperature=0.2, thinking_budget=0)
            _log(con, today, "gemini")
            d["fit"] = max(0, min(20, int(d.get("fit", 0))))
            if d.get("group") not in bibles_map:
                d["group"] = None
        except Exception as e:  # noqa: BLE001
            print(f"  gemini 실패 {v['video_id']}: {e}")
            msg = str(e)
            if "HTTP 4" in msg or "circuit open" in msg:
                break
            continue
        merged = {**(existing_data if isinstance(existing_data, dict) else {}), **d}
        con.execute(
            "INSERT OR REPLACE INTO ai_teardown(video_id, model, created_at, json) VALUES (?,?,?,?)",
            (
                v["video_id"],
                model,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                json.dumps(merged, ensure_ascii=False),
            ),
        )
        done += 1
    con.commit()
    return done


def brave_buzz(con, today: str, queries: list[tuple[str, str]]) -> dict[str, int]:
    """queries: [(video_id, 검색어)] → {video_id: 지난 24시간 웹/뉴스 결과 수}. 기존 fit·model 보존하며 병합."""
    key = os.environ.get("BRAVE_API_KEY", "").strip()
    out: dict[str, int] = {}
    if not key:
        return out
    for vid, q in queries:
        if _calls(con, today, "brave") >= BRAVE_DAILY_CAP or _calls(con, today[:7], "brave") >= BRAVE_MONTHLY_CAP:
            print("  brave 상한 도달 — 중단")
            break
        _log(con, today, "brave")
        try:
            r = _get(
                "https://api.search.brave.com/res/v1/web/search?"
                + urllib.parse.urlencode({"q": q, "freshness": "pd", "count": 20, "country": "KR"}),
                {"Accept": "application/json", "X-Subscription-Token": key},
            )
        except Exception as e:  # noqa: BLE001
            print(f"  brave 실패: {e}")
            continue
        n = len((r.get("web") or {}).get("results", [])) + len((r.get("news") or {}).get("results", []))
        out[vid] = n
        row = con.execute("SELECT model, json FROM ai_teardown WHERE video_id=?", (vid,)).fetchone()
        existing_model = row[0] if row and row[0] else "brave"
        try:
            d = json.loads(row[1]) if row and row[1] else {}
            if not isinstance(d, dict):
                d = {}
        except json.JSONDecodeError:
            d = {}
        d["buzz_24h"] = n
        con.execute(
            "INSERT OR REPLACE INTO ai_teardown(video_id, model, created_at, json) VALUES (?,?,?,?)",
            (
                vid,
                existing_model,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                json.dumps(d, ensure_ascii=False),
            ),
        )
    con.commit()
    return out


def search_query(title: str) -> str:
    """제목에서 해시태그·특수문자 제거 후 핵심 단어 6개."""
    t = re.sub(r"#\S+|\[[^\]]*\]|\([^)]*\)|[|!?\"'“”‘’…·~]", " ", title or "")
    return " ".join(t.split()[:6])
