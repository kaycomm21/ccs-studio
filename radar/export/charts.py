"""인기 차트(국내 격리)·해외 레퍼런스·급상승(log1p 완화·국내/해외/뉴스)·홈 보드."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .. import config, metrics as M
from .scoring import load_json, vcard, write_json


def build_charts_and_surging(
    con,
    today: str,
    yday: str,
    vids: list[dict],
    vmap: dict[str, dict],
    chans: dict[str, dict],
    hist: dict,
    feats: dict,
    gbench: dict,
    cards_state: dict,
    out_dir: Path,
):
    prev = {
        (r["category_id"], r["format"], r["video_id"]): r["rank"]
        for r in con.execute("SELECT * FROM chart_daily WHERE date=?", (yday,))
    }
    charts: dict[str, dict[str, list]] = defaultdict(lambda: {"long": [], "short": []})
    for r in con.execute("SELECT * FROM chart_daily WHERE date=? ORDER BY category_id, format, rank", (today,)):
        v = vmap.get(r["video_id"])
        if not v:
            continue
        p = prev.get((r["category_id"], r["format"], r["video_id"]))
        # charts.json 경량화: compact=True (D-4)
        charts[r["category_id"]][r["format"]].append({
            **vcard(v, chans, gbench, cards_state, today, compact=True),
            "rank": r["rank"],
            "delta": None if p is None else p - r["rank"],
        })

    kr_charts = {k: v for k, v in charts.items() if ":" not in k}
    write_json(out_dir / "charts.json", {"date": today, "categories": config.CHART_CATEGORIES, "charts": kr_charts})

    fr = {}
    for region, cat, name in config.FOREIGN_CHARTS:
        key = f"{region}:{cat}"
        if key in charts:
            fr[key] = {"name": name, "long": charts[key]["long"][:50], "short": charts[key]["short"][:30]}
    loc = load_json(Path(config.DB_PATH).parent / "localize.json", {})
    write_json(out_dir / "overseas.json", {"date": today, "charts": fr, "plans": loc})

    sc_cfg = config.SCORING["scoring"]
    max_age = int(sc_cfg["surge_max_age_days"])
    surge_limit = int(sc_cfg["surge_limit"])
    surging = [
        v for v in vids
        if v["age_days"] is not None and v["age_days"] <= max_age
        and (v["multiple"] or 0) >= float(sc_cfg["fire_mult"])
        and (v["views"] or 0) >= M.MIN_VIEWS
    ]
    surging.sort(key=lambda v: (M.surge_rank(v["multiple"], v["views"]), v["views_24h"] or 0), reverse=True)
    write_json(out_dir / "surging.json", {"date": today, "items": [vcard(v, chans, gbench, cards_state, today) for v in surging[:surge_limit]]})

    # 홈 보드: 국내 차트만(category_id NOT LIKE '%:%') + - Topic 제외 (A-02) + age_days == 0 수정 (A-07)
    def d1(cid, idx):
        h = hist.get(cid, [])
        return (h[-1][idx] - h[-2][idx]) if len(h) >= 2 and h[-1][idx] is not None and h[-2][idx] is not None else None

    def is_topic(v: dict) -> bool:
        return (v.get("channel_title") or "").endswith(" - Topic")

    rise = []
    for cid, f in feats.items():
        g7 = f["sub_gain"] if f["sub_gain"] is not None else d1(cid, 1)
        if g7:
            rise.append({
                "id": cid, "t": chans[cid]["title"], "th": chans[cid]["thumb"], "subs": f["subs"],
                "gain": g7, "rate": (g7 / f["subs"]) if f["subs"] else None,
                "win": "30일" if f["sub_gain"] is not None else "1일",
            })
    rise.sort(key=lambda r: -r["gain"])
    vrise = sorted([c for c in feats], key=lambda c: -(d1(c, 2) or 0))[:20]
    top24 = sorted([v for v in vids if v["views_24h"] and not is_topic(v) and v.get("region_scope") == "kr"], key=lambda v: -v["views_24h"])[:20]
    explode_src = [
        v for v in vids
        if (v["multiple"] or 0) >= 10
        and (v["views"] or 0) >= M.MIN_VIEWS
        and v["age_days"] is not None and v["age_days"] <= 7
        and not is_topic(v)
    ]
    chart_long = [
        vcard(vmap[r[0]], chans, gbench, cards_state, today, compact=True)
        for r in con.execute(
            "SELECT video_id FROM chart_daily WHERE date=? AND category_id='0' AND format='long' ORDER BY rank LIMIT 20",
            (today,),
        )
        if r[0] in vmap and not is_topic(vmap[r[0]])
    ][:10]
    chart_short = [
        vcard(vmap[r[0]], chans, gbench, cards_state, today, compact=True)
        for r in con.execute(
            "SELECT video_id, MIN(rank) rk FROM chart_daily WHERE date=? AND format='short' AND category_id NOT LIKE '%:%' GROUP BY video_id ORDER BY rk, video_id LIMIT 20",
            (today,),
        )
        if r[0] in vmap and not is_topic(vmap[r[0]])
    ][:10]

    write_json(
        out_dir / "home.json",
        {
            "date": today,
            "chart_long": chart_long,
            "chart_short": chart_short,
            "subs_rise": rise[:20],
            "views_rise": [{"id": c, "t": chans[c]["title"], "th": chans[c]["thumb"], "subs": feats[c]["subs"], "gain": d1(c, 2)} for c in vrise if d1(c, 2)],
            "top24": [vcard(v, chans, gbench, cards_state, today, compact=True) for v in top24],
            "explode": [vcard(v, chans, gbench, cards_state, today, compact=True) for v in sorted(explode_src, key=lambda v: -(v["views_24h"] or 0))[:10]],
        },
    )
    kr_chart_rows_today = sum(len(x["long"]) + len(x["short"]) for x in kr_charts.values())
    return kr_chart_rows_today, surging
