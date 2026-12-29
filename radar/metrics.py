"""지표 계산 (순수 함수 — 단위 테스트 대상). config/scoring.yaml 단일 정본 사용."""
from __future__ import annotations

import math
from statistics import median as _median

from . import config

_SC = config.SCORING["scoring"]
_KW = config.SCORING["keywords"]

FORMULAS = {
    "outlier": "아웃라이어 배수 = 영상 조회수 ÷ 같은 채널 최근 30편 중 업로드 3일 지난 영상(같은 포맷, 5편 미만이면 전체)의 조회수 중앙값. 조회 1만 미만 영상은 터짐 판정에서 제외(잡음 방지)",
    "label_fire": "🔥 조회수 터짐 = (아웃라이어 배수 ≥ 3 그리고 조회 ≥ 1만), 또는 업로드 7일 이내 국내 인기 차트 진입",
    "label_money": "💰 수익화 터짐 = 조회 ≥ 1만 + 롱폼(8분 이상) + 고RPM(카테고리 RPM 상한 ≥ 5,000원 또는 금융·건강 키워드) + 업로드 30일 이내 + 배수 ≥ 2. 구독자 10만 미만 채널이면 '작은 채널 대박' +5 가점",
    "label_issue": "📣 이슈화 = 24시간 조회 증가가 추적 영상 상위 5% + 24시간 댓글 증가율 ≥ 10% (또는 Brave 24h 언급 10건↑)",
    "rework": "재가공 가치 점수 = 터짐 강도 25 + 수익성 20 + 내 채널 적합도 20(AI) + 재현 난이도(역) 15 + 수명 10 + 정책 안전 10 (+ 소형채널 가점 5). AI 미채점 시 80점 만점이며 큐 정렬은 100점 환산(norm)으로 정규화",
    "grade": "투명 등급 = 성장률 30 + 조회 효율 25 + 참여율 20 + 업로드 일관성 15 + 아웃라이어 빈도 10 (유니버스 내 백분위 × 배점, 없는 항목은 빼고 100점 환산). S≥85 A≥70 B≥55 C≥40 D<40",
    "forecast": "Holt 선형 지수평활(α·β 격자 탐색, 오차제곱합 최소) — 모델 예측이며 보장 아님. 일별 데이터 7일 이상일 때만 계산",
    "revenue": "예상 광고 수익(월) = 최근 30일 업로드 롱폼 조회 × 카테고리 RPM(하한~상한) ÷ 1000 + 쇼츠 조회 × 쇼츠 RPM ÷ 1000. 추정치",
    "ppl": "예상 PPL 단가(1편) = 롱폼 평균 조회 × 조회당 단가 가정치(config/ppl_kr.yaml), 최소 단가 30만~100만원. 추정치",
    "fake": "⚠️ 이상 신호 = 최근 영상 평균 조회 ÷ 구독자 < 5% 또는 30일 구독 급증 대비 조회 증가 정체",
    "surge_rank": "급상승 정렬 = ln(1 + min(배수, 100)) × log10(max(10, 조회수)) — 배수 선형 폭발 방지",
}

LONG_MIN_S = int(_SC["long_min_s"])
MIN_VIEWS = int(_SC["min_views"])
MIN_MEDIAN = int(_SC["min_median"])
SMALL_CHANNEL_SUBS = int(_SC["small_channel_subs"])
SMALL_CHANNEL_BONUS = float(_SC["small_channel_bonus"])
LOW_FIT_THRESHOLD = int(_SC["low_fit_threshold"])
SURGE_MULTIPLE_CAP = float(_SC["surge_multiple_cap"])
REUSE_KW = list(_KW["reuse"])
RISK_KW = list(_KW["risk"])
POLITICS_KW = list(_KW["politics"])
FACE_KW = list(_KW["face"])
FACELESS_KW = list(_KW["faceless"])
ISSUE_CATS = {"25", "17", "24"}
EVERGREEN_CATS = {"27", "28", "26", "10", "22"}
GRADE_WEIGHTS = dict(config.SCORING["grade_weights"])


