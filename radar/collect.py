"""일간 수집: 인기 차트 → 채널 통계 → 채널 최근 영상. 쿼터 예산 안에서 우선순위대로."""
from __future__ import annotations

import json
import re
import time
from datetime import date, timedelta

from . import config
from .quota import BudgetExceeded, Quota
from .youtube import ApiError

DUR = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")
HANGUL = re.compile(r"[가-힣]")
_SHORTS_CFG = config.SCORING["shorts"]
SHORTS_HARD_MAX = int(_SHORTS_CFG["hard_max_s"])
SHORTS_EXT_MAX = int(_SHORTS_CFG["extended_max_s"])
SHORTS_KW = [str(k).lower() for k in _SHORTS_CFG["keywords"]]


def parse_duration(s: str | None) -> int:
    if not s:
        return 0
    m = DUR.fullmatch(s)
    if not m:
        return 0
    d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def detect_short(duration_s: int, title: str, tags: list[str]) -> bool:
    """쇼츠 판정: 60초 이하, 또는 61~180초 + 쇼츠/릴스/틱톡/세로영상 표기."""
    if 0 < duration_s <= SHORTS_HARD_MAX:
        return True
    if 0 < duration_s <= SHORTS_EXT_MAX:
        text = ((title or "") + " " + " ".join(str(t) for t in (tags or []))).lower()
        return any(k in text for k in SHORTS_KW)
    return False


def detect_lang(title: str) -> str:
    return "ko" if HANGUL.search(title or "") else "other"


def _kw_hit(k: str, text: str) -> bool:
    k = k.lower()
    if k.isascii():
        return re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", text) is not None
    return k in text


def assign_group(title: str, extra: str = "") -> str | None:
    text = ((title or "") + " " + (extra or "")).lower()
    best, hits = None, 0
    for g, kws in config.GROUP_RULES.items():
        n = sum(1 for k in kws if _kw_hit(k, text))
        if n > hits:
            best, hits = g, n
    return best


def upsert_video(con, item: dict, today: str) -> str:
    sn, st, cd = item.get("snippet", {}), item.get("statistics", {}), item.get("contentDetails", {})
    vid = item["id"]
    tags = sn.get("tags") or []
    dur = parse_duration(cd.get("duration"))
    title = sn.get("title", "")
    thumbs = sn.get("thumbnails", {})
    thumb = (thumbs.get("medium") or thumbs.get("default") or {}).get("url")
    views, likes, comments = (int(st[k]) if st.get(k) is not None else None for k in ("viewCount", "likeCount", "commentCount"))
    con.execute(
        """INSERT INTO videos(video_id, channel_id, title, published_at, duration_s, is_short, category_id, tags, thumb, lang,
                              views, likes, comments, stats_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(video_id) DO UPDATE SET title=excluded.title, duration_s=excluded.duration_s, is_short=excluded.is_short,
             category_id=excluded.category_id, tags=excluded.tags, thumb=excluded.thumb, lang=excluded.lang,
             views=excluded.views, likes=excluded.likes, comments=excluded.comments, stats_at=excluded.stats_at""",
        (
            vid, sn.get("channelId"), title, sn.get("publishedAt"), dur, int(detect_short(dur, title, tags)),
            sn.get("categoryId"), json.dumps(tags[:15], ensure_ascii=False), thumb, detect_lang(title),
            views, likes, comments, today,
        ),
    )
    pub = (sn.get("publishedAt") or "")[:10]
    if pub:
        try:
            if 0 <= (date.fromisoformat(today) - date.fromisoformat(pub)).days <= 30:
                con.execute(
                    "INSERT OR REPLACE INTO video_daily(video_id, date, views, likes, comments) VALUES (?,?,?,?,?)",
                    (vid, today, views, likes, comments),
                )
        except ValueError:
            pass
    return vid


def sync_seed(con, seed: dict[str, dict], today: str) -> int:
    n = 0
    for cid, info in seed.items():
        cur = con.execute("SELECT source FROM channels WHERE channel_id=?", (cid,)).fetchone()
        if cur is None:
            con.execute(
                """INSERT INTO channels(channel_id, title, "group", source, added_at, active)
                   VALUES (?,?,?,?,?,1)""",
                (cid, info["channel"], info["group"], "seed", today),
            )
            n += 1
        else:
            con.execute("""UPDATE channels SET "group"=?, source='seed', active=1 WHERE channel_id=?""", (info["group"], cid))
    return n


