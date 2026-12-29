import json

from radar import __main__ as cli, autopkg, calibrate, config, export, metrics as M
from radar.db import connect
from radar.services.report_svc import compute_weekly_performance


def test_verdict_from_issue_batch_array(tmp_env, monkeypatch):
    body = (
        '<!-- radar-verdict -->\n```json\n'
        '[{"action":"queue","id":"vidA","title":"A","channel":"C1","group":"히스토리X","recipe":"R2"},'
        '{"action":"queue","id":"vidB","title":"B","channel":"C2","group":"부자아이","recipe":"R5"}]\n```\n'
        '메모: 일괄 테스트'
    )
    monkeypatch.setenv("ISSUE_BODY", body)
    assert cli.main(["verdict-from-issue", "--number", "99"]) == 0
    v = json.loads((config.EXPORTS_DIR / "verdicts.json").read_text(encoding="utf-8"))
    assert v["vidA"]["action"] == "queue" and v["vidB"]["action"] == "queue"
    assert v["vidA"]["issue"] == "99"
    pq = json.loads((config.EXPORTS_DIR / "production_queue.json").read_text(encoding="utf-8"))
    assert {x["id"] for x in pq} == {"vidA", "vidB"}


def test_verdict_from_issue_malformed_json_returns_3(tmp_env, monkeypatch):
    monkeypatch.setenv("ISSUE_BODY", "<!-- radar-verdict -->\n```json\n{broken\n```")
    assert cli.main(["verdict-from-issue", "--number", "100"]) == 3


def test_autopackage_ab_sets_and_status_transition(tmp_env, monkeypatch):
    cli.main(["demo", "--days", "1", "--date", "2026-11-20"])
    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pq_path = config.EXPORTS_DIR / "production_queue.json"
    pq_path.write_text(json.dumps([{"id": "vid_ab", "title": "원본", "channel": "C", "group": "경제적자유구역", "recipe": "R2", "status": "대기"}]), encoding="utf-8")
    mock_pkg = {
        "titles": ["제목1", "제목2", "제목3"],
        "thumbnail_texts": ["썸네일1", "썸네일2", "썸네일3"],
        "hooks": ["훅1"],
        "ab_sets": [
            {"strategy": "호기심/반전", "title": "A1", "thumb_text": "T1"},
            {"strategy": "숫자/이득", "title": "A2", "thumb_text": "T2"},
            {"strategy": "문제/경고", "title": "A3", "thumb_text": "T3"},
        ],
        "sections": [{"name": "후킹", "broll": ["도시"], "narration": "가" * 500}],
        "tags": ["t"], "fact_checks": ["체크1"], "shorts": [{"title": "S", "text": "x"}], "disclaimer": "",
    }
    monkeypatch.setattr(autopkg, "ai_json", lambda *a, **k: dict(mock_pkg))
    assert cli.main(["autopackage"]) == 0
    pq_after = json.loads(pq_path.read_text(encoding="utf-8"))
    assert pq_after[0]["status"] == "패키지완료"
    con = connect(config.DB_PATH)
    export.build(con, "2026-11-20", last_run={"mode": "live"})
    pkgs = json.loads((config.WEB_DATA_DIR / "packages.json").read_text(encoding="utf-8"))
    item = next(p for p in pkgs["items"] if p["source_id"] == "vid_ab")
    assert len(item["ab_sets"]) == 3
    assert "\\" not in item["dir"]
    detail = json.loads((config.WEB_DATA_DIR / item["detail_file"]).read_text(encoding="utf-8"))
    assert "script" in detail and "factcheck" in detail and len(detail["ab_sets"]) == 3


