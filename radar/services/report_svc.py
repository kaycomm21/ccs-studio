"""알림·캘리브레이션·주간 시장/성과 리포트(신규 #1)·쿼터 플랜 서비스."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from .. import config
from ..db import connect


def compute_weekly_performance(
    con,
    today: str,
    exports_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict:
    """신규 #1: 주간 생산 성과 집계 (쿼터·AI 호출 0)."""
    exp_dir = Path(exports_dir or config.EXPORTS_DIR)
    d_dir = Path(data_dir or Path(config.DB_PATH).parent)
    t = date.fromisoformat(today)
    cut7 = (t - timedelta(days=6)).isoformat()
    cut30 = (t - timedelta(days=30)).isoformat()

    v_path = exp_dir / "verdicts.json"
    verdicts = json.loads(v_path.read_text(encoding="utf-8")) if v_path.exists() else {}
    q_path = exp_dir / "production_queue.json"
    queue = json.loads(q_path.read_text(encoding="utf-8")) if q_path.exists() else []
    c_path = d_dir / "cards_state.json"
    cards = json.loads(c_path.read_text(encoding="utf-8")) if c_path.exists() else {}

    acts_all = Counter(v.get("action") for v in verdicts.values() if isinstance(v, dict))
    acts_7d = Counter(
        v.get("action") for v in verdicts.values()
        if isinstance(v, dict) and str(v.get("date") or "") >= cut7
    )
    pkg_done_ids = set()
    for sp in exp_dir.glob("packages/*/source.json"):
        try:
            sid = json.loads(sp.read_text(encoding="utf-8")).get("queue_item", {}).get("id")
            if sid:
                pkg_done_ids.add(str(sid))
        except (OSError, json.JSONDecodeError):
            continue
    manual_pkg_count = len(list(exp_dir.glob("*/ⓒ_패키지_*/meta.json")))
    total_pkgs = len(pkg_done_ids) + manual_pkg_count
    queue_total = len(queue)
    queue_packaged = sum(1 for it in queue if str(it.get("id")) in pkg_done_ids or it.get("status") == "패키지완료")
    shown_30d = [str(vid) for vid, d in cards.items() if str(d) >= cut30]
    cue_30d = sum(1 for vid in shown_30d if verdicts.get(vid, {}).get("action") == "queue")
    conversion_rate = round(cue_30d / len(shown_30d), 3) if shown_30d else 0.0

    # 카테고리별 30일 중단 후보
    by_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for vid in shown_30d:
        r = con.execute("SELECT category_id FROM videos WHERE video_id=?", (vid,)).fetchone()
        cat = config.CATEGORY_NAMES.get(r[0], r[0]) if r else "미분류"
        by_cat[cat][0] += 1
        if verdicts.get(vid, {}).get("action") == "queue":
            by_cat[cat][1] += 1
    cal = config.SCORING["calibration"]
    drop_candidates = [
        {"category": cat, "shown": n, "queued": q, "rate": round(q / n, 3)}
        for cat, (n, q) in sorted(by_cat.items(), key=lambda x: -x[1][0])
        if n >= int(cal["drop_min_cards"]) and (q / n) < float(cal["drop_rate_threshold"])
    ]
    return {
        "date": today,
        "window_7d": [cut7, today],
        "verdicts_total": len(verdicts),
        "verdicts_7d": sum(acts_7d.values()),
        "actions_total": dict(acts_all),
        "actions_7d": dict(acts_7d),
        "queue_total": queue_total,
        "queue_packaged": queue_packaged,
        "packages_total": total_pkgs,
        "shown_30d": len(shown_30d),
        "cue_30d": cue_30d,
        "conversion_rate": conversion_rate,
        "drop_candidates": drop_candidates,
    }


def cmd_alert(a) -> int:
    sc_cfg = config.SCORING["scoring"]
    q_path = config.WEB_DATA_DIR / "surging.json"
    if not q_path.exists():
        print("surging.json 없음 — 알림 건너뜀")
        return 0
    q = json.loads(q_path.read_text(encoding="utf-8"))
    state_p = Path(config.DB_PATH).parent / "alerts_state.json"
    seen = json.loads(state_p.read_text(encoding="utf-8")) if state_p.exists() else []
    new = [
        v for v in q.get("items", [])
        if v.get("src") == "seed"
        and (v.get("mx") or 0) >= float(sc_cfg["alert_mult"])
        and v["id"] not in seen
        and v.get("pub")
        and (date.fromisoformat(q["date"]) - date.fromisoformat(v["pub"])).days <= int(sc_cfg["alert_max_age_days"])
    ]
    if not new:
        print("새 💥 없음")
        return 0
    lines = [
        f"레퍼런스 채널에서 새로 터진 영상 {len(new)}건 ({q['date']}). 판정은 레이더 큐에서 하세요.", "",
        "| 영상 | 채널 | 배수 | 조회 | → 내 채널 |", "|---|---|---:|---:|---|",
    ]
    for v in new[:20]:
        t = str(v["t"]).replace("|", "/")
        lines.append(f"| [{t}](https://www.youtube.com/watch?v={v['id']}) | {v.get('ct') or ''} | {v['mx']:.1f}× | {v.get('v') or 0:,} | {v.get('g') or '-'} |")
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    state_p.parent.mkdir(parents=True, exist_ok=True)
    state_p.write_text(json.dumps((seen + [v["id"] for v in new])[-2000:]), encoding="utf-8")
    print(f"새 💥 {len(new)}건 → {a.out}")
    return 0