def decision_badges(v: dict, ref_views: float | None, card_first: str | None, today: str) -> dict:
    """판정 카드용 즉시 결정 배지. 모두 추정·참고치."""
    from datetime import date as _d

    subs, views = v.get("subs"), v.get("views")
    tier = None
    if subs is not None:
        if subs < SMALL_CHANNEL_SUBS:
            tier = "small_hit" if (v.get("multiple") or 0) >= 3 else "small"
        elif subs < 500_000:
            tier = "mid"
        else:
            tier = "big"
    ratio = round(views / subs, 1) if subs and views else None
    eng = round(((v.get("likes") or 0) + (v.get("comments") or 0)) / views, 4) if views else None
    ref = ref_views or v.get("channel_median") or 20_000
    rev = [int(round(ref * v["rpm_lo"] / 1000, -3)), int(round(ref * v["rpm_hi"] / 1000, -3))] if v.get("rpm_lo") is not None else None
    issue = "issue" in (v.get("labels") or [])
    age = v.get("age_days")
    golden = max(0, 48 - age * 24) if issue and age is not None else None
    archive = None
    if card_first:
        try:
            archive = max(0, config.CARD_ARCHIVE_DAYS - (_d.fromisoformat(today) - _d.fromisoformat(card_first)).days)
        except ValueError:
            archive = None
    return {"tier": tier, "ratio": ratio, "eng": eng, "rev": rev, "ref": round(ref), "golden_h": golden, "archive_d": archive}


def median(xs) -> float | None:
    vals = [x for x in xs if x is not None]
    return float(_median(vals)) if vals else None


def outlier_multiple(views: int | None, med: float | None) -> float | None:
    if views is None or not med or med < MIN_MEDIAN:
        return None
    return views / med


def surge_rank(multiple: float | None, views: int | None, cap: float = SURGE_MULTIPLE_CAP) -> float:
    """급상승 정렬값 = log1p(min(배수, cap)) × log10(max(10, 조회수))."""
    m = max(0.0, min(float(multiple or 0.0), float(cap)))
    return math.log1p(m) * math.log10(max(10, views or 0))


def percentile_rank(values: list[float], x: float) -> float:
    vs = [v for v in values if v is not None]
    if not vs:
        return 0.5
    below = 0
    equal = 0
    for v in vs:
        if math.isclose(v, x, rel_tol=1e-7, abs_tol=1e-9):
            equal += 1
        elif v < x:
            below += 1
    return (below + 0.5 * equal) / len(vs)


def rpm_for(rpm: dict, category_id: str | None, title: str, is_short: bool, finance_kw, health_kw) -> tuple[float, float]:
    if is_short:
        return rpm.get("shorts", (30, 120))
    lo, hi = rpm.get(str(category_id), rpm.get("default", (800, 2500)))
    t = (title or "").lower()
    if any(k.lower() in t for k in finance_kw):
        m = rpm.get("kw_finance", (1.6, 1.6))
        lo, hi = lo * m[0], hi * m[1]
    elif any(k.lower() in t for k in health_kw):
        m = rpm.get("kw_health", (1.3, 1.3))
        lo, hi = lo * m[0], hi * m[1]
    return lo, hi


def labels(v: dict) -> list[str]:
    out = []
    mult = v.get("multiple") or 0
    if (v.get("views") or 0) < MIN_VIEWS:
        mult = 0
    if mult >= float(_SC["fire_mult"]) or v.get("chart_within_7d"):
        out.append("fire")
    age = v.get("age_days")
    if (
        not v.get("is_short")
        and (v.get("duration_s") or 0) >= LONG_MIN_S
        and ((v.get("rpm_hi") or 0) >= float(_SC["money_rpm_hi"]) or v.get("money_kw"))
        and (age is not None and age <= int(_SC["money_max_age_days"]))
        and mult >= float(_SC["money_mult"])
    ):
        out.append("money")
    if (v.get("views_24h_pct") or 0) >= float(_SC["issue_views_pct"]) and (v.get("comments_24h_growth") or 0) >= float(_SC["issue_comments_growth"]):
        out.append("issue")
    return out


