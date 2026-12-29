import json

import pytest

from radar import config, kids

MOCK_KIDS = {
    "title": "동전 친구의 여행",
    "one_line": "기다리면 더 크게 자라요",
    "scenes": [{"no": i, "text": f"장면 {i}", "illustration": f"그림 {i}"} for i in range(1, 13)],
    "worksheet": [{"q": "저금통에 색칠해요", "type": "색칠", "answer": "자유"}],
    "parent_guide": ["기다림 놀이를 해요"],
    "shorts": [{"title": "동전 쇼츠", "text": "아기 저금통 이야기"}],
    "keywords": ["저축", "경제교육"],
}


def test_kids_generates_bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(kids, "ai_json", lambda *a, **k: dict(MOCK_KIDS))
    body = '<!-- radar-kids -->\n```json\n{"action":"kids","concept":"저축","age":"3-5"}\n```'
    d = kids.run(body, "12", out_root=tmp_path)
    for fn in ("picturebook.md", "worksheet.html", "answers_and_guide.md", "shorts.md", "meta.json"):
        assert (d / fn).exists(), fn
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert meta["age"] == "3-5" and meta["issue"] == "12"
    assert "장면 12" in (d / "picturebook.md").read_text(encoding="utf-8")


def test_kids_rejects_invalid_age_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(kids, "ai_json", lambda *a, **k: dict(MOCK_KIDS))
    body = '<!-- radar-kids -->\n```json\n{"action":"kids","concept":"test","age":"../../etc"}\n```'
    with pytest.raises(ValueError, match="연령대"):
        kids.run(body, "1", out_root=tmp_path)


def test_kids_escapes_html_and_bad_json(tmp_path, monkeypatch):
    bad = dict(MOCK_KIDS)
    bad["title"] = "<script>alert(1)</script>"
    monkeypatch.setattr(kids, "ai_json", lambda *a, **k: bad)
    body = '<!-- radar-kids -->\n```json\n{"action":"kids","concept":"용돈","age":"6-7"}\n```'
    d = kids.run(body, "2", out_root=tmp_path)
    ws = (d / "worksheet.html").read_text(encoding="utf-8")
    assert "<script>" not in ws and "&lt;script&gt;" in ws
    with pytest.raises(ValueError):
        kids.run('```json\n{bad}\n```', "3", out_root=tmp_path)


def test_kids_blocks_escape_concept(tmp_path, monkeypatch):
    monkeypatch.setattr(kids, "ai_json", lambda *a, **k: dict(MOCK_KIDS))
    body = '<!-- radar-kids -->\n```json\n{"action":"kids","concept":"../../outside","age":"8-10"}\n```'
    d = kids.run(body, "4", out_root=tmp_path)
    assert d.resolve().is_relative_to(tmp_path.resolve())
