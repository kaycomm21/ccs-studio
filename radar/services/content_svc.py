"""생산 패키지·블로그·부자아이·입찰·제안서·트렌드 서비스."""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from .. import config
from ..db import connect


def cmd_package(a) -> int:
    from ..package import build_briefs

    today = a.date or date.today().isoformat()
    paths = build_briefs(connect(config.DB_PATH), config.EXPORTS_DIR / today, today)
    print(f"brief {len(paths)}건 → exports/{today}/")
    return 0


def cmd_gtrends(a) -> int:
    from ..gtrends import run

    run(config.WEB_DATA_DIR / "gtrends.json", a.date or date.today().isoformat())
    return 0


def cmd_blog(a) -> int:
    from ..blog import run
    from ..llm import NoKey

    try:
        d = run(os.environ.get("ISSUE_BODY", ""), a.number)
    except NoKey:
        print("NOKEY")
        return 5
    print(f"OUT={d.relative_to(config.ROOT).as_posix() if d.is_relative_to(config.ROOT) else d.as_posix()}")
    return 0


def cmd_kids(a) -> int:
    from ..kids import run
    from ..llm import NoKey

    try:
        d = run(os.environ.get("ISSUE_BODY", ""), a.number)
    except NoKey:
        print("NOKEY")
        return 5
    print(f"OUT={d.relative_to(config.ROOT).as_posix() if d.is_relative_to(config.ROOT) else d.as_posix()}")
    return 0


def cmd_autopackage(a) -> int:
    """생산 큐 항목 → Gemini 자동 패키지 생성 및 production_queue 상태 전이(대기 → 패키지완료)."""
    from ..autopkg import make_package
    from ..llm import NoKey

    q_path = config.EXPORTS_DIR / "production_queue.json"
    if not q_path.exists():
        print("패키지 0개 생성 (생산 큐 없음)")
        return 0
    q = json.loads(q_path.read_text(encoding="utf-8"))
    done = set()
    for p in config.EXPORTS_DIR.glob("packages/*/source.json"):
        try:
            src_id = json.loads(p.read_text(encoding="utf-8")).get("queue_item", {}).get("id")
            if src_id:
                done.add(str(src_id))
        except (OSError, json.JSONDecodeError):
            continue
    items = [x for x in q if (str(x.get("id")) == str(a.id) if a.id else str(x.get("id")) not in done)][: a.max]
    con = connect(config.DB_PATH)
    made: list[str] = []
    made_ids: set[str] = set()
    for it in items:
        v = con.execute("SELECT * FROM videos WHERE video_id=?", (it["id"],)).fetchone()
        try:
            d = make_package(it, dict(v) if v else None)
        except NoKey:
            print("NOKEY")
            return 5
        except Exception as e:  # noqa: BLE001
            print(f"실패 {it['id']}: {e}")
            continue
        rel = d.relative_to(config.ROOT).as_posix() if d.is_relative_to(config.ROOT) else d.as_posix()
        made.append(rel)
        made_ids.add(str(it["id"]))
        print(f"OUT={rel}")

    if made_ids:
        changed = False
        for row in q:
            if str(row.get("id")) in made_ids and row.get("status") != "패키지완료":
                row["status"] = "패키지완료"
                changed = True
        if changed:
            q_path.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"패키지 {len(made)}개 생성")
    return 0


def cmd_bids(a) -> int:
    from ..bids import run

    run(config.WEB_DATA_DIR / "bids.json", date.fromisoformat(a.date) if a.date else date.today())
    return 0


def cmd_proposals(a) -> int:
    from ..bids import proposal

    q_path = config.EXPORTS_DIR / "production_queue.json"
    q = json.loads(q_path.read_text(encoding="utf-8")) if q_path.exists() else []
    done = {json.loads(p.read_text(encoding="utf-8")).get("no") for p in config.EXPORTS_DIR.glob("proposals/*/source.json")}
    st = Path(config.DB_PATH).parent / "bids_state.json"
    snap = json.loads(st.read_text(encoding="utf-8")) if st.exists() else {}
    n = 0
    for it in q:
        if not str(it.get("id", "")).startswith("bid:"):
            continue
        no = str(it["id"])[4:]
        if no in done:
            continue
        item = snap.get(no) or {**(it.get("payload") or {}), "no": no, "name": it.get("title")}
        try:
            d = proposal(item)
            print(f"OUT={d}")
            n += 1
        except Exception as e:  # noqa: BLE001
            print(f"제안서 실패 {no}: {e}")
    print(f"제안서 {n}건")
    return 0
