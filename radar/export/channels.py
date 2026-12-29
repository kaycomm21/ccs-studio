"""채널 지표·순위·상세·경쟁 채널 업로드 주기/포맷 벤치마크(신규 #3)·원자적 교체."""
from __future__ import annotations

import shutil
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .. import config, metrics as M
from .scoring import parse_date, vcard, write_json

KST = timezone(timedelta(hours=9))


def compute_channel_features(con, today: str, chans: dict, by_channel: dict, vids: list[dict]):
    t = date.fromisoformat(today)
    ppl_cfg = config.load_rpm(config.ROOT / "config" / "ppl_kr.yaml")
    hist: dict[str, list] = defaultdict(list)
    for r in con.execute("SELECT channel_id, date, subs, views, videos FROM channel_daily ORDER BY date"):
        hist[r[0]].append((r[1], r[2], r[3], r[4]))

    feats: dict[str, dict] = {}
    for cid, ch in chans.items():
        if not ch["active"] or (ch.get("title") or "").endswith(" - Topic"):
            continue
        h = hist.get(cid, [])
        last = h[-1] if h else None
        subs = last[1] if last else None
        vs = by_channel.get(cid, [])[:config.RECENT_PER_CHANNEL]
        window = [x for x in h if x[0] >= (t - timedelta(days=30)).isoformat()]
        days_hist = len(h)
        growth = sub_gain = view_gain = None
        if len(window) >= 7 and window[0][1] is not None and subs is not None:
            sub_gain = subs - window[0][1]
            growth = sub_gain / window[0][1] if window[0][1] > 0 else None
            view_gain = (window[-1][2] or 0) - (window[0][2] or 0)
        v30 = [v for v in vs if v["age_days"] is not None and v["age_days"] <= 30]
        views30_uploads = sum(v["views"] or 0 for v in v30)
        longs = [v for v in vs if not v["is_short"]]
        avg_views = (sum(v["views"] or 0 for v in vs) / len(vs)) if vs else None
        eff = (sum(v["views"] or 0 for v in (longs or vs)) / len(longs or vs) / subs) if vs and subs else None
        eng = M.median([((v["likes"] or 0) + (v["comments"] or 0)) / v["views"] for v in vs if v["views"]])
        pub_days = [(t - parse_date(v["published_at"])).days for v in vs if parse_date(v["published_at"]) is not None]
        cons = M.upload_consistency(pub_days)
        if cons is not None:
            cons *= min(1.0, len(v30) / 4)
        ofreq = (sum(1 for v in vs if (v["multiple"] or 0) >= 3) / len(vs)) if len(vs) >= 5 else None
        rev_lo = sum((v["views"] or 0) * v["rpm_lo"] / 1000 for v in v30)
        rev_hi = sum((v["views"] or 0) * v["rpm_hi"] / 1000 for v in v30)
        flags = []
        if subs and subs >= 10000 and avg_views is not None and avg_views / subs < 0.05:
            flags.append("조회÷구독 5% 미만")
        if growth and growth > 0.1 and view_gain is not None and window and (window[0][2] or 0) and view_gain / window[0][2] < 0.01:
            flags.append("구독 급증 대비 조회 정체")
        ppl = None
        if longs:
            avg_long = sum(v["views"] or 0 for v in longs) / len(longs)
            lo_c, hi_c = ppl_cfg.get("cpv_long", (15, 50))
            mn = ppl_cfg.get("min_fee", (300000, 1000000))
            ppl = [round(max(mn[0], avg_long * lo_c), -4), round(max(mn[1], avg_long * hi_c), -4)]
        feats[cid] = {
            "ppl": ppl, "subs": subs, "growth": growth, "sub_gain": sub_gain, "view_gain": view_gain,
            "efficiency": eff, "engagement": eng, "consistency": cons, "outlier_freq": ofreq,
            "avg_views": avg_views, "views30_uploads": views30_uploads, "uploads30": len(v30),
            "rev": [round(rev_lo), round(rev_hi)], "flags": flags, "days_hist": days_hist,
        }
        for v in by_channel.get(cid, []):
            v["subs"] = subs

    uni = {k: [f[k] for f in feats.values() if f[k] is not None] for k in M.GRADE_WEIGHTS}
    for cid, f in feats.items():
        f["grade"] = M.grade(f, uni)
    return hist, feats