def test_rework_score_norm_small_bonus_and_low_fit():
    s_no_ai = M.rework_score({"title": "로마 역사", "multiple": 10, "rpm_hi": 6000, "duration_s": 900, "category_id": "27", "group": "히스토리X"}, small_bonus=True)
    assert s_no_ai["parts"]["small_bonus"] == 5.0
    assert s_no_ai["max"] == 80
    assert s_no_ai["norm"] == round(s_no_ai["total"] / 80 * 100, 1)
    assert s_no_ai["low_fit"] is False

    s_low = M.rework_score({"title": "로마 역사", "multiple": 10, "rpm_hi": 6000, "duration_s": 900, "category_id": "27"}, ai_fit=4)
    assert s_low["low_fit"] is True
    assert any("AI 적합도 낮음" in r for r in s_low["reasons"])


def test_calibrate_learn_weights_inactive_and_active(tmp_env):
    con = connect(config.DB_PATH)
    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    # 표본 미달
    (config.EXPORTS_DIR / "verdicts.json").write_text(json.dumps({"v1": {"action": "queue"}}), encoding="utf-8")
    lw_small = calibrate.learn_weights(con, "2026-11-20")
    assert lw_small["active"] is False and lw_small["pos"] == 1 and lw_small["min_samples"] == 20

    # 표본 충족 (양성 22 / 음성 22)
    verdicts = {}
    cards = {}
    for i in range(22):
        pv, nv = f"p{i}", f"n{i}"
        con.execute("INSERT INTO videos VALUES (?,'UC1','t','2026-11-10T00:00:00Z',600,0,'27','[]',NULL,'ko',20000,10,1,'2026-11-20')", (pv,))
        con.execute("INSERT INTO videos VALUES (?,'UC1','t','2026-11-10T00:00:00Z',120,1,'24','[]',NULL,'ko',20000,10,1,'2026-11-20')", (nv,))
        verdicts[pv] = {"action": "queue", "date": "2026-11-18"}
        if i < 15:
            verdicts[nv] = {"action": "drop", "date": "2026-11-18"}
        else:
            cards[nv] = "2026-11-01"  # 7일 경과 미판정 → 음성 집계
    con.commit()
    (config.EXPORTS_DIR / "verdicts.json").write_text(json.dumps(verdicts), encoding="utf-8")
    (config.DB_PATH.parent / "cards_state.json").write_text(json.dumps(cards), encoding="utf-8")
    lw = calibrate.learn_weights(con, "2026-11-20")
    assert lw["active"] is True and lw["pos"] == 22 and lw["neg"] == 22
    assert 0.85 <= lw["by_category"]["27"] <= 1.15
    assert 0.85 <= lw["by_format"]["long"] <= 1.15


def test_weekly_performance_and_channel_benchmarks(tmp_env):
    cli.main(["demo", "--days", "5", "--date", "2026-11-20"])
    con = connect(config.DB_PATH)
    perf = compute_weekly_performance(con, "2026-11-20")
    assert "verdicts_total" in perf and "conversion_rate" in perf and "drop_candidates" in perf
    s = json.loads((config.WEB_DATA_DIR / "summary.json").read_text(encoding="utf-8"))
    assert "weekly_report" in s and "calibration" in s and "channel_benchmarks" in s
    assert s["repo"] == config.REPO
    assert s["channel_benchmarks"]
    sample_b = next(iter(s["channel_benchmarks"].values()))
    assert "optimal_dur_s" in sample_b and "upload_interval_days" in sample_b and "short_ratio" in sample_b


def test_export_preserves_mode_and_no_export_flag(tmp_env):
    assert cli.main(["daily", "--fixture", "--date", "2026-11-20", "--no-export"]) == 0
    assert not (config.WEB_DATA_DIR / "summary.json").exists()
    assert cli.main(["export", "--date", "2026-11-20", "--mode", "live"]) == 0
    s = json.loads((config.WEB_DATA_DIR / "summary.json").read_text(encoding="utf-8"))
    assert s["mode"] == "live"
    assert cli.main(["export", "--date", "2026-11-20"]) == 0
    s2 = json.loads((config.WEB_DATA_DIR / "summary.json").read_text(encoding="utf-8"))
    assert s2["mode"] == "live"
