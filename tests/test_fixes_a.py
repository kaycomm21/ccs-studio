import io
import json

import pytest

from radar import __main__ as cli, ai, bids, blog, collect, config, llm, metrics as M
from radar.db import connect


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_age_days_zero_not_falsy():
    sc = M.rework_score({"title": "속보 이슈", "category_id": "25", "age_days": 0, "multiple": 5})
    assert sc["parts"]["life"] == 7.0
    sc_old = M.rework_score({"title": "속보 이슈", "category_id": "25", "age_days": 5, "multiple": 5})
    assert sc_old["parts"]["life"] == 3.0


def test_surge_rank_log1p_dampens_explosion():
    # 5000x 폭발이 50x 고조회수를 무제한으로 압도하지 않음
    r_high_views = M.surge_rank(50, 1_000_000)
    r_extreme = M.surge_rank(5000, 10_000)
    assert r_high_views > r_extreme


def test_brave_buzz_preserves_gemini_model_and_fit(tmp_env, monkeypatch):
    con = connect(config.DB_PATH)
    con.execute("INSERT INTO ai_teardown VALUES ('v1','gemini-2.5-flash','2026-11-20',?)", (json.dumps({"fit": 16, "group": "히스토리X", "angle": "각도"}),))
    con.commit()
    monkeypatch.setenv("BRAVE_API_KEY", "fake")
    monkeypatch.setattr(ai, "_get", lambda url, headers, timeout=30: {"web": {"results": [{}] * 11}})
    ai.brave_buzz(con, "2026-11-20", [("v1", "검색어")])
    model, raw = con.execute("SELECT model, json FROM ai_teardown WHERE video_id='v1'").fetchone()
    d = json.loads(raw)
    assert model == "gemini-2.5-flash"
    assert d["fit"] == 16 and d["buzz_24h"] == 11


def test_gemini_fit_runs_after_brave_only_row(tmp_env, monkeypatch):
    llm.reset_circuit()
    con = connect(config.DB_PATH)
    con.execute("INSERT INTO ai_teardown VALUES ('v2','brave','2026-11-20',?)", (json.dumps({"buzz_24h": 15}),))
    con.commit()
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(llm, "gemini_json", lambda *a, **k: {"group": "경제적자유구역", "fit": 18, "angle": "a", "reason": "r"})
    n = ai.gemini_fit(con, "2026-11-20", [{"video_id": "v2", "title": "금리"}])
    assert n == 1
    model, raw = con.execute("SELECT model, json FROM ai_teardown WHERE video_id='v2'").fetchone()
    d = json.loads(raw)
    assert model == "gemini-2.5-flash" and d["fit"] == 18 and d["buzz_24h"] == 15


def test_blog_path_traversal_and_href_guard(tmp_env):
    body = '<!-- radar-blog -->\n```json\n{"action":"blog","package":"../../etc/passwd"}\n```'
    with pytest.raises(ValueError, match="허용되지 않은 패키지 경로"):
        blog.parse_issue(body)
    h, _ = blog.youtube_block("https://youtu.be/abcdefghijk", "javascript:alert(1)")
    assert "javascript:" not in h


def test_bids_result_code_check_and_goryeong_boundary(monkeypatch):
    from datetime import date

    def bad_resp(url, timeout=30):
        return _Resp(json.dumps({"response": {"header": {"resultCode": "99", "resultMsg": "ERR"}, "body": {"items": [{"bidNtceNo": "X"}]}}}).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", bad_resp)
    assert bids.fetch("k", days=1, rows=10, max_pages=1) == []

    it = {"bidNtceNo": "1", "bidNtceNm": "복지 행사", "ntceInsttNm": "고령자복지관", "asignBdgtAmt": "100000000", "cntrctCnclsMthdNm": "협상에 의한 계약"}
    assert bids.score(it, date(2026, 11, 20), {})["parts"]["region"] == 0
    it["ntceInsttNm"] = "경상북도 고령군"
    assert bids.score(it, date(2026, 11, 20), {})["parts"]["region"] == 25
    assert "5일" in bids.FORMULA_TEXT


def test_detect_short_extended_keywords():
    assert collect.detect_short(120, "오늘의 #reels 꿀팁", []) is True
    assert collect.detect_short(150, "쇼츠 요약", []) is True
    assert collect.detect_short(150, "3분 요약", []) is False


def test_assign_group_blocks_old_school_mismatch():
    assert collect.assign_group("Old school car repair in #usa") is None
    assert collect.assign_group("90년대 추억 시티팝 플레이리스트") in ("레트로TV", "음악플레이리스트")


def test_enrich_handles_empty_ids(tmp_env):
    config.WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (config.WEB_DATA_DIR / "queue.json").write_text(json.dumps({"top3": [], "pending": []}), encoding="utf-8")
    (config.WEB_DATA_DIR / "surging.json").write_text(json.dumps({"items": []}), encoding="utf-8")
    assert cli.main(["enrich", "--date", "2026-11-20", "--no-export"]) == 0


def test_collect_recent_videos_flushes_on_exception(con, monkeypatch):
    con.execute("INSERT INTO channels(channel_id, title, source, added_at, active, uploads_playlist) VALUES ('UC1','C','seed','2026-11-01',1,'UU1')")
    con.commit()

    class _YT:
        class _Q:
            def used_today(self): return 1
        quota = _Q()
        def playlist_items_many(self, pls, limit):
            return [[{"contentDetails": {"videoId": "v_keep"}}]]
        def videos_many(self, batches):
            return [{"id": "v_keep", "snippet": {"channelId": "UC1", "title": "t", "publishedAt": "2026-11-20T00:00:00Z"}, "statistics": {"viewCount": "100"}, "contentDetails": {"duration": "PT5M"}}]

    stats = {"videos_updated": 0, "channels_videos_fetched": 0}
    collect.collect_recent_videos(con, _YT(), "2026-11-20", stats)
    assert stats["videos_updated"] == 1
    assert con.execute("SELECT COUNT(*) FROM videos WHERE video_id='v_keep'").fetchone()[0] == 1


def test_scoring_yaml_loaded():
    sc = config.load_scoring()
    assert sc["quota"]["budget"] == 8000
    assert sc["calibration"]["min_pos"] == 20
    assert "JTBC" in sc["news_filter"]["channel_patterns"]


def test_parse_issue_json_single_and_array():
    assert config.parse_issue_json('```json\n{"action":"queue","id":"a"}\n```') == {"action": "queue", "id": "a"}
    arr = config.parse_issue_json('```json\n[{"action":"queue","id":"a"},{"action":"queue","id":"b"}]\n```')
    assert isinstance(arr, list) and len(arr) == 2