def _compute_group_format_benchmarks(chans: dict, by_channel: dict, feats: dict) -> dict[str, dict]:
    """신규 #3: DB videos 기반 그룹별 최적 길이·업로드 간격·쇼츠/롱폼 비율 산출 (쿼터·AI 0)."""
    grp_channels: dict[str, list[str]] = defaultdict(list)
    for cid in feats:
        g = chans[cid].get("group")
        if g:
            grp_channels[g].append(cid)
    out: dict[str, dict] = {}
    for g, cids in sorted(grp_channels.items()):
        all_vids = []
        intervals: list[float] = []
        for cid in cids:
            vs = by_channel.get(cid, [])[:config.RECENT_PER_CHANNEL]
            all_vids.extend(vs)
            dates = sorted([parse_date(v["published_at"]) for v in vs if parse_date(v["published_at"]) is not None])
            for a, b in zip(dates, dates[1:]):
                diff = (b - a).days
                if diff >= 0:
                    intervals.append(float(diff))
        if not all_vids:
            continue
        longs = [v for v in all_vids if not v["is_short"] and (v["duration_s"] or 0) > 0]
        shorts = [v for v in all_vids if v["is_short"]]
        total = len(all_vids)
        short_ratio = round(len(shorts) / total, 3)
        long_ratio = round(1.0 - short_ratio, 3)
        # 상위 조회 롱폼 25% 기준 최적 길이 중앙값
        long_sorted = sorted(longs, key=lambda x: x["views"] or 0, reverse=True)
        top_longs = long_sorted[:max(1, len(long_sorted) // 4)] if long_sorted else []
        opt_dur = int(M.median([x["duration_s"] for x in top_longs]) or 0) if top_longs else 0
        med_interval = round(M.median(intervals), 1) if intervals else None
        long_avg_v = (sum(x["views"] or 0 for x in longs) / len(longs)) if longs else 0
        short_avg_v = (sum(x["views"] or 0 for x in shorts) / len(shorts)) if shorts else 0
        best_format = "long" if long_avg_v >= short_avg_v else "short"
        out[g] = {
            "group": g,
            "sample_channels": len(cids),
            "sample_videos": total,
            "optimal_dur_s": opt_dur,
            "upload_interval_days": med_interval,
            "short_ratio": short_ratio,
            "long_ratio": long_ratio,
            "best_format": best_format,
        }
    return out


def build_rankings_and_details(
    con,
    today: str,
    t: date,
    chans: dict,
    by_channel: dict,
    hist: dict,
    feats: dict,
    gbench: dict,
    cards_state: dict,
    out_dir: Path,
) -> dict[str, dict]:
    channel_benchmarks = _compute_group_format_benchmarks(chans, by_channel, feats)

    rows = []
    for cid, f in feats.items():
        ch = chans[cid]
        top = max(by_channel.get(cid, [])[:30], key=lambda v: v["multiple"] or 0, default=None)
        vs30 = [v for v in by_channel.get(cid, []) if v["age_days"] is not None and v["age_days"] <= 30]
        pop = sum((v["views"] or 0) + 10 * (v["likes"] or 0) for v in vs30)
        cats = Counter(v["category_id"] for v in by_channel.get(cid, [])[:30] if v["category_id"])
        f["cat"] = cats.most_common(1)[0][0] if cats else None
        f["pop"] = pop
        # 경량화된 rankings.json top 객체 (D-4)
        top_slim = (
            {"id": top["video_id"], "t": top["title"], "mx": round(top["multiple"], 2), "rc": list(top["recipe"])}
            if top and (top["multiple"] or 0) >= 3
            else None
        )
        rows.append({
            "id": cid, "t": ch["title"], "h": ch["handle"], "cat": f["cat"], "pop": pop,
            "g": ch["group"], "src": ch["source"], "th": ch["thumb"],
            "subs": f["subs"], "sg": f["sub_gain"], "sgr": f["growth"], "vg": f["view_gain"],
            "v30": f["views30_uploads"], "avg": f["avg_views"], "up30": f["uploads30"],
            "gr": f["grade"]["letter"], "gs": f["grade"]["score"], "fl": f["flags"], "rev": f["rev"],
            "top": top_slim, "dh": f["days_hist"],
        })
    write_json(out_dir / "rankings.json", {"date": today, "items": rows, "benchmarks": channel_benchmarks})
    write_json(out_dir / "search.json", [[r["id"], r["t"], r["h"], r["subs"], r["g"]] for r in rows])

    def rank_of(key):
        order = sorted([c for c in feats if feats[c].get(key) is not None], key=lambda c: -feats[c][key])
        return {c: i + 1 for i, c in enumerate(order)}

    rk_subs, rk_pop, rk_v30 = rank_of("subs"), rank_of("pop"), rank_of("views30_uploads")
    cat_members = defaultdict(list)
    for c, f in feats.items():
        cat_members[f.get("cat")].append(c)
    rk_cat = {}
    for cat, mem in cat_members.items():
        for i, c in enumerate(sorted(mem, key=lambda c: -(feats[c]["subs"] or 0))):
            rk_cat[c] = i + 1

    def vid_stats(vs):
        n = len(vs)
        if not n:
            return None
        views = [v["views"] or 0 for v in vs]
        return {
            "n": n, "avg_views": sum(views) / n,
            "like_rate": M.median([(v["likes"] or 0) / v["views"] for v in vs if v["views"]]),
            "comment_rate": M.median([(v["comments"] or 0) / v["views"] for v in vs if v["views"]]),
        }

    cat_stats = {cat: vid_stats([v for c in mem for v in by_channel.get(c, [])[:30]]) for cat, mem in cat_members.items()}

    # 원자적 교체: channels_tmp 에 모두 쓴 뒤 교체 (A-20)
    tmp_dir = out_dir / "channels_tmp"
    target_dir = out_dir / "channels"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    for cid, f in feats.items():
        ch = chans[cid]
        h = hist.get(cid, [])
        fc_subs = M.holt_forecast([x[1] for x in h])
        fc_views = M.holt_forecast([x[2] for x in h])
        ms = {}
        if fc_subs and f["subs"] is not None:
            for target in (100_000, 1_000_000):
                d = M.milestone_days(f["subs"], fc_subs["trend_per_day"], target)
                ms[str(target)] = None if d is None else (t + timedelta(days=d)).isoformat()
        vs = by_channel.get(cid, [])[:config.RECENT_PER_CHANNEL]
        heat = [[0] * 24 for _ in range(7)]
        pub_dates = []
        for v in vs:
            if v["published_at"]:
                dt = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00")).astimezone(KST)
                heat[dt.weekday()][dt.hour] += 1
                pub_dates.append(dt.date())
        pub_dates.sort()
        gaps = [(b - a).days for a, b in zip(pub_dates, pub_dates[1:]) if (b - a).days >= 0]
        titles = [v["title"] or "" for v in vs]
        long_vs = [v for v in vs if not v["is_short"]]
        fmt = {
            "n": len(vs),
            "short_ratio": (sum(v["is_short"] or 0 for v in vs) / len(vs)) if vs else None,
            "avg_dur": (sum(v["duration_s"] or 0 for v in long_vs) / len(long_vs)) if long_vs else 0,
            "upload_interval_days": round(M.median(gaps), 1) if gaps else None,
            "title_len": (sum(len(x) for x in titles) / len(titles)) if titles else None,
            "title_num": (sum(any(c.isdigit() for c in x) for x in titles) / len(titles)) if titles else None,
            "title_q": (sum("?" in x for x in titles) / len(titles)) if titles else None,
            "heat": heat,
        }
        daily = []
        for prev_row, row in zip(h[-366:], h[-365:]):
            daily.append({
                "d": row[0], "subs": row[1],
                "ds": None if row[1] is None or prev_row[1] is None else row[1] - prev_row[1],
                "views": row[2],
                "dv": None if row[2] is None or prev_row[2] is None else row[2] - prev_row[2],
            })
        allvs = by_channel.get(cid, [])
        v90 = [v for v in allvs if v["age_days"] is not None and v["age_days"] <= 90]
        mine = vid_stats(v90) or vid_stats(allvs[:30])
        subs_me = f["subs"] or 0
        similar = sorted(
            [c for c in cat_members.get(f.get("cat"), []) if c != cid and feats[c]["subs"]],
            key=lambda c: abs((feats[c]["subs"] or 0) - subs_me),
        )[:6]
        group_peers = [c for c in feats if c != cid and chans[c]["group"] and chans[c]["group"] == ch["group"]]
        peer_avg = M.median([feats[c]["avg_views"] for c in group_peers if feats[c]["avg_views"]]) if group_peers else None
        cat_avg = M.median([feats[c]["avg_views"] for c in cat_members.get(f.get("cat"), []) if c != cid and feats[c]["avg_views"]])
        write_json(
            tmp_dir / f"{cid}.json",
            {
                "ranks": {
                    "subs": rk_subs.get(cid), "pop": rk_pop.get(cid), "views30": rk_v30.get(cid),
                    "cat": rk_cat.get(cid), "cat_n": len(cat_members.get(f.get("cat"), [])),
                    "n": len(feats), "cat_id": f.get("cat"),
                },
                "daily": daily[::-1],
                "video_stats": {"mine": mine, "category": cat_stats.get(f.get("cat"))},
                "perf": {
                    "avg_views": f["avg_views"], "group_median": peer_avg, "category_median": cat_avg,
                    "group": ch["group"], "category": config.CATEGORY_NAMES.get(f.get("cat"), f.get("cat")),
                },
                "group_benchmark": channel_benchmarks.get(ch["group"]) if ch.get("group") else None,
                "similar": [
                    {"id": c, "t": chans[c]["title"], "th": chans[c]["thumb"], "subs": feats[c]["subs"], "avg": feats[c]["avg_views"], "gr": feats[c]["grade"]["letter"]}
                    for c in similar
                ],
                "rev_year": [r * 12 for r in f["rev"]],
                "top_videos": [vcard(v, chans, gbench, cards_state, today) for v in sorted(allvs, key=lambda v: -(v["views"] or 0))[:10]],
                "id": cid, "t": ch["title"], "handle": ch["handle"], "g": ch["group"], "src": ch["source"], "th": ch["thumb"],
                "country": ch["country"], "hist": h[-365:], "f": {k: f[k] for k in f if k != "grade"}, "grade": f["grade"],
                "fc_subs": fc_subs, "fc_views": fc_views, "milestones": ms, "fmt": fmt,
                "videos": [vcard(v, chans, gbench, cards_state, today) for v in vs],
            },
        )

    if target_dir.exists():
        shutil.rmtree(target_dir)
    tmp_dir.rename(target_dir)
    return channel_benchmarks
