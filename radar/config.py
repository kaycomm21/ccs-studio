"""경로·상수·중앙 설정 로더·공용 파서 (표준 라이브러리 전용)."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("RADAR_DATA_DIR", ROOT / "data"))
DB_PATH = Path(os.environ.get("RADAR_DB", DATA_DIR / "radar.db"))
WEB_DATA_DIR = Path(os.environ.get("RADAR_WEB_DATA", ROOT / "web" / "public" / "data"))
EXPORTS_DIR = Path(os.environ.get("RADAR_EXPORTS", ROOT / "exports"))
SEED_PATH = ROOT / "seed" / "refs_channels_verified_20261017.json"
RPM_PATH = ROOT / "config" / "rpm_kr.yaml"
SCORING_PATH = ROOT / "config" / "scoring.yaml"
BIBLES_PATH = ROOT / "config" / "channel_bibles.yaml"

RECIPES: dict[str, str] = {
    "R1": "포맷 이식",
    "R2": "주제 이식",
    "R3": "각도 반전",
    "R4": "시리즈화",
    "R5": "롱폼↔쇼츠",
    "R6": "해외→한국",
}

RECIPE_DESCS: dict[str, str] = {
    "R1": "포맷 이식: 원본의 제목·전개 공식을 다른 주제에",
    "R2": "주제 이식: 같은 주제를 내 채널 포맷으로",
    "R3": "각도 반전: 반론·심화·후속",
    "R4": "시리즈화",
    "R5": "롱폼↔쇼츠",
    "R6": "해외→한국 로컬라이즈",
}

# 국내 인기 차트 카테고리 ("0" = 전체)
CHART_CATEGORIES = {
    "0": "전체", "1": "영화/애니", "2": "자동차", "10": "음악", "15": "반려동물",
    "17": "스포츠", "20": "게임", "22": "인물/블로그", "23": "코미디",
    "24": "엔터테인먼트", "25": "뉴스/정치", "26": "노하우/스타일", "27": "교육",
    "28": "과학기술", "19": "여행",
}
CATEGORY_NAMES = {**CHART_CATEGORIES, "29": "비영리"}
REGION = "KR"
FOREIGN_CHARTS = [
    ("US", "0", "🇺🇸 미국 전체"),
    ("US", "27", "🇺🇸 미국 교육"),
    ("US", "28", "🇺🇸 미국 과학기술"),
    ("US", "22", "🇺🇸 미국 인물/블로그"),
    ("JP", "0", "🇯🇵 일본 전체"),
    ("GB", "0", "🇬🇧 영국 전체"),
]

_DEFAULT_SCORING: dict[str, Any] = {
    "repo": "kaycomm21/ccs-studio",
    "quota": {
        "budget": 8000, "search_daily_cap": 20, "universe_cap": 2000, "chart_pages": 4,
        "recent_per_channel": 30, "gemini_daily_cap": 60, "brave_daily_cap": 30, "brave_monthly_cap": 950,
    },
    "retention": {
        "snapshot_days": 365, "video_snapshot_days": 14, "chart_days": 30, "stale_days": 30,
        "card_archive_days": 7, "card_state_keep_days": 60,
    },
    "scoring": {
        "long_min_s": 480, "min_views": 10000, "min_median": 1000,
        "fire_mult": 3.0, "money_mult": 2.0, "money_rpm_hi": 5000, "money_max_age_days": 30,
        "issue_views_pct": 0.95, "issue_comments_growth": 0.10,
        "burst_max": 25, "burst_log_scale": 20, "burst_rank_top10": 25, "burst_rank_top50": 20,
        "burst_rank_other": 12, "burst_v24_pct_threshold": 0.90, "burst_v24_bonus": 5,
        "money_max": 20, "money_rpm_base": 6000, "money_short_fit": 0.25, "money_mid_fit": 0.60, "money_long_fit": 1.00,
        "replicable_base": 8, "replicable_faceless_bonus": 5, "replicable_face_penalty": 6,
        "replicable_cat_penalty": 3, "replicable_max": 15,
        "life_evergreen": 10, "life_issue_fresh": 7, "life_issue_fresh_days": 2, "life_issue_stale": 3, "life_default": 6,
        "policy_max": 10, "policy_risk_penalty": 5, "policy_politics_penalty": 4,
        "small_channel_subs": 100000, "small_channel_bonus": 5, "low_fit_threshold": 5,
        "surge_multiple_cap": 100, "surge_limit": 300, "surge_max_age_days": 14,
        "queue_per_channel_cap": 2, "queue_rest_cap": 27, "queue_archived_cap": 50,
        "alert_mult": 10, "alert_max_age_days": 3, "brave_issue_buzz_min": 10, "localize_top": 12,
    },
    "shorts": {
        "hard_max_s": 60, "extended_max_s": 180,
        "keywords": ["#short", "shorts", "쇼츠", "#reels", "#tiktok", "#fyp", "#viral", "세로영상"],
    },
    "news_filter": {
        "categories": ["25"],
        "channel_patterns": ["JTBC", "YTN", "KBS", "SBS", "MBC", "MBN", "TV조선", "채널A", "연합뉴스", "TJB", "KNN", "뉴스", "NEWS"],
    },
    "calibration": {
        "min_pos": 20, "min_neg": 20, "clamp_min": 0.85, "clamp_max": 1.15,
        "target_surging": 300, "drop_rate_threshold": 0.10, "drop_min_cards": 10,
    },
    "grade_weights": {"growth": 30, "efficiency": 25, "engagement": 20, "consistency": 15, "outlier_freq": 10},
    "keywords": {
        "finance": ["금리", "주식", "부동산", "재테크", "투자", "경제", "연금", "세금", "코인", "ETF", "대출", "환율", "배당", "stock", "invest", "money"],
        "health": ["건강", "질병", "혈압", "당뇨", "다이어트", "영양", "치매", "health"],
        "reuse": ["하이라이트", "명장면", "직캠", "full ver", "풀영상", "reaction", "리액션", "반응 모음", "몰래카메라 모음", "모음집", "클립 모음"],
        "risk": ["무조건", "100%", "반드시 오른다", "폭등 확정", "완치", "사기꾼", "범죄자", "탄핵", "구속"],
        "politics": ["정치", "대통령", "국회", "여당", "야당", "판결", "검찰", "민주당", "국민의힘"],
        "face": ["브이로그", "vlog", "먹방", "인터뷰", "직접 해봤", "리뷰", "언박싱", "현장", "몰카", "챌린지"],
        "faceless": ["playlist", "플레이리스트", "bgm", "오디오북", "명언", "몰아보기", "역사", "정리", "요약", "이유", "lofi", "모음"],
        "group_rules": {
            "경제적자유구역": ["금리", "주식", "부동산", "재테크", "투자", "경제", "연금", "세금", "코인", "ETF", "대출", "환율", "배당", "stock", "invest", "money"],
            "히스토리X": ["역사", "조선", "고려", "전쟁", "제국", "왕조", "history", "empire"],
            "지혜의숲": ["인생", "지혜", "명언", "노후", "조언", "철학", "스님", "마음"],
            "음악플레이리스트": ["playlist", "플레이리스트", "lofi", "bgm", "music for"],
            "레트로TV": ["추억", "레트로", "90년대", "80년대", "city pop", "시티팝", "응답하라"],
            "국뽕두그릇": ["해외반응", "외국인 반응", "일본반응", "외국반응"],
            "부자아이": ["용돈", "경제교육", "아이 경제", "자녀 교육"],
            "웃GO": ["콩트", "코미디", "웃긴"],
            "REDPANG": ["nursery", "kids song", "동요", "유아"],
        },
    },
}


def _parse_scalar(val: str) -> Any:
    s = val.strip()
    if not s:
        return None
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    if s.startswith("[") and s.endswith("]"):
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            inner = s[1:-1].strip()
            return [_parse_scalar(x) for x in inner.split(",") if x.strip()] if inner else []
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none"):
        return None
    try:
        return int(s) if re.fullmatch(r"-?\d+", s) else float(s)
    except ValueError:
        return s


def _strip_comment(line: str) -> str:
    in_q: str | None = None
    for i, ch in enumerate(line):
        if ch in ('"', "'"):
            if in_q is None:
                in_q = ch
            elif in_q == ch and (i == 0 or line[i - 1] != "\\"):
                in_q = None
        elif ch == "#" and in_q is None:
            return line[:i]
    return line


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """외부 의존성 없이 중첩 매핑과 문자열 리스트를 읽는 제한형 YAML 파서."""
    root: dict[str, Any] = {}
    stack: list[tuple[int, Any]] = [(-1, root)]
    lines = text.splitlines()
    for raw in lines:
        cleaned = _strip_comment(raw).rstrip()
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        content = cleaned.strip()
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if content.startswith("- "):
            if isinstance(parent, list):
                parent.append(_parse_scalar(content[2:]))
            continue
        if ":" not in content:
            continue
        k_raw, v_raw = content.split(":", 1)
        key = str(_parse_scalar(k_raw.strip()))
        val_s = v_raw.strip()
        if not val_s:
            # 다음 유효 줄이 '- '면 리스트, 아니면 dict
            nxt_is_list = False
            idx = lines.index(raw) if raw in lines else -1
            if idx >= 0:
                for nxt in lines[idx + 1:]:
                    nc = _strip_comment(nxt).strip()
                    if not nc:
                        continue
                    nxt_is_list = nc.startswith("- ")
                    break
            container: Any = [] if nxt_is_list else {}
            if isinstance(parent, dict):
                parent[key] = container
            stack.append((indent, container))
        else:
            if isinstance(parent, dict):
                parent[key] = _parse_scalar(val_s)
    return root


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_scoring(path: Path = SCORING_PATH) -> dict[str, Any]:
    if not path.exists():
        return _deep_merge(_DEFAULT_SCORING, {})
    try:
        parsed = _parse_simple_yaml(path.read_text(encoding="utf-8"))
        return _deep_merge(_DEFAULT_SCORING, parsed)
    except Exception:  # noqa: BLE001 — 설정 파손 시 기본값 안전 폴백
        return _deep_merge(_DEFAULT_SCORING, {})


def load_kv_yaml(path: Path) -> dict[str, str]:
    """'"키": "값"' 형식의 단순 YAML 로더 (channel_bibles, my_projects 공용)."""
    if not path.exists():
        return {}
    return parse_kv_text(path.read_text(encoding="utf-8"))


def parse_kv_text(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r'^\s*"([^"]+)"\s*:\s*"(.+)"\s*$', line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def load_rpm(path: Path = RPM_PATH) -> dict[str, tuple[float, float]]:
    """rpm_kr.yaml / ppl_kr.yaml 의 '"키": [하한, 상한]' 줄 파서."""
    out: dict[str, tuple[float, float]] = {}
    if not path.exists():
        return out
    pat = re.compile(r'^\s*"([^"]+)"\s*:\s*\[\s*([\d.]+)\s*,\s*([\d.]+)\s*\]')
    for line in path.read_text(encoding="utf-8").splitlines():
        m = pat.match(line)
        if m:
            out[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    return out


def parse_issue_json(body: str) -> dict[str, Any] | list[Any] | None:
    """GitHub Issue 본문의 ```json ... ``` 블록(단건 dict 또는 일괄 배열 list)을 안전하게 파싱."""
    if not body:
        return None
    m = re.search(r"```json\s*(.*?)\s*```", body, re.S)
    if not m:
        return None
    raw = m.group(1).strip()
    data = json.loads(raw)
    if not isinstance(data, (dict, list)):
        raise ValueError("JSON 블록은 객체 또는 배열이어야 합니다")
    return data


def load_learned_weights(data_dir: Path | None = None) -> dict[str, Any]:
    p = Path(data_dir or DATA_DIR) / "learned_weights.json"
    if not p.exists():
        return {"active": False, "pos": 0, "neg": 0, "min_samples": 20, "by_category": {}, "by_format": {}}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"active": False, "pos": 0, "neg": 0, "min_samples": 20, "by_category": {}, "by_format": {}}
    except (OSError, json.JSONDecodeError):
        return {"active": False, "pos": 0, "neg": 0, "min_samples": 20, "by_category": {}, "by_format": {}}


SCORING = load_scoring()
REPO = os.environ.get("CCS_REPO", os.environ.get("GITHUB_REPOSITORY", str(SCORING.get("repo", "kaycomm21/ccs-studio"))))
PAGES_URL = os.environ.get("CCS_PAGES_URL", f"https://{REPO.split('/')[0]}.github.io/{REPO.split('/')[-1]}/" if "/" in REPO else "")

# 하루 쿼터 예산·수집 상한
QUOTA_BUDGET = int(os.environ.get("RADAR_QUOTA_BUDGET", str(SCORING["quota"]["budget"])))
SEARCH_DAILY_CAP = int(SCORING["quota"]["search_daily_cap"])
UNIVERSE_CAP = int(SCORING["quota"]["universe_cap"])
CHART_PAGES = int(os.environ.get("RADAR_CHART_PAGES", str(SCORING["quota"]["chart_pages"])))
RECENT_PER_CHANNEL = int(SCORING["quota"]["recent_per_channel"])

# 데이터 보존
SNAPSHOT_RETENTION_DAYS = int(os.environ.get("RADAR_SNAPSHOT_DAYS", str(SCORING["retention"]["snapshot_days"])))
VIDEO_SNAPSHOT_DAYS = int(SCORING["retention"]["video_snapshot_days"])
CHART_RETENTION_DAYS = int(SCORING["retention"]["chart_days"])
STALE_DAYS = int(SCORING["retention"]["stale_days"])
CARD_ARCHIVE_DAYS = int(SCORING["retention"]["card_archive_days"])
CARD_STATE_KEEP_DAYS = int(SCORING["retention"]["card_state_keep_days"])

# 키워드 및 그룹 규칙
FINANCE_KW: list[str] = list(SCORING["keywords"]["finance"])
HEALTH_KW: list[str] = list(SCORING["keywords"]["health"])
GROUP_RULES: dict[str, list[str]] = dict(SCORING["keywords"]["group_rules"])
NEWS_CATEGORIES: set[str] = set(str(x) for x in SCORING["news_filter"]["categories"])
NEWS_CHANNEL_RE = re.compile("|".join(re.escape(p) for p in SCORING["news_filter"]["channel_patterns"]), re.I)
