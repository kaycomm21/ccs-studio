"""판정 기준 보정 리포트 + 규칙형 가중치 학습 훅(B-4).

- 배수 기준별 급상승 건수
- 30일간 카드 → 생산 큐 전환율 < 10% 인 카테고리 = 수집 중단 후보
- verdicts.json 양성(queue) vs 음성(drop/exclude_channel + 7일 경과 미판정 cards_state.json)
  → 각 표본 min_pos/min_neg(기본 20건) 충족 시 ±15% 클램프 보정치를 data/learned_weights.json 으로 저장
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import config, metrics as M


def _clamp(val: float, lo: float, hi: float) -> float:
    return round(max(lo, min(hi, val)), 3)


def learn_weights(
    con,
    today: str,
    exports_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict:
    """판정 기록과 7일 무응답 카드를 집계해 learned_weights.json 을 산출한다."""
    cal = config.SCORING["calibration"]
    min_pos = int(cal["min_pos"])
    min_neg = int(cal["min_neg"])
    lo, hi = float(cal["clamp_min"]), float(cal["clamp_max"])
    exp_dir = Path(exports_dir or config.EXPORTS_DIR)
    d_dir = Path(data_dir or Path(config.DB_PATH).parent)
    t = date.fromisoformat(today)

    v_path = exp_dir / "verdicts.json"
    verdicts = json.loads(v_path.read_text(encoding="utf-8")) if v_path.exists() else {}
    c_path = d_dir / "cards_state.json"
    cards = json.loads(c_path.read_text(encoding="utf-8")) if c_path.exists() else {}

    pos_ids: set[str] = set()
    neg_ids: set[str] = set()
    for vid, rec in verdicts.items():
        if not isinstance(rec, dict):
            continue
        act = rec.get("action")
        if act == "queue":
            pos_ids.add(str(vid))
        elif act in ("drop", "exclude_channel"):
            neg_ids.add(str(vid))

    archive_days = config.CARD_ARCHIVE_DAYS
    for vid, first_s in cards.items():
        if str(vid) in verdicts:
            continue
        try:
            if (t - date.fromisoformat(str(first_s))).days >= archive_days:
                neg_ids.add(str(vid))
        except ValueError:
            continue

    pos_n, neg_n = len(pos_ids), len(neg_ids)
    active = pos_n >= min_pos and neg_n >= min_neg
    by_cat: dict[str, float] = {}
    by_fmt: dict[str, float] = {}

    if active:
        all_ids = sorted(pos_ids | neg_ids)
        meta: dict[str, tuple[str, str]] = {}
        for i in range(0, len(all_ids), 200):
            chunk = all_ids[i:i + 200]
            qmarks = ",".join("?" * len(chunk))
            for vid, cat, is_short in con.execute(
                f"SELECT video_id, category_id, is_short FROM videos WHERE video_id IN ({qmarks})", chunk
            ):
                meta[str(vid)] = (str(cat or "unknown"), "short" if is_short else "long")
        global_rate = pos_n / max(1, pos_n + neg_n)
        cat_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        fmt_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for vid in all_ids:
            if vid not in meta:
                continue
            cat, fmt = meta[vid]
            is_pos = 1 if vid in pos_ids else 0
            cat_counts[cat][0] += is_pos
            cat_counts[cat][1] += 1
            fmt_counts[fmt][0] += is_pos
            fmt_counts[fmt][1] += 1
        for cat, (p, n) in cat_counts.items():
            if n >= 5 and global_rate > 0:
                raw_ratio = ((p + 1) / (n + 2)) / global_rate
                by_cat[cat] = _clamp(raw_ratio, lo, hi)
        for fmt, (p, n) in fmt_counts.items():
            if n >= 5 and global_rate > 0:
                raw_ratio = ((p + 1) / (n + 2)) / global_rate
                by_fmt[fmt] = _clamp(raw_ratio, lo, hi)

    result = {
        "updated_at": today,
        "active": active,
        "pos": pos_n,
        "neg": neg_n,
        "min_pos": min_pos,
        "min_neg": min_neg,
        "min_samples": max(min_pos, min_neg),
        "clamp": [lo, hi],
        "by_category": by_cat,
        "by_format": by_fmt,
    }
    d_dir.mkdir(parents=True, exist_ok=True)
    (d_dir / "learned_weights.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def report(con, today: str, target_surging: int | None = None) -> str:
    cal = config.SCORING["calibration"]
    target_surging = int(target_surging or cal["target_surging"])
    t = date.fromisoformat(today)
    since = (t - timedelta(days=14)).isoformat()
    rows = con.execute(
        """SELECT v.video_id, v.channel_id, v.views, v.is_short, v.published_at, v.category_id
           FROM videos v WHERE v.published_at >= ? AND v.views >= ?""",
        (since, M.MIN_VIEWS),
    ).fetchall()
    meds = {}
    for cid, in con.execute("SELECT DISTINCT channel_id FROM videos"):
        vs = [r[0] for r in con.execute("SELECT views FROM videos WHERE channel_id=? ORDER BY published_at DESC LIMIT 30", (cid,))]
        meds[cid] = M.median(vs) if len(vs) >= 5 else None
    mults = [r[2] / meds[r[1]] for r in rows if meds.get(r[1]) and meds[r[1]] >= M.MIN_MEDIAN]
    th_rows = []
    rec = None
    for th in (3, 5, 7, 10, 15, 20):
        n = sum(1 for m in mults if m >= th)
        th_rows.append(f"| {th}× | {n:,} |")
        if rec is None and n <= target_surging:
            rec = th

    verdicts = {}
    p = config.EXPORTS_DIR / "verdicts.json"
    if p.exists():
        verdicts = json.loads(p.read_text(encoding="utf-8"))
    acts = Counter(v.get("action") for v in verdicts.values() if isinstance(v, dict))
    state_p = Path(config.DB_PATH).parent / "cards_state.json"
    cards = json.loads(state_p.read_text(encoding="utf-8")) if state_p.exists() else {}
    cut = (t - timedelta(days=30)).isoformat()
    shown = [vid for vid, d in cards.items() if str(d) >= cut]
    by_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for vid in shown:
        r = con.execute("SELECT category_id FROM videos WHERE video_id=?", (vid,)).fetchone()
        cat = config.CATEGORY_NAMES.get(r[0], r[0]) if r else "알수없음"
        by_cat[cat][0] += 1
        if verdicts.get(vid, {}).get("action") == "queue":
            by_cat[cat][1] += 1
    learned = learn_weights(con, today)
    days = con.execute("SELECT COUNT(DISTINCT date) FROM channel_daily").fetchone()[0]
    L = [
        f"# ⓒ 판정 기준 보정 리포트 ({today})", "",
        f"> 데이터 {days}일치. **30일 미만이면 참고용**.", "",
        "## 1. 급상승 배수 기준 (최근 14일, 조회 1만↑)", "| 기준 | 건수 |", "|---:|---:|", *th_rows, "",
        f"→ 화면 목표 {target_surging}건 이하가 되는 최소 기준: **{rec or '20× 초과'}배**", "",
        "## 2. 판정 분포", "| 판정 | 건수 |", "|---|---:|",
        *([f"| {k} | {v} |" for k, v in acts.most_common()] or ["| 없음 | 0 |"]), "",
        "## 3. 규칙형 가중치 학습 상태",
        f"- 상태: {'✅ 활성 (±15% 클램프 적용)' if learned['active'] else '⏳ 표본 누적 중'}",
        f"- 양성(Cue): **{learned['pos']} / {learned['min_pos']}** · 음성(폐기/제외/7일 미판정): **{learned['neg']} / {learned['min_neg']}**", "",
        "## 4. 수집 중단 후보 (카테고리별 30일 카드→생산큐 전환율)", "| 카테고리 | 노출 카드 | 생산큐 | 전환율 | 판정 |", "|---|---:|---:|---:|---|",
    ]
    min_c = int(cal["drop_min_cards"])
    thr = float(cal["drop_rate_threshold"])
    for cat, (n, q) in sorted(by_cat.items(), key=lambda x: -x[1][0]):
        rate = q / n if n else 0
        verdict = "⛔ 중단 후보" if n >= min_c and rate < thr else ("관찰" if n < min_c else "유지")
        L.append(f"| {cat} | {n} | {q} | {rate:.0%} | {verdict} |")
    L += ["", "※ '중단 후보'는 자동 삭제하지 않는다. 운영자가 순위 화면의 [수집 제외] 또는 config 수정으로 확정."]
    return "\n".join(L) + "\n"