def apply_exclusions(con) -> int:
    p = config.EXPORTS_DIR / "verdicts.json"
    if not p.exists():
        return 0
    data = json.loads(p.read_text(encoding="utf-8"))
    ids = [k for k, v in data.items() if v.get("action") == "exclude_channel"]
    for cid in ids:
        con.execute(
            """INSERT INTO channels(channel_id, title, source, added_at, active) VALUES (?,?, 'excluded', date('now'), 0)
               ON CONFLICT(channel_id) DO UPDATE SET active=0, source='excluded'""",
            (cid, data[cid].get("title")),
        )
    return len(ids)


def collect_charts(con, yt, today: str, stats: dict) -> None:
    from .youtube import ApiError, ChartNotFound

    universe = con.execute("SELECT COUNT(*) FROM channels WHERE active=1").fetchone()[0]
    for cat in config.CHART_CATEGORIES:
        token, rank = None, {"long": 0, "short": 0}
        for _ in range(config.CHART_PAGES):
            try:
                items, token = yt.most_popular(cat, token)
            except ChartNotFound:
                stats["chart_missing"].append(cat)
                break
            except ApiError as e:
                stats.setdefault("errors", []).append(f"chart {cat}: {e}")
                break
            for it in items:
                vid = upsert_video(con, it, today)
                is_short = con.execute("SELECT is_short FROM videos WHERE video_id=?", (vid,)).fetchone()[0]
                fmt = "short" if is_short else "long"
                rank[fmt] += 1
                con.execute(
                    "INSERT OR REPLACE INTO chart_daily(date, category_id, format, rank, video_id) VALUES (?,?,?,?,?)",
                    (today, cat, fmt, rank[fmt], vid),
                )
                stats["chart_rows"] += 1
                cid = it["snippet"]["channelId"]
                row = con.execute("SELECT active, source FROM channels WHERE channel_id=?", (cid,)).fetchone()
                ct = it["snippet"].get("channelTitle") or ""
                if not ct.endswith(" - Topic") and universe < config.UNIVERSE_CAP:
                    if row is None:
                        con.execute(
                            """INSERT INTO channels(channel_id, title, "group", source, added_at, active)
                               VALUES (?,?,?,?,?,1)""",
                            (cid, ct, assign_group(it["snippet"].get("title", "")), "chart", today),
                        )
                        universe += 1
                        stats["new_chart_channels"] += 1
                    elif row[0] == 0 and row[1] != "excluded":
                        con.execute("UPDATE channels SET active=1, last_stats_at=NULL WHERE channel_id=?", (cid,))
                        universe += 1
                        stats["new_chart_channels"] += 1
            if not token:
                break


def save_channel_items(con, items: list[dict], today: str, stats: dict) -> set[str]:
    seen = set()
    for it in items:
        sn, st, cd = it.get("snippet", {}), it.get("statistics", {}), it.get("contentDetails", {})
        seen.add(it["id"])
        subs = None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0))
        th = sn.get("thumbnails", {})
        con.execute(
            """UPDATE channels SET title=?, handle=?, country=?, uploads_playlist=?, thumb=?, published_at=?, last_stats_at=?
               WHERE channel_id=?""",
            (
                sn.get("title"), sn.get("customUrl"), sn.get("country"),
                cd.get("relatedPlaylists", {}).get("uploads"),
                (th.get("default") or {}).get("url"), sn.get("publishedAt"), today, it["id"],
            ),
        )
        con.execute(
            "INSERT OR REPLACE INTO channel_daily(channel_id, date, subs, views, videos) VALUES (?,?,?,?,?)",
            (it["id"], today, subs, int(st.get("viewCount", 0)), int(st.get("videoCount", 0))),
        )
        stats["channels_updated"] += 1
    return seen