def _has(text: str, kws) -> bool:
    t = (text or "").lower()
    return any(k.lower() in t for k in kws)


def rework_score(v: dict, ai_fit: int | None = None, small_bonus: bool = False, weight_mult: float = 1.0) -> dict:
    """재가공 가치 점수. 반환: {total, max, norm, parts:{...}, excluded, low_fit, reasons:[...]}"""
    title = v.get("title") or ""
    parts: dict[str, float | None] = {}
    reasons: list[str] = []
    mult = v.get("multiple") or 0

    s = float(_SC["burst_log_scale"]) * min(1.0, math.log10(max(mult, 1)) / 1.0) if mult else 0.0
    cr = v.get("chart_rank")
    if cr:
        s = max(s, float(_SC["burst_rank_top10"]) if cr <= 10 else float(_SC["burst_rank_top50"]) if cr <= 50 else float(_SC["burst_rank_other"]))
    if (v.get("views_24h_pct") or 0) >= float(_SC["burst_v24_pct_threshold"]):
        s += float(_SC["burst_v24_bonus"])
    parts["burst"] = round(min(float(_SC["burst_max"]), s), 1)

    rpm_hi = v.get("rpm_hi") or 0
    dur = v.get("duration_s") or 0
    fit = float(_SC["money_short_fit"]) if v.get("is_short") else (float(_SC["money_long_fit"]) if dur >= LONG_MIN_S else float(_SC["money_mid_fit"]))
    parts["money"] = round(float(_SC["money_max"]) * min(1.0, rpm_hi / float(_SC["money_rpm_base"])) * fit, 1)

    parts["fit"] = float(ai_fit) if ai_fit is not None else None
    low_fit = ai_fit is not None and ai_fit <= LOW_FIT_THRESHOLD
    if low_fit:
        reasons.append(f"AI 적합도 낮음({ai_fit}/20) — 추천 순위 강등")

    rep = int(_SC["replicable_base"])
    if _has(title, FACELESS_KW) or v.get("group") in ("음악플레이리스트", "히스토리X", "지혜의숲", "경제적자유구역"):
        rep += int(_SC["replicable_faceless_bonus"])
    if _has(title, FACE_KW):
        rep -= int(_SC["replicable_face_penalty"])
        reasons.append("얼굴 출연·현장 촬영 신호")
    if v.get("category_id") in ("17", "20"):
        rep -= int(_SC["replicable_cat_penalty"])
    parts["replicable"] = float(max(0, min(int(_SC["replicable_max"]), rep)))

    issue = v.get("category_id") in ISSUE_CATS or "issue" in (v.get("labels") or [])
    age = v.get("age_days")
    if not issue and v.get("category_id") in EVERGREEN_CATS:
        parts["life"] = float(_SC["life_evergreen"])
    elif issue:
        parts["life"] = float(_SC["life_issue_fresh"]) if (age is not None and age <= int(_SC["life_issue_fresh_days"])) else float(_SC["life_issue_stale"])
        reasons.append("이슈성 — 48시간 내 생산할 때만 가치")
    else:
        parts["life"] = float(_SC["life_default"])

    excluded = False
    pol = float(_SC["policy_max"])
    if _has(title, REUSE_KW):
        pol, excluded = 0.0, True
        reasons.append("재사용 콘텐츠(짜깁기) 의존 포맷 → 큐 제외")
    else:
        if _has(title, RISK_KW):
            pol -= float(_SC["policy_risk_penalty"])
            reasons.append("단정·비방 표현")
        if _has(title, POLITICS_KW) or v.get("group") == "진영논리":
            pol -= float(_SC["policy_politics_penalty"])
            reasons.append("정치 소재(광고 제한·분쟁 위험)")
    parts["policy"] = max(0.0, pol)

    max_score = 100 if parts["fit"] is not None else 80
    total = sum(x for x in parts.values() if x is not None)
    if small_bonus and not excluded:
        parts["small_bonus"] = SMALL_CHANNEL_BONUS
        total = min(float(max_score), total + SMALL_CHANNEL_BONUS)
        reasons.append(f"구독 10만 미만 채널의 대박 = 재현 가능성 ↑ (+{int(SMALL_CHANNEL_BONUS)})")
    if excluded:
        total = 0.0
    norm = 0.0 if excluded else round((total / max_score) * 100.0 * weight_mult, 1)
    norm = min(100.0, max(0.0, norm))
    return {
        "total": round(total, 1),
        "max": max_score,
        "norm": norm,
        "parts": parts,
        "excluded": excluded,
        "low_fit": low_fit,
        "reasons": reasons,
    }


