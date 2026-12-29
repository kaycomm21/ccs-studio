"""판정 큐(100점 정규화 + AI 부적합 강등) + 생산 패키지(source_id 매칭·POSIX·미리보기·A/B 3세트)."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from .. import config
from .scoring import load_json, vcard, write_json


def _derive_ab_sets(meta: dict, titles_md: str) -> list[dict]:
    """meta.json 의 ab_sets 우선, 없으면 titles.md 에서 3세트 파생 (신규 #2)."""
    raw = meta.get("ab_sets")
    if isinstance(raw, list) and raw:
        out = []
        for i, it in enumerate(raw[:3]):
            if isinstance(it, dict) and it.get("title"):
                out.append({
                    "strategy": str(it.get("strategy") or f"전략 {i + 1}"),
                    "title": str(it.get("title")),
                    "thumb_text": str(it.get("thumb_text") or ""),
                })
        if out:
            return out

    titles: list[str] = []
    if meta.get("title"):
        titles.append(str(meta["title"]))
    for x in (meta.get("title_alternatives") or []):
        if x and str(x) not in titles:
            titles.append(str(x))
    thumbs: list[str] = []
    if titles_md:
        in_title = False
        in_thumb = False
        for line in titles_md.splitlines():
            ls = line.strip()
            if ls.startswith("## "):
                in_title = "제목" in ls and "A/B" not in ls
                in_thumb = "썸네일" in ls
                continue
            if in_title and re.match(r"^\d+\.\s+", ls):
                cand = re.sub(r"^\d+\.\s+", "", ls).strip()
                if cand and cand not in titles:
                    titles.append(cand)
            elif in_thumb and ls.startswith("- "):
                thumbs.append(ls[2:].strip())
    strategies = ["호기심/반전", "숫자/이득", "문제/경고"]
    out = []
    for i, st in enumerate(strategies):
        if i >= len(titles) and not titles:
            break
        out.append({
            "strategy": st,
            "title": titles[i] if i < len(titles) else titles[0],
            "thumb_text": thumbs[i] if i < len(thumbs) else (thumbs[0] if thumbs else ""),
        })
    return out


def _safe_rel_posix(d: Path) -> str:
    if d.is_relative_to(config.ROOT):
        return d.relative_to(config.ROOT).as_posix()
    return d.as_posix()


def build_queue_and_packages(
    today: str,
    vids: list[dict],
    vmap: dict[str, dict],
    chans: dict[str, dict],
    gbench: dict[str, dict],
    out_dir: Path,
    exports_dir: Path,
):
    t = date.fromisoformat(today)
    sc_cfg = config.SCORING["scoring"]
    verdicts = load_json(exports_dir / "verdicts.json", {})
    cards_state_path = Path(config.DB_PATH).parent / "cards_state.json"
    cards_state = load_json(cards_state_path, {})

    cand = [
        v for v in vids
        if v["labels"] and not v["score"]["excluded"] and v["video_id"] not in verdicts
        and v["age_days"] is not None and v["age_days"] <= 30
    ]
    # 100점 정규화(norm) 정렬 + AI 부적합(low_fit) 후순위 강등 (A-09, B-3)
    cand.sort(key=lambda v: (not bool(v["score"].get("low_fit")), v["score"]["norm"], v["multiple"] or 0), reverse=True)

    pending, archived = [], []
    per_channel: dict[str, int] = defaultdict(int)
    per_cap = int(sc_cfg["queue_per_channel_cap"])
    for v in cand:
        first = cards_state.get(v["video_id"])
        if first:
            try:
                if (t - date.fromisoformat(str(first))).days >= config.CARD_ARCHIVE_DAYS:
                    archived.append(v["video_id"])
                    continue
            except ValueError:
                pass
        if per_channel[v["channel_id"]] >= per_cap:
            continue
        per_channel[v["channel_id"]] += 1
        pending.append(v)

    top3, used_groups = [], set()
    healthy = [v for v in pending if not v["score"].get("low_fit")]
    pool_top = healthy if healthy else pending
    for v in pool_top:
        if v["group"] not in used_groups:
            top3.append(v)
            used_groups.add(v["group"])
        if len(top3) == 3:
            break
    for v in pool_top:
        if len(top3) == 3:
            break
        if v not in top3:
            top3.append(v)
    rest = [v for v in pending if v not in top3][:int(sc_cfg["queue_rest_cap"])]
    for v in top3 + rest:
        cards_state.setdefault(v["video_id"], today)
    archived_cards = [vcard(vmap[i], chans, gbench, cards_state, today) for i in archived if i in vmap][:int(sc_cfg["queue_archived_cap"])]
    keep_cards = {}
    for k, d in cards_state.items():
        try:
            if (t - date.fromisoformat(str(d))).days <= config.CARD_STATE_KEEP_DAYS:
                keep_cards[k] = d
        except ValueError:
            continue
    write_json(cards_state_path, keep_cards)

    write_json(
        out_dir / "queue.json",
        {
            "date": today,
            "top3": [vcard(v, chans, gbench, cards_state, today) for v in top3],
            "pending": [vcard(v, chans, gbench, cards_state, today) for v in rest],
            "archived": archived_cards,
            "decided": len(verdicts),
            "card_age": {v["video_id"]: cards_state.get(v["video_id"]) for v in top3 + rest},
            "bench": gbench,
        },
    )

    # ---------------- 패키지 보드 + 인라인 미리보기 JSON (A-12, B-1, 신규 #2)
    pk = []
    detail_dir = out_dir / "packages_detail"
    matched_source_ids: set[str] = set()
    meta_paths = sorted(Path(exports_dir).glob("*/ⓒ_패키지_*/meta.json")) + sorted(Path(exports_dir).glob("packages/*/meta.json"))
    for meta_p in meta_paths:
        m = load_json(meta_p, {})
        d = meta_p.parent
        sb = load_json(d / "storyboard.json", {})
        src = load_json(d / "source.json", {})
        source_id = str((src.get("queue_item") or {}).get("id") or "") if isinstance(src, dict) else ""
        if source_id:
            matched_source_ids.add(source_id)
        titles_md = (d / "titles.md").read_text(encoding="utf-8", errors="ignore") if (d / "titles.md").exists() else ""
        script_md = (d / "script.md").read_text(encoding="utf-8", errors="ignore") if (d / "script.md").exists() else ""
        factcheck_md = (d / "factcheck.md").read_text(encoding="utf-8", errors="ignore") if (d / "factcheck.md").exists() else ""
        shorts_md = (d / "shorts.md").read_text(encoding="utf-8", errors="ignore") if (d / "shorts.md").exists() else ""
        brief_md = (d / "brief.md").read_text(encoding="utf-8", errors="ignore") if (d / "brief.md").exists() else ""
        ab_sets = _derive_ab_sets(m, titles_md)
        safe_id = re.sub(r"[^\w-]", "_", d.name)[:60]
        detail_rel = f"packages_detail/{safe_id}.json"
        write_json(
            detail_dir / f"{safe_id}.json",
            {
                "dir": _safe_rel_posix(d),
                "source_id": source_id or None,
                "title": m.get("title"),
                "ab_sets": ab_sets,
                "script": script_md,
                "titles": titles_md,
                "factcheck": factcheck_md,
                "shorts": shorts_md,
                "brief": brief_md,
                "storyboard": sb,
                "meta": m,
            },
        )
        pk.append({
            "dir": _safe_rel_posix(d),
            "source_id": source_id or None,
            "detail_file": detail_rel,
            "title": m.get("title"),
            "channel": sb.get("channel") or (src.get("queue_item") or {}).get("group"),
            "secs": sb.get("est_total_s"),
            "shots": len(sb.get("shots", [])),
            "has_shorts": (d / "shorts.md").exists(),
            "auto": "packages" in d.parts,
            "date": d.parts[-2] if "packages" not in d.parts else d.name[:10],
            "ab_sets": ab_sets,
            "status": "패키지완료",
        })

    props = []
    for sp in sorted(Path(exports_dir).glob("proposals/*/source.json")):
        it = load_json(sp, {})
        props.append({
            "dir": _safe_rel_posix(sp.parent),
            "name": it.get("name"), "org": it.get("org"), "close": it.get("close"), "budget": it.get("budget"),
        })
    kids = [
        {"dir": _safe_rel_posix(mp.parent), **load_json(mp, {})}
        for mp in sorted(Path(exports_dir).glob("kids/*/meta.json"))
    ]
    raw_queue = load_json(Path(exports_dir) / "production_queue.json", [])
    norm_queue = []
    for q in raw_queue:
        if not isinstance(q, dict):
            continue
        qid = str(q.get("id") or "")
        st = q.get("status") or "대기"
        if st == "대기" and qid in matched_source_ids:
            st = "패키지완료"
        norm_queue.append({**q, "status": st})

    write_json(out_dir / "packages.json", {"date": today, "items": pk, "proposals": props, "kids": kids, "queue": norm_queue})
    return top3, rest, verdicts, cards_state
