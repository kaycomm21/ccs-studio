"""판정 기록 서비스 (단건 dict + 일괄 바구니 배열 list 지원)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from .. import config

VALID = {"queue": "생산큐", "hold": "보류", "drop": "폐기", "exclude_channel": "채널제외"}


def _record_one(d: dict, issue: str | None, note: str | None) -> int:
    action = str(d.get("action") or "")
    vid = str(d.get("id") or "")
    if action not in VALID or not vid:
        print("action 은 queue/hold/drop/exclude_channel 중 하나이며 id 가 필요합니다", file=sys.stderr)
        return 2
    p = config.EXPORTS_DIR / "verdicts.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    data[vid] = {
        "action": action, "label": VALID[action], "date": date.today().isoformat(),
        "issue": issue, "title": d.get("title"), "channel": d.get("channel"), "note": note,
    }
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if action == "queue":
        q = config.EXPORTS_DIR / "production_queue.json"
        items = json.loads(q.read_text(encoding="utf-8")) if q.exists() else []
        if not any(str(x.get("id")) == vid for x in items):
            items.append({
                "id": vid, "title": d.get("title"), "channel": d.get("channel"),
                "group": d.get("group"), "recipe": d.get("recipe"),
                "date": date.today().isoformat(), "issue": issue, "status": "대기",
                "payload": d.get("payload", d),
            })
        q.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{VALID[action]} 기록: {vid}")
    return 0


def cmd_verdict(a) -> int:
    return _record_one(
        {
            "id": a.id, "action": a.action, "title": a.title,
            "channel": a.channel, "group": a.group, "recipe": a.recipe,
            "payload": getattr(a, "payload", None),
        },
        issue=a.issue,
        note=a.note,
    )


def cmd_verdict_from_issue(a) -> int:
    """단건 JSON 객체 또는 바구니 일괄 배열 JSON 을 파싱해 판정 기록."""
    body = os.environ.get("ISSUE_BODY", "")
    if "radar-verdict" not in body:
        print("판정 양식이 아님 — 건너뜀")
        return 3
    try:
        parsed = config.parse_issue_json(body)
    except Exception as e:  # noqa: BLE001
        print(f"판정 JSON 파싱 오류: {e}")
        return 3
    if not parsed:
        print("판정 양식이 아님 — 건너뜀")
        return 3
    note = None
    idx = body.find("메모:")
    if idx >= 0:
        note = body[idx + 3:].strip()[:500] or None
    items = parsed if isinstance(parsed, list) else [parsed]
    ok_count = 0
    for item in items:
        if not isinstance(item, dict) or not item.get("id") or not item.get("action"):
            continue
        if _record_one(item, issue=str(a.number), note=item.get("note") or note) == 0:
            ok_count += 1
    if ok_count == 0:
        print("유효한 판정 항목 없음")
        return 3
    return 0