def cmd_calibrate(a) -> int:
    from ..calibrate import report

    today = a.date or date.today().isoformat()
    md = report(connect(config.DB_PATH), today)
    out = Path(a.out) if a.out else config.EXPORTS_DIR / f"ⓒ_판정보정리포트_{today.replace('-', '')}.md"
    if not getattr(a, "quiet", False):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(md)
    else:
        print(f"calibrate 완료 ({today}) — learned_weights.json 갱신")
    return 0


def cmd_weekly(a) -> int:
    W = config.WEB_DATA_DIR
    surging = json.loads((W / "surging.json").read_text(encoding="utf-8"))["items"]
    queue = json.loads((W / "queue.json").read_text(encoding="utf-8"))
    trends = json.loads((W / "trends.json").read_text(encoding="utf-8"))
    summary = json.loads((W / "summary.json").read_text(encoding="utf-8"))
    d = summary.get("date") or date.today().isoformat()
    perf = summary.get("weekly_report") or compute_weekly_performance(connect(config.DB_PATH), d)
    kws = trends["rising"][:5] or trends["frequent"][:5]
    cands = queue["top3"] + queue["pending"]
    follow = [c for c in cands if c.get("g") and not c.get("low_fit")][:3]
    avoid = [
        c for c in sorted(surging, key=lambda v: -(v.get("mx") or 0))
        if (c.get("sc") or {}).get("excluded") or any("정치" in r or "단정" in r for r in (c.get("sc") or {}).get("reasons", []))
    ][:1]
    L = [
        f"## 📊 주간 시장·성과 브리핑 ({d}, 규칙 기반)", "",
        "### 📈 주간 생산 성과",
        f"- 최근 7일 판정: **{perf['verdicts_7d']}건** (누적 {perf['verdicts_total']}건)",
        f"- 생산 큐: 총 **{perf['queue_total']}건** 중 패키지 완료 **{perf['queue_packaged']}건** (전체 패키지 {perf['packages_total']}개)",
        f"- 최근 30일 카드→Cue 전환율: **{perf['conversion_rate']:.0%}** ({perf['cue_30d']}/{perf['shown_30d']})",
    ]
    if perf["drop_candidates"]:
        L.append("- 수집 중단 후보: " + ", ".join(f"{x['category']}({x['rate']:.0%})" for x in perf["drop_candidates"][:5]))
    else:
        L.append("- 수집 중단 후보: 없음")

    L += ["", "### 🔥 이번 주 터진 것 5", "| 영상 | 채널 | 배수 | 조회 |", "|---|---|---:|---:|"]
    for v in surging[:5]:
        L.append(f"| [{v['t'][:50].replace('|', '/')}](https://www.youtube.com/watch?v={v['id']}) | {v.get('ct') or ''} | {v.get('mx') or 0:.0f}× | {v.get('v') or 0:,} |")
    L += ["", "### 📈 뜨는 키워드 5" + ("" if trends["has_prev"] else " (빈도 기준)"), ""]
    L += [f"- **{k['kw']}** — {k['n']}편" + (f" (지난주 {k['prev']}편, {k['growth']}배)" if k.get("growth") else "") for k in kws]
    L += ["", "### ✅ 따라 할 것 3 (내 채널 매핑된 판정 대기 카드)", ""]
    L += [f"- [{c['g']}] {c['t'][:60]} — {c['rc'][0]} {c['rc'][1]} ({c['sc']['total']}/{c['sc']['max']}점)" for c in follow] or ["- 없음"]
    L += ["", "### ⛔ 피할 것 1", ""]
    L += [f"- {c['t'][:60]} — {', '.join(c['sc']['reasons'])}" for c in avoid] or ["- 이번 주 해당 없음"]
    L += ["", f"관제탑에서 바로 확인: {config.PAGES_URL}"]
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"주간 브리핑 → {a.out}")
    return 0


def quota_plan(n_channels: int, chart_cats: int = len(config.CHART_CATEGORIES)) -> dict:
    charts = chart_cats * config.CHART_PAGES
    ch_stats = -(-n_channels // 50)
    playlists = n_channels
    videos = -(-n_channels * config.RECENT_PER_CHANNEL // 50)
    return {
        "channels": n_channels, "charts": charts, "channels.list": ch_stats,
        "playlistItems.list": playlists, "videos.list(최근영상)": videos,
        "total": charts + ch_stats + playlists + videos,
    }


def cmd_quota_plan(a) -> int:
    print("| 유니버스 | 인기차트 | channels.list | playlistItems | videos.list | 합계(유닛/일) | 예산 8,000 대비 |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    for n in (100, 500, 1000, 2000, 3000):
        p = quota_plan(n)
        print(
            f"| {n:,} | {p['charts']} | {p['channels.list']} | {p['playlistItems.list']:,} | "
            f"{p['videos.list(최근영상)']:,} | {p['total']:,} | {p['total'] / config.QUOTA_BUDGET:.0%} |"
        )
    return 0