def collect_foreign_charts(con, yt, today: str, stats: dict) -> None:
    from .youtube import ApiError, ChartNotFound

    for region, cat, _ in config.FOREIGN_CHARTS:
        token, rank = None, {"long": 0, "short": 0}
        for _ in range(2):
            try:
                items, token = yt.most_popular(cat, token, region=region)
            except (ChartNotFound, ApiError):
                break
            for it in items:
                vid = upsert_video(con, it, today)
                fmt = "short" if con.execute("SELECT is_short FROM videos WHERE video_id=?", (vid,)).fetchone()[0] else "long"
                rank[fmt] += 1
                con.execute(
                    "INSERT OR REPLACE INTO chart_daily(date, category_id, format, rank, video_id) VALUES (?,?,?,?,?)",
                    (today, f"{region}:{cat}", fmt, rank[fmt], vid),
                )
                stats["foreign_rows"] = stats.get("foreign_rows", 0) + 1
            if not token:
                break


def collect_channel_stats(con, yt, today: str, stats: dict) -> None:
    ids = [r[0] for r in con.execute("SELECT channel_id FROM channels WHERE active=1 ORDER BY source IN ('seed','manual') DESC, channel_id")]
    seen = set()
    for i in range(0, len(ids), 50):
        seen |= save_channel_items(con, yt.channels(ids[i:i + 50]), today, stats)
    missing = set(ids) - seen
    for cid in missing:
        con.execute("UPDATE channels SET active=0 WHERE channel_id=?", (cid,))
    stats["channels_missing"] = len(missing)


def collect_recent_videos(con, yt, today: str, stats: dict, deadline: float | None = None) -> None:
    """당일 수집 완료 video_id 를 메모리 set 으로 프리로드해 SELECT 폭주를 제거하고, 예외 시에도 finally 로 flush."""
    rows = con.execute(
        """SELECT channel_id, uploads_playlist FROM channels
           WHERE active=1 AND uploads_playlist IS NOT NULL
           ORDER BY (source IN ('seed','manual')) DESC, COALESCE(last_videos_at,'') ASC"""
    ).fetchall()
    already_today: set[str] = {r[0] for r in con.execute("SELECT video_id FROM videos WHERE stats_at=?", (today,))}
    pending: list[str] = []

    def flush(force: bool) -> None:
        while len(pending) >= 400 or (force and pending):
            take = pending[:400]
            del pending[:400]
            batches = [take[i:i + 50] for i in range(0, len(take), 50)]
            for it in yt.videos_many(batches):
                vid = upsert_video(con, it, today)
                already_today.add(vid)
                stats["videos_updated"] += 1

    try:
        for i in range(0, len(rows), 16):
            if deadline and time.monotonic() > deadline:
                stats["stopped_by_time"] = True
                break
            group = rows[i:i + 16]
            results = yt.playlist_items_many([r["uploads_playlist"] for r in group], config.RECENT_PER_CHANNEL)
            for r, items in zip(group, results):
                for it in items:
                    vid = it["contentDetails"]["videoId"]
                    if vid not in already_today:
                        already_today.add(vid)
                        pending.append(vid)
                con.execute("UPDATE channels SET last_videos_at=? WHERE channel_id=?", (today, r["channel_id"]))
                stats["channels_videos_fetched"] += 1
            flush(False)
            if stats["channels_videos_fetched"] % 160 == 0:
                print(f"  … 최근 영상 {stats['channels_videos_fetched']}/{len(rows)}채널, 쿼터 {yt.quota.used_today()}", flush=True)
    finally:
        flush(True)