def suggest_recipe(v: dict) -> tuple[str, str]:
    title = v.get("title") or ""
    if v.get("lang") == "other":
        return "R6", "해외 대박 주제를 한국 맥락으로 로컬라이즈"
    if v.get("is_short"):
        return "R5", "쇼츠 대박 → 롱폼(8분+) 확장으로 수익화"
    if (v.get("multiple") or 0) >= 10:
        return "R4", "1편 대박 → 5편 시리즈 기획"
    if v.get("source") == "seed":
        return "R2", "터진 주제를 내 채널 포맷으로"
    if "이유" in title or "진짜" in title:
        return "R1", "제목·전개 공식을 다른 주제에 이식"
    return "R3", "반론·심화·후속 각도로 재해석"


def grade_letter(score: float) -> str:
    return "S" if score >= 85 else "A" if score >= 70 else "B" if score >= 55 else "C" if score >= 40 else "D"


def grade(features: dict, universe: dict[str, list[float]]) -> dict:
    parts, wsum = {}, 0
    for k, w in GRADE_WEIGHTS.items():
        x = features.get(k)
        if x is None:
            parts[k] = None
            continue
        parts[k] = round(w * percentile_rank(universe.get(k, []), x), 1)
        wsum += w
    raw = sum(p for p in parts.values() if p is not None)
    score = round(raw * 100 / wsum, 1) if wsum else None
    return {
        "score": score,
        "letter": grade_letter(score) if score is not None else None,
        "parts": parts,
        "coverage": wsum,
    }


def upload_consistency(publish_days: list[int]) -> float | None:
    if len(publish_days) < 3:
        return None
    ds = sorted(publish_days)
    gaps = [b - a for a, b in zip(ds, ds[1:])]
    mean = sum(gaps) / len(gaps)
    if mean <= 0:
        return 1.0
    var = sum((g - mean) ** 2 for g in gaps) / len(gaps)
    return 1 / (1 + math.sqrt(var) / mean)


def holt_fit(ys: list[float], alpha: float, beta: float) -> tuple[float, float, float]:
    level, trend = ys[0], ys[1] - ys[0]
    sse = 0.0
    for y in ys[1:]:
        pred = level + trend
        sse += (y - pred) ** 2
        new_level = alpha * y + (1 - alpha) * (level + trend)
        trend = beta * (new_level - level) + (1 - beta) * trend
        level = new_level
    return level, trend, sse


def holt_forecast(ys: list[float], horizons=(30, 90, 365)) -> dict | None:
    ys = [float(y) for y in ys if y is not None]
    if len(ys) < 7:
        return None
    best = None
    grid = [i / 10 for i in range(1, 10)]
    for a in grid:
        for b in grid:
            lv, tr, sse = holt_fit(ys, a, b)
            if best is None or sse < best[2]:
                best = (lv, tr, sse, a, b)
    lv, tr, _, a, b = best
    return {
        "alpha": a, "beta": b, "level": lv, "trend_per_day": tr,
        "forecast": {str(h): max(0.0, lv + tr * h) for h in horizons},
    }


def milestone_days(current: float, trend_per_day: float, target: float, max_days: int = 3650) -> int | None:
    if current >= target:
        return 0
    if trend_per_day <= 0:
        return None
    d = math.ceil((target - current) / trend_per_day)
    return d if d <= max_days else None
