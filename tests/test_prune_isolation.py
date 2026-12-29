import json

from radar import collect, config, export, trends
from radar.db import connect


def test_prune_removes_orphans_and_vacuums(tmp_env):
    con = connect(config.DB_PATH)
    con.execute("INSERT INTO videos(video_id, channel_id, title, published_at, duration_s, is_short, category_id, tags, thumb, lang, views, likes, comments, stats_at) VALUES ('keep1','UC1','유지','2026-11-20T00:00:00Z',600,0,'27','[]',NULL,'ko',50000,100,10,'2026-11-20')")
    con.execute("INSERT INTO video_daily VALUES ('orphan1','2026-11-20',100,1,0)")
    con.execute("INSERT INTO video_daily VALUES ('keep1','2026-11-01',100,1,0)")
    con.execute("INSERT INTO video_daily VALUES ('keep1','2026-11-20',200,2,0)")
    con.execute("INSERT INTO ai_teardown VALUES ('orphan1','gemini-2.5-flash','2026-11-20','{}')")
    con.execute("INSERT INTO ai_teardown VALUES ('keep1','gemini-2.5-flash','2026-11-20','{}')")
    con.commit()

    res = collect.prune(con, "2026-11-20", vacuum=True)
    assert res["orphan_video_daily"] == 1
    assert res["orphan_ai_teardown"] == 1
    assert res["video_daily"] == 1
    assert res["vacuumed"] is True
    assert con.execute("SELECT COUNT(*) FROM video_daily").fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM ai_teardown").fetchone()[0] == 1


def test_foreign_charts_isolated_from_domestic_and_trends(tmp_env):
    con = connect(config.DB_PATH)
    con.execute("INSERT INTO channels(channel_id, title, source, added_at, active, country) VALUES ('UCkr','한국채널','seed','2026-11-01',1,'KR')")
    con.execute("INSERT INTO channels(channel_id, title, source, added_at, active, country) VALUES ('UCtp','Artist - Topic','chart','2026-11-01',1,'KR')")
    con.execute("INSERT INTO channels(channel_id, title, source, added_at, active, country) VALUES ('UCus','US Channel','chart','2026-11-01',1,'US')")
    for i in range(4):
        con.execute(f"INSERT INTO videos VALUES ('kr{i}','UCkr','국내키워드 테스트 {i}','2026-11-19T00:00:00Z',600,0,'27','[]',NULL,'ko',20000,100,10,'2026-11-20')")
        con.execute(f"INSERT INTO chart_daily VALUES ('2026-11-20','0','long',{i+1},'kr{i}')")
        con.execute(f"INSERT INTO videos VALUES ('us{i}','UCus','foreignbuzz topic {i}','2026-11-19T00:00:00Z',600,0,'28','[]',NULL,'other',90000,100,10,'2026-11-20')")
        con.execute(f"INSERT INTO chart_daily VALUES ('2026-11-20','US:0','long',{i+1},'us{i}')")
        con.execute(f"INSERT INTO chart_daily VALUES ('2026-11-20','US:0','short',{i+1},'us{i}')")
    con.execute("INSERT INTO videos VALUES ('tp1','UCtp','음원 트랙','2026-11-19T00:00:00Z',200,0,'10','[]',NULL,'ko',80000,100,10,'2026-11-20')")
    con.execute("INSERT INTO chart_daily VALUES ('2026-11-20','0','long',9,'tp1')")
    con.commit()

    tr = trends.compute(con, "2026-11-20")
    kws = {x["kw"] for x in tr["frequent"]}
    assert "국내키워드" in kws
    assert "foreignbuzz" not in kws

    export.build(con, "2026-11-20", last_run={"mode": "live"})
    home = json.loads((config.WEB_DATA_DIR / "home.json").read_text(encoding="utf-8"))
    assert all(x["c"] != "UCtp" for x in home["chart_long"])
    assert all(x["id"].startswith("kr") for x in home["chart_long"])
    assert all(not x["id"].startswith("us") for x in home["chart_short"])
    charts = json.loads((config.WEB_DATA_DIR / "charts.json").read_text(encoding="utf-8"))
    assert all(":" not in k for k in charts["charts"])
    overseas = json.loads((config.WEB_DATA_DIR / "overseas.json").read_text(encoding="utf-8"))
    assert "US:0" in overseas["charts"]
    rankings = json.loads((config.WEB_DATA_DIR / "rankings.json").read_text(encoding="utf-8"))
    assert all(r["id"] != "UCtp" for r in rankings["items"])
