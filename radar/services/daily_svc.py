"""일괄 수집·보강·로컬라이즈·채널추가·DB 정리 서비스."""
from __future__ import annotations

import json
import os
import time
from datetime import date, timedelta
from pathlib import Path

from .. import collect, config, export
from ..db import connect
from ..quota import Quota
from ..seed import load_seed
from ..youtube import FakeYouTube, RealYouTube


def make_client(con, today: date, fixture: bool, seed, job: str = "daily"):
    quota = Quota(con, today.isoformat(), config.QUOTA_BUDGET, job)
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if fixture or not key:
        return FakeYouTube(quota, today, seed), quota, "fixture"
    return RealYouTube(key, quota), quota, "live"


def cmd_daily(a) -> int:
    t0 = time.monotonic()
    today = date.fromisoformat(a.date) if a.date else date.today()
    seed, excluded = load_seed()
    con = connect(config.DB_PATH)
    yt, quota, mode = make_client(con, today, a.fixture, seed)
    stats = collect.run_daily(
        con, yt, quota, seed, today.isoformat(),
        time_budget_s=float(os.environ.get("RADAR_TIME_BUDGET_S", "1200")),
    )
    stats["mode"] = mode
    stats["seed_excluded"] = len(excluded)
    counts = {} if getattr(a, "no_export", False) else export.build(con, today.isoformat(), last_run=stats)
    print(json.dumps({
        "mode": mode, "units_used": stats["units_used"], "budget": config.QUOTA_BUDGET,
        "stopped_by_budget": stats["stopped_by_budget"], "stopped_by_time": stats["stopped_by_time"],
        "errors": stats.get("errors", []), "elapsed_s": round(time.monotonic() - t0, 1), **counts,
    }, ensure_ascii=False))
    return 0


def cmd_demo(a) -> int:
    end = date.fromisoformat(a.date) if a.date else date.today()
    seed, _ = load_seed()
    con = connect(config.DB_PATH)
    stats = {}
    for i in range(a.days - 1, -1, -1):
        d = end - timedelta(days=i)
        yt, quota, _ = make_client(con, d, True, seed)
        stats = collect.run_daily(con, yt, quota, seed, d.isoformat())
    stats["mode"] = "fixture"
    counts = export.build(con, end.isoformat(), last_run=stats)
    print(json.dumps({"mode": "fixture", "days": a.days, **counts}, ensure_ascii=False))
    return 0


def cmd_export(a) -> int:
    today = a.date or date.today().isoformat()
    con = connect(config.DB_PATH)
    mode = getattr(a, "mode", None)
    if not mode:
        s_path = config.WEB_DATA_DIR / "summary.json"
        if s_path.exists():
            try:
                prev_mode = json.loads(s_path.read_text(encoding="utf-8")).get("mode")
                if prev_mode and prev_mode not in ("unknown", "localize"):
                    mode = prev_mode
            except json.JSONDecodeError:
                pass
    mode = mode or "export-only"
    print(json.dumps(export.build(con, today, last_run={"mode": mode}), ensure_ascii=False))
    return 0


def cmd_prune(a) -> int:
    today = a.date or date.today().isoformat()
    con = connect(config.DB_PATH)
    res = collect.prune(con, today, vacuum=True if a.vacuum else None)
    print(json.dumps({"date": today, **res}, ensure_ascii=False))
    return 0


