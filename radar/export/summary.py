"""요약 JSON(summary.json)·주간 성과 리포트(신규 #1)·가중치 학습 현황(B-4)·트렌드."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from .. import config, metrics as M
from ..seed import load_seed
from ..services.report_svc import compute_weekly_performance
from ..trends import compute as compute_trends
from .scoring import write_json

KST = timezone(timedelta(hours=9))


def build_summary_and_trends(
    con,
    today: str,
    chans: dict,
    counts: dict,
    channel_benchmarks: dict,
    out_dir: Path,
    exports_dir: Path,
    last_run: dict | None,
    timings: dict[str, float],
) -> None:
    write_json(out_dir / "trends.json", compute_trends(con, today))

    q = [dict(r) for r in con.execute("SELECT date, SUM(units) u FROM quota_log GROUP BY date ORDER BY date DESC LIMIT 30")]
    qt = [dict(r) for r in con.execute("SELECT endpoint, job, units, calls FROM quota_log WHERE date=?", (today,))]
    _, excluded = load_seed()
    data_dir = Path(config.DB_PATH).parent
    calibration = config.load_learned_weights(data_dir)
    weekly_report = compute_weekly_performance(con, today, exports_dir=exports_dir, data_dir=data_dir)

    summary = {
        "date": today,
        "generated_at": datetime.now(KST).isoformat(timespec="minutes"),
        "mode": (last_run or {}).get("mode", "unknown"),
        "counts": counts,
        "quota": {
            "budget": config.QUOTA_BUDGET,
            "today": sum(x["units"] for x in qt),
            "by_endpoint": qt,
            "history": q,
        },
        "formulas": M.FORMULAS,
        "rpm": config.load_rpm(),
        "categories": config.CATEGORY_NAMES,
        "groups": sorted({c["group"] for c in chans.values() if c["group"]}),
        "seed_excluded": excluded,
        "last_run": last_run,
        "timings": timings,
        "repo": config.REPO,
        "calibration": {
            "active": bool(calibration.get("active")),
            "pos": int(calibration.get("pos") or 0),
            "neg": int(calibration.get("neg") or 0),
            "min_samples": int(calibration.get("min_samples") or 20),
            "updated_at": calibration.get("updated_at"),
        },
        "weekly_report": weekly_report,
        "channel_benchmarks": channel_benchmarks,
    }
    write_json(out_dir / "summary.json", summary)
