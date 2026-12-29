"""영상 단위 점수화·국내/해외 격리·AI 충돌 표시·뉴스 클립 판별."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import config, metrics as M
from ..collect import assign_group, detect_short


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def is_news_clip(category_id: str | None, channel_title: str | None) -> bool:
    if str(category_id or "") in config.NEWS_CATEGORIES:
        return True
    ct = str(channel_title or "")
    return bool(ct and config.NEWS_CHANNEL_RE.search(ct))


def vcard(v: dict, chans: dict, gbench: dict, cards_state: dict, today: str, compact: bool = False) -> dict:
    sc = v["score"]
    base = {
        "id": v["video_id"], "t": v["title"], "c": v["channel_id"], "ct": v["channel_title"],
        "pub": (v["published_at"] or "")[:10], "dur": v["duration_s"], "sh": v["is_short"], "cat": v["category_id"],
        "v": v["views"], "lk": v["likes"], "cm": v["comments"], "th": v["thumb"],
        "mx": round(v["multiple"], 2) if v["multiple"] else None, "med": v["channel_median"],
        "v24": v["views_24h"], "rk": v["chart_rank"], "lb": v["labels"], "g": v["group"],
        "rule_g": v.get("rule_group"), "ai_g": v.get("ai_group"),
        "sc": sc, "rc": list(v["recipe"]), "rpm": [round(v["rpm_lo"]), round(v["rpm_hi"])],
        "src": v["source"], "ai": v.get("ai"), "lang": v["lang"],
        "cc": (chans.get(v["channel_id"]) or {}).get("country"),
        "subs": v.get("subs"),
        "low_fit": bool(sc.get("low_fit")),
        "region_scope": v.get("region_scope", "kr"),
        "is_news_clip": bool(v.get("is_news_clip")),
    }
    if not compact:
        base["dec"] = M.decision_badges(v, (gbench.get(v["group"]) or {}).get("views"), cards_state.get(v["video_id"]), today)
    return base


def _weight_multiplier(learned: dict, category_id: str | None, is_short: bool) -> float:
    if not learned.get("active"):
        return 1.0
    cat_w = float((learned.get("by_category") or {}).get(str(category_id or "unknown"), 1.0))
    fmt_w = float((learned.get("by_format") or {}).get("short" if is_short else "long", 1.0))
    lo, hi = (learned.get("clamp") or [0.85, 1.15])[:2]
    return max(float(lo), min(float(hi), (cat_w + fmt_w) / 2.0))


def score_videos(con, today: str, yday: str):
    t = date.fromisoformat(today)
    rpm = config.load_rpm()
    mp = config.ROOT / "config" / "rpm_measured.yaml"
    rpm_measured = config.load_rpm(mp) if mp.exists() else {}
    learned = config.load_learned_weights(Path(config.DB_PATH).parent)

    chans = {r["channel_id"]: dict(r) for r in con.execute("SELECT * FROM channels")}
    vids = [dict(r) for r in con.execute("SELECT * FROM videos")]
    vd_today = {r[0]: r for r in con.execute("SELECT video_id, views, comments FROM video_daily WHERE date=?", (today,))}
    vd_yday = {r[0]: r for r in con.execute("SELECT video_id, views, comments FROM video_daily WHERE date=?", (yday,))}
    chart_rows = [dict(r) for r in con.execute("SELECT * FROM chart_daily WHERE date >= ?", ((t - timedelta(days=7)).isoformat(),))]

    by_channel: dict[str, list[dict]] = defaultdict(list)
    for v in vids:
        by_channel[v["channel_id"]].append(v)
    for _, vs in by_channel.items():
        vs.sort(key=lambda x: x["published_at"] or "", reverse=True)
        recent = vs[:config.RECENT_PER_CHANNEL]
        mature = [x for x in recent if (parse_date(x["published_at"]) or t) <= t - timedelta(days=3)]
        base = mature if len(mature) >= 5 else recent
        med_all = M.median([x["views"] for x in base])
        med_fmt = {}
        for fmt in (0, 1):
            same = [x["views"] for x in base if x["is_short"] == fmt]
            med_fmt[fmt] = M.median(same) if len(same) >= 5 else med_all
        for x in vs:
            x["channel_median"] = med_fmt[x["is_short"]]
            x["multiple"] = M.outlier_multiple(x["views"], x["channel_median"]) if len(recent) >= 5 else None

    # 국내 차트만 best_rank / chart_7d 에 반영 (해외 차트 격리 A-02)
    best_rank: dict[str, int] = {}
    chart_7d_kr: set[str] = set()
    foreign_ids: set[str] = set()
    for r in chart_rows:
        cat_id = str(r["category_id"] or "")
        if ":" in cat_id:
            foreign_ids.add(r["video_id"])
            continue
        if r["date"] == today:
            best_rank[r["video_id"]] = min(best_rank.get(r["video_id"], 999), r["rank"])
        chart_7d_kr.add(r["video_id"])

    inc24 = {}
    for vid, row in vd_today.items():
        y = vd_yday.get(vid)
        if y and row[1] is not None and y[1] is not None:
            inc24[vid] = (row[1] - y[1], ((row[2] or 0) - (y[2] or 0)) / max(1, y[2] or 0))
    inc_values = sorted(x[0] for x in inc24.values())

    ai_map = {}
    for vid, raw in con.execute("SELECT video_id, json FROM ai_teardown"):
        try:
            ai_map[vid] = json.loads(raw or "{}")
        except json.JSONDecodeError:
            continue

    buzz_min = int(config.SCORING["scoring"]["brave_issue_buzz_min"])
    vmap = {}
    for v in vids:
        ch = chans.get(v["channel_id"], {})
        pub = parse_date(v["published_at"])
        v["age_days"] = (t - pub).days if pub else None
        rule_group = ch.get("group") if ch.get("source") == "seed" else assign_group(v["title"] or "")
        ai = ai_map.get(v["video_id"]) or {}
        ai_group = ai.get("group") if isinstance(ai, dict) else None
        final_group = ai_group if (ai_group and ch.get("source") != "seed") else rule_group
        v["rule_group"] = rule_group
        v["ai_group"] = ai_group
        v["group"] = final_group
        v["source"] = ch.get("source")
        v["channel_title"] = ch.get("title")
        # 기존 DB 61~180초 쇼츠 소급 보정
        if not v.get("is_short") and 60 < (v.get("duration_s") or 0) <= 180:
            try:
                tags_list = json.loads(v.get("tags") or "[]")
                if not isinstance(tags_list, list):
                    tags_list = []
            except (TypeError, json.JSONDecodeError):
                tags_list = []
            if detect_short(v.get("duration_s") or 0, v.get("title") or "", tags_list):
                v["is_short"] = 1
        v["is_news_clip"] = is_news_clip(v["category_id"], v["channel_title"])
        cc = ch.get("country")
        is_kr = (cc == "KR") or (v.get("lang") == "ko") or (v["video_id"] in chart_7d_kr)
        v["region_scope"] = "kr" if is_kr else "overseas"

        # AI 그룹 확정 후 실측 RPM 적용 (A-09)
        lo, hi = M.rpm_for(rpm, v["category_id"], v["title"], bool(v["is_short"]), config.FINANCE_KW, config.HEALTH_KW)
        if not v["is_short"] and v["group"] in rpm_measured:
            lo, hi = rpm_measured[v["group"]]
        v["rpm_lo"], v["rpm_hi"] = lo, hi
        v["money_kw"] = any(k.lower() in (v["title"] or "").lower() for k in config.FINANCE_KW + config.HEALTH_KW)
        v["chart_rank"] = best_rank.get(v["video_id"])
        v["chart_within_7d"] = v["video_id"] in chart_7d_kr and (v["age_days"] is not None and v["age_days"] <= 7)

        if v["video_id"] in inc24:
            v["views_24h"], v["comments_24h_growth"] = inc24[v["video_id"]]
            v["views_24h_pct"] = M.percentile_rank(inc_values, v["views_24h"]) if len(inc_values) >= 5 else None
        else:
            v["views_24h"] = v["comments_24h_growth"] = v["views_24h_pct"] = None

        v["subs"] = None
        v["labels"] = M.labels(v)
        if ai and (ai.get("buzz_24h") or 0) >= buzz_min and "issue" not in v["labels"]:
            v["labels"].append("issue")

        v["_weight_mult"] = _weight_multiplier(learned, v["category_id"], bool(v["is_short"]))
        ai_fit = ai.get("fit") if isinstance(ai, dict) and ai.get("fit") is not None else None
        v["_ai_fit"] = ai_fit
        v["score"] = M.rework_score(v, ai_fit=ai_fit, small_bonus=False, weight_mult=v["_weight_mult"])
        v["ai"] = {k: ai[k] for k in ("angle", "reason", "buzz_24h") if isinstance(ai, dict) and k in ai} or None
        v["recipe"] = M.suggest_recipe(v)
        vmap[v["video_id"]] = v

    return chans, vids, by_channel, vmap, chart_rows, foreign_ids


def apply_small_channel_bonus(vids: list[dict]) -> None:
    """subs 채워진 뒤 '작은 채널 대박' +5 가점을 parts 에 명시해 재계산 (A-09)."""
    for v in vids:
        if "money" in v["labels"] and v["subs"] is not None and v["subs"] < M.SMALL_CHANNEL_SUBS:
            v["score"] = M.rework_score(
                v,
                ai_fit=v.get("_ai_fit"),
                small_bonus=True,
                weight_mult=v.get("_weight_mult", 1.0),
            )


def compute_group_benchmarks(vids: list[dict]) -> dict[str, dict]:
    gbench: dict[str, dict] = {}
    by_group: dict[str, list] = defaultdict(list)
    for v in vids:
        if v["group"] and not v["is_short"] and v["views"]:
            by_group[v["group"]].append(v)
    for g, vs in by_group.items():
        if len(vs) >= 5:
            med_v = M.median([x["views"] for x in vs]) or 0
            med_e = M.median([((x["likes"] or 0) + (x["comments"] or 0)) / x["views"] for x in vs]) or 0
            med_d = M.median([x["duration_s"] or 0 for x in vs]) or 0
            gbench[g] = {"n": len(vs), "views": round(med_v), "eng": round(med_e, 4), "dur": round(med_d)}
    return gbench