def cmd_search(a) -> int:
    today = date.today()
    seed, _ = load_seed()
    con = connect(config.DB_PATH)
    yt, quota, mode = make_client(con, today, a.fixture, seed, job="search")
    if quota.calls_today("search.list") >= config.SEARCH_DAILY_CAP:
        print(f"오늘 search.list {config.SEARCH_DAILY_CAP}회 상한 도달 — 실행 안 함")
        return 1
    items = yt.search(a.q)
    con.commit()
    out = [{"video_id": i["id"].get("videoId"), "channel_id": i["snippet"]["channelId"], "title": i["snippet"]["title"]} for i in items]
    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.EXPORTS_DIR / f"search_{today.isoformat()}.json").write_text(
        json.dumps({"q": a.q, "mode": mode, "items": out}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"{len(out)}건 → exports/search_{today.isoformat()}.json")
    return 0


def cmd_add_channel(a) -> int:
    from ..addchannel import add_and_collect

    today = date.today()
    seed, _ = load_seed()
    con = connect(config.DB_PATH)
    yt, quota, mode = make_client(con, today, a.fixture, seed, job="add-channel")
    try:
        r = add_and_collect(con, yt, quota, a.q, today.isoformat(), a.group)
    except Exception as e:  # noqa: BLE001
        r = {"ok": False, "reason": str(e)}
    con.commit()
    r["mode"] = mode
    print(json.dumps(r, ensure_ascii=False))
    if a.out:
        Path(a.out).write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    if r.get("ok") and not getattr(a, "no_export", False):
        export.build(con, today.isoformat(), last_run={"mode": f"add-channel ({mode})"})
    return 0 if r.get("ok") else 4


def cmd_enrich(a) -> int:
    from .. import ai, llm

    today = a.date or date.today().isoformat()
    con = connect(config.DB_PATH)
    q_path = config.WEB_DATA_DIR / "queue.json"
    s_path = config.WEB_DATA_DIR / "surging.json"
    if not q_path.exists() or not s_path.exists():
        print("queue.json/surging.json 없음 — enrich 건너뜀")
        return 0
    q = json.loads(q_path.read_text(encoding="utf-8"))
    s = json.loads(s_path.read_text(encoding="utf-8"))
    ids = [c["id"] for c in q.get("top3", []) + q.get("pending", [])] + [c["id"] for c in s.get("items", [])[:30]]
    ids = list(dict.fromkeys(ids))
    if not ids:
        print("gemini 0건 · brave 0건 (후보 없음)")
        return 0
    rows = [
        dict(r) | {"channel_title": r["ct"]}
        for r in con.execute(
            f"SELECT v.*, c.title ct FROM videos v LEFT JOIN channels c USING(channel_id) WHERE video_id IN ({','.join('?' * len(ids))})",
            ids,
        )
    ]
    rows.sort(key=lambda r: ids.index(r["video_id"]))
    n_g = ai.gemini_fit(con, today, rows)
    top = [(c["id"], ai.search_query(c["t"])) for c in (q.get("top3", []) + q.get("pending", []))[:10]]
    n_b = len(ai.brave_buzz(con, today, top))
    print(f"gemini {n_g}건 · brave {n_b}건" + ("" if llm.available() or os.environ.get("BRAVE_API_KEY") else " (키 없음 — 건너뜀)"))
    if (n_g or n_b) and not getattr(a, "no_export", False):
        sum_path = config.WEB_DATA_DIR / "summary.json"
        prev = json.loads(sum_path.read_text(encoding="utf-8")) if sum_path.exists() else {}
        prev_last_run = prev.get("last_run") or {"mode": prev.get("mode", "export-only")}
        export.build(con, today, last_run=prev_last_run)
    return 0


def cmd_localize(a) -> int:
    from .. import llm
    from ..autopkg import localize

    if not llm.available():
        print("한국화 기획: 키 없음 — 건너뜀")
        return 0
    today = a.date or date.today().isoformat()
    con = connect(config.DB_PATH)
    loc_path = Path(config.DB_PATH).parent / "localize.json"
    existing = {}
    if loc_path.exists():
        try:
            existing = json.loads(loc_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    plans = localize(con, today, existing=existing if isinstance(existing, dict) else {})
    loc_path.parent.mkdir(parents=True, exist_ok=True)
    loc_path.write_text(json.dumps(plans, ensure_ascii=False), encoding="utf-8")
    if not getattr(a, "no_export", False):
        sum_path = config.WEB_DATA_DIR / "summary.json"
        prev = json.loads(sum_path.read_text(encoding="utf-8")) if sum_path.exists() else {}
        prev_last_run = prev.get("last_run") or {"mode": prev.get("mode", "export-only")}
        export.build(con, today, last_run=prev_last_run)
    print(f"한국화 기획 {len(plans)}건")
    return 0
