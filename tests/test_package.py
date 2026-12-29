import json

from radar import config, package
from radar.db import connect


def test_build_briefs_handles_none_fields(tmp_env):
    con = connect(config.DB_PATH)
    con.execute("INSERT INTO channels(channel_id, title, source, added_at, active) VALUES ('UC1', '테스트', 'seed', '2026-11-01', 1)")
    con.execute(
        """INSERT INTO videos(video_id, channel_id, title, published_at, duration_s, is_short, category_id, tags, thumb, lang,
                              views, likes, comments, stats_at)
           VALUES ('vnone1', 'UC1', 'NULL 테스트 영상', '2026-11-03T00:00:00Z', NULL, 0, '27', '[]', NULL, 'ko', NULL, NULL, NULL, '2026-11-04')"""
    )
    con.commit()
    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.EXPORTS_DIR / "production_queue.json").write_text(
        json.dumps([{"id": "vnone1", "title": "NULL 테스트 영상", "group": "경제적자유구역", "recipe": "R2", "issue": "10", "status": "대기"}]),
        encoding="utf-8",
    )
    out = package.build_briefs(con, config.EXPORTS_DIR / "2026-11-04", "2026-11-04")
    assert len(out) == 1
    txt = out[0].read_text(encoding="utf-8")
    assert "비공개" in txt and "0분" in txt
    # 중복 생성 방지
    out2 = package.build_briefs(con, config.EXPORTS_DIR / "2026-11-05", "2026-11-05")
    assert out2 == []


def test_slug_empty_safe():
    assert package.slug("!!!", 10) == "item"
