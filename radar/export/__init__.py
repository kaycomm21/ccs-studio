"""집계 JSON 빌드 패키지 (radar/export.py 분해본)."""
from __future__ import annotations

import time
from datetime import date, timedelta
from pathlib import Path

from .. import config, metrics as M
from . import channels as ch_mod
from . import charts as chart_mod
from . import queue as queue_mod
from . import scoring as sc_mod
from . import summary as sum_mod


def _d(s: str | None):
    return sc_mod.parse_date(s)


def _load_json(p: Path, default):
    return sc_mod.load_json(p, default)


def _write(p: Path, obj) -> None:
    sc_mod.write_json(p, obj)


def build(
    con,
    today: str,
    out_dir: Path | None = None,
    exports_dir: Path | None = None,
    last_run: dict | None = None,
) -> dict:
    """DB → web/public/data/*.json 일괄 생성 (단계별 타이밍 계측 포함)."""
    t_start = time.monotonic()
    out_dir = Path(out_dir or config.WEB_DATA_DIR)
    exports_dir = Path(exports_dir or config.EXPORTS_DIR)
    t = date.fromisoformat(today)
    yday = (t - timedelta(days=1)).isoformat()
    timings: dict[str, float] = {}

    t0 = time.monotonic()
    chans, vids, by_channel, vmap, chart_rows, foreign_ids = sc_mod.score_videos(con, today, yday)
    timings["score_videos_s"] = round(time.monotonic() - t0, 2)

    t0 = time.monotonic()
    hist, feats = ch_mod.compute_channel_features(con, today, chans, by_channel, vids)
    sc_mod.apply_small_channel_bonus(vids)
    gbench = sc_mod.compute_group_benchmarks(vids)
    timings["channel_features_s"] = round(time.monotonic() - t0, 2)

    t0 = time.monotonic()
    top3, rest, verdicts, cards_state = queue_mod.build_queue_and_packages(
        today, vids, vmap, chans, gbench, out_dir, exports_dir,
    )
    timings["queue_packages_s"] = round(time.monotonic() - t0, 2)

    t0 = time.monotonic()
    kr_charts_count, surging = chart_mod.build_charts_and_surging(
        con, today, yday, vids, vmap, chans, hist, feats, gbench, cards_state, out_dir,
    )
    timings["charts_surging_s"] = round(time.monotonic() - t0, 2)

    t0 = time.monotonic()
    channel_benchmarks = ch_mod.build_rankings_and_details(
        con, today, t, chans, by_channel, hist, feats, gbench, cards_state, out_dir,
    )
    timings["rankings_details_s"] = round(time.monotonic() - t0, 2)

    t0 = time.monotonic()
    counts = {
        "channels_active": len(feats),
        "channels_seed": sum(1 for c in chans.values() if c["source"] == "seed" and c["active"]),
        "videos": len(vids),
        "chart_rows_today": kr_charts_count,
        "surging": len(surging),
        "cards_pending": len(top3) + len(rest),
        "decided": len(verdicts),
    }
    sum_mod.build_summary_and_trends(
        con, today, chans, counts, channel_benchmarks, out_dir, exports_dir, last_run, timings,
    )
    timings["summary_trends_s"] = round(time.monotonic() - t0, 2)
    timings["total_export_s"] = round(time.monotonic() - t_start, 2)
    return counts


__all__ = ["build", "M"]