def prune(con, today: str, vacuum: bool | None = None) -> dict:
    """보존 기간 만료 행 + 고아 레코드 연쇄 정리 + 월요일(또는 vacuum=True) VACUUM."""
    t = date.fromisoformat(today)
    snap_cut = (t - timedelta(days=config.SNAPSHOT_RETENTION_DAYS)).isoformat()
    vsnap_cut = (t - timedelta(days=config.VIDEO_SNAPSHOT_DAYS)).isoformat()
    stale_cut = (t - timedelta(days=config.STALE_DAYS)).isoformat()
    chart_cut = (t - timedelta(days=config.CHART_RETENTION_DAYS)).isoformat()
    out = {
        "channel_daily": con.execute("DELETE FROM channel_daily WHERE date < ?", (snap_cut,)).rowcount,
        "chart_daily": con.execute("DELETE FROM chart_daily WHERE date < ?", (chart_cut,)).rowcount,
        "stale_videos": con.execute("DELETE FROM videos WHERE COALESCE(stats_at,'') < ?", (stale_cut,)).rowcount,
    }
    out["old_videos"] = con.execute(
        """DELETE FROM videos WHERE video_id IN (
             SELECT video_id FROM (SELECT video_id, ROW_NUMBER() OVER (PARTITION BY channel_id ORDER BY published_at DESC) rn FROM videos)
             WHERE rn > ?) AND video_id NOT IN (SELECT video_id FROM chart_daily)""",
        (config.RECENT_PER_CHANNEL + 10,),
    ).rowcount
    out["video_daily"] = con.execute("DELETE FROM video_daily WHERE date < ?", (vsnap_cut,)).rowcount
    out["orphan_video_daily"] = con.execute("DELETE FROM video_daily WHERE video_id NOT IN (SELECT video_id FROM videos)").rowcount
    out["orphan_ai_teardown"] = con.execute("DELETE FROM ai_teardown WHERE video_id NOT IN (SELECT video_id FROM videos)").rowcount
    out["stale_channels"] = con.execute(
        "UPDATE channels SET active=0 WHERE source NOT IN ('seed','manual') AND active=1 AND COALESCE(last_stats_at, added_at) < ?",
        (stale_cut,),
    ).rowcount
    out["inactive_channels"] = con.execute(
        """UPDATE channels SET active=0 WHERE source='chart' AND active=1 AND added_at < ?
           AND last_videos_at IS NOT NULL AND last_videos_at >= ?
           AND channel_id NOT IN (SELECT channel_id FROM videos WHERE published_at >= ?)""",
        (stale_cut, stale_cut, stale_cut),
    ).rowcount
    con.commit()
    do_vacuum = (t.weekday() == 0) if vacuum is None else bool(vacuum)
    out["vacuumed"] = False
    if do_vacuum:
        try:
            con.execute("VACUUM")
            out["vacuumed"] = True
        except Exception as e:  # noqa: BLE001
            print(f"  VACUUM 건너뜀: {e}")
    return out


def run_daily(con, yt, quota: Quota, seed: dict[str, dict], today: str, time_budget_s: float | None = None) -> dict:
    deadline = time.monotonic() + time_budget_s if time_budget_s else None
    stats = {
        "date": today, "chart_rows": 0, "chart_missing": [], "new_chart_channels": 0, "channels_updated": 0,
        "videos_updated": 0, "channels_videos_fetched": 0, "stopped_by_budget": False, "stopped_by_time": False,
    }
    stats["new_seed_channels"] = sync_seed(con, seed, today)
    stats["excluded_channels"] = apply_exclusions(con)
    try:
        t0 = time.monotonic()
        collect_charts(con, yt, today, stats)
        collect_foreign_charts(con, yt, today, stats)
        stats["t_charts_s"] = round(time.monotonic() - t0, 1)
        print(f"  차트 {stats['chart_rows']}행 ({stats['t_charts_s']}s) · 채널 통계 시작 (쿼터 {quota.used_today()})", flush=True)
        t0 = time.monotonic()
        collect_channel_stats(con, yt, today, stats)
        stats["t_channels_s"] = round(time.monotonic() - t0, 1)
        print(f"  채널 {stats['channels_updated']}개 갱신 ({stats['t_channels_s']}s) · 최근 영상 시작 (쿼터 {quota.used_today()})", flush=True)
        t0 = time.monotonic()
        collect_recent_videos(con, yt, today, stats, deadline)
        stats["t_videos_s"] = round(time.monotonic() - t0, 1)
    except BudgetExceeded as e:
        stats["stopped_by_budget"] = True
        stats["budget_message"] = str(e)
    except ApiError as e:
        stats.setdefault("errors", []).append(str(e))
    t0 = time.monotonic()
    stats["pruned"] = prune(con, today)
    stats["t_prune_s"] = round(time.monotonic() - t0, 1)
    stats["units_used"] = quota.used_today()
    con.commit()
    return stats
