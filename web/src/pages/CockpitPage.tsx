import { useState } from "react";
import type { Bid, PackagesData, Queue, Summary } from "../api";
import { useData } from "../hooks/useData";
import { maskedWon, n, pct } from "../fmt";
import { STEPS, STREAMS } from "../lib/constants";
import { kstMonth, kstToday, monthsBetween } from "../lib/date";
import { isRecord, readJson, readString, writeJson, writeString } from "../lib/storage";
import { EmptyState } from "../components/EmptyState";

type GoalCfg = { amount: number; targetDate: string };
const isGoal = (v: unknown): v is GoalCfg =>
  isRecord(v) && typeof v.amount === "number" && Number.isFinite(v.amount) && v.amount > 0 && typeof v.targetDate === "string";

export function CockpitPage() {
  const [bids] = useData<{ mode?: string; items: Bid[] }>("bids.json");
  const [q] = useData<Queue>("queue.json");
  const [pk] = useData<PackagesData>("packages.json");
  const [s] = useData<Summary>("summary.json");

  const month = kstMonth();
  const today = kstToday();

  const [rev, setRev] = useState<Record<string, Record<string, number>>>(() =>
    readJson<Record<string, Record<string, number>>>("ccs.revenue", {}, isRecord as (v: unknown) => v is Record<string, Record<string, number>>),
  );
  const [lastBlog, setLastBlog] = useState(() => readString("ccs.lastBlog", ""));
  const [goal, setGoal] = useState<GoalCfg>(() => readJson<GoalCfg>("ccs.goal", { amount: 0, targetDate: "" }, isGoal));
  const [masked, setMasked] = useState<boolean>(() => readString("ccs.masked", "0") === "1");
  const [doneToday, setDoneToday] = useState<string[]>(() =>
    readJson<string[]>(`ccs.done.${today}`, [], (v): v is string[] => Array.isArray(v)),
  );
  const [stepMap] = useState<Record<string, boolean[]>>(() =>
    readJson<Record<string, boolean[]>>("ccs.steps.v2", {}, isRecord as (v: unknown) => v is Record<string, boolean[]>),
  );

  const saveRev = (next: typeof rev) => {
    setRev(next);
    writeJson("ccs.revenue", next);
  };
  const toggleMask = () => {
    const nx = !masked;
    setMasked(nx);
    writeString("ccs.masked", nx ? "1" : "0");
  };
  const toggleTask = (id: string) => {
    const nx = doneToday.includes(id) ? doneToday.filter((x) => x !== id) : [...doneToday, id];
    setDoneToday(nx);
    writeJson(`ccs.done.${today}`, nx);
  };
  const updateGoal = (partial: Partial<GoalCfg>) => {
    const nx = { ...goal, ...partial };
    setGoal(nx);
    writeJson("ccs.goal", nx);
  };

  const cur = isRecord(rev[month]) ? rev[month] : {};
  const total = Object.values(cur).reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);
  const goalAmt = goal.amount > 0 ? goal.amount : 0;
  const monthsLeft = goal.targetDate ? monthsBetween(goal.targetDate) : null;

  // 생산 퍼널 수치
  const candidates = (q?.top3.length ?? 0) + (q?.pending.length ?? 0);
  const matchedIds = new Set((pk?.items ?? []).map((p) => p.source_id).filter(Boolean) as string[]);
  const cueWaiting = (pk?.queue ?? []).filter((x) => x.status === "대기" && !matchedIds.has(x.id)).length;
  const pkgTotal = pk?.items.length ?? 0;
  const published = (pk?.items ?? []).filter((p) => {
    const arr = stepMap[p.dir];
    return Array.isArray(arr) && Boolean(arr[STEPS.length - 1]);
  }).length;
  const inProgress = Math.max(0, pkgTotal - published);

  // 오늘 할 일 3개 액션 카드 (소요시간 + CTA + 완료 체크)
  const actions: { id: string; title: string; why: string; time: string; href: string; cta: string }[] = [];
  const hotBid = bids?.mode === "fixture" ? undefined : bids?.items.find((b) => b.score >= 60 && (b.dleft ?? 99) <= 14);
  if (hotBid) {
    actions.push({
      id: `bid:${hotBid.no}`,
      title: `입찰 제안서 검토: ${hotBid.name}`,
      why: `적합도 ${hotBid.score}점 · 마감 D-${hotBid.dleft}`,
      time: "15분",
      href: "#/bids",
      cta: "입찰 열기",
    });
  }
  const nextPkg = (pk?.items ?? []).slice().reverse().find((p) => {
    const arr = stepMap[p.dir];
    return !Array.isArray(arr) || !arr[STEPS.length - 1];
  });
  if (nextPkg) {
    const arr = stepMap[nextPkg.dir] ?? [];
    const doneSteps = Array.isArray(arr) ? arr.filter(Boolean).length : 0;
    actions.push({
      id: `pkg:${nextPkg.dir}`,
      title: `패키지 진행: ${nextPkg.title ?? nextPkg.dir}`,
      why: `${doneSteps}/${STEPS.length}단계 완료 · A/B 제목 확인 가능`,
      time: "20분",
      href: "#/packages",
      cta: "패키지 열기",
    });
  }
  if (q?.top3[0]) {
    actions.push({
      id: `cue:${q.top3[0].id}`,
      title: `오늘의 Cue 판정: ${q.top3[0].t}`,
      why: `재가공 ${q.top3[0].sc.total}/${q.top3[0].sc.max}점 · ${q.top3[0].g ?? "그룹 선택"}`,
      time: "5분",
      href: "#/queue",
      cta: "생산 큐 가기",
    });
  }
  const daysSinceBlog = lastBlog ? Math.floor((Date.now() - Date.parse(lastBlog)) / 86400000) : 99;
  if (daysSinceBlog >= 3 && actions.length < 3) {
    actions.push({
      id: "blog:write",
      title: "블로그 1편 초안 요청",
      why: lastBlog ? `마지막 발행 ${daysSinceBlog}일 전` : "발행 기록 없음 (주 2~3편 권장)",
      time: "10분",
      href: "#/blog",
      cta: "글공방 가기",
    });
  }

  const wr = s?.weekly_report;
  const cal = s?.calibration;

  return (
    <section>
      <div className="page-head">
        <div>
          <h2>🎯 관제탑 <span className="muted small">{today} (KST)</span></h2>
          <p className="small muted">후보 선별 → Cue → 패키지 → 발행 흐름을 한눈에 관리합니다.</p>
        </div>
        <button type="button" className="btn small" onClick={toggleMask} data-testid="mask-toggle">
          {masked ? "👁 금액 보기" : "🙈 금액 가리기"}
        </button>
      </div>

      {/* 생산 퍼널 요약 바 */}
      <div className="funnel" aria-label="생산 퍼널 요약">
        <a href="#/queue" className="funnel-step"><span>후보</span><b>{n(candidates)}</b></a>
        <span className="funnel-arr">→</span>
        <a href="#/packages" className="funnel-step"><span>Cue 대기</span><b>{n(cueWaiting)}</b></a>
        <span className="funnel-arr">→</span>
        <a href="#/packages" className="funnel-step"><span>제작중</span><b>{n(inProgress)}</b></a>
        <span className="funnel-arr">→</span>
        <a href="#/packages" className="funnel-step"><span>발행</span><b>{n(published)}</b></a>
      </div>

      {/* 오늘 할 일 3개 액션 카드 */}
      <h3>✅ 오늘 할 일 3개</h3>
      {actions.length === 0 ? (
        <EmptyState
          compact
          icon="✨"
          title="오늘 급한 대기 작업이 없어요"
          hint="급상승 영상이나 해외 레퍼런스에서 새 소재를 찾아 바구니에 담아 보세요."
          ctaLabel="급상승 발굴 가기"
          ctaHref="#/surge"
        />
      ) : (
        <div className="action-grid">
          {actions.slice(0, 3).map((a) => {
            const checked = doneToday.includes(a.id);
            return (
              <article key={a.id} className={`action-card ${checked ? "is-done" : ""}`}>
                <div className="action-top">
                  <label className="check-label">
                    <input type="checkbox" checked={checked} onChange={() => toggleTask(a.id)} />
                    <span>{checked ? "완료" : "체크"}</span>
                  </label>
                  <span className="chip">{a.time}</span>
                </div>
                <div className="action-title">{a.title}</div>
                <p className="small muted">{a.why}</p>
                <a className="btn small" href={a.href}>{a.cta} →</a>
              </article>
            );
          })}
        </div>
      )}

      {/* 주간 성과 리포트 (신규 #1) + 가중치 학습 현황 (B-4) */}
      <div className="board" style={{ marginTop: 14 }}>
        <section className="panel">
          <h3>📊 주간 성과 리포트 <a href="#/about">기준 보기</a></h3>
          {wr ? (
            <>
              <div className="kpis kpis-2">
                <div className="kpi"><span>최근 7일 판정</span><b>{wr.verdicts_7d}건</b><small>누적 {wr.verdicts_total}건</small></div>
                <div className="kpi"><span>패키지 완료</span><b>{wr.queue_packaged}/{wr.queue_total}</b><small>전체 {wr.packages_total}개</small></div>
                <div className="kpi"><span>30일 전환율</span><b>{pct(wr.conversion_rate, 0)}</b><small>{wr.cue_30d}/{wr.shown_30d}</small></div>
                <div className="kpi"><span>중단 후보</span><b>{wr.drop_candidates.length}건</b><small>전환율 10% 미만</small></div>
              </div>
              {wr.drop_candidates.length > 0 && (
                <p className="small warn" style={{ marginTop: 8 }}>
                  검토 대상: {wr.drop_candidates.slice(0, 3).map((d) => `${d.category}(${pct(d.rate, 0)})`).join(", ")}
                </p>
              )}
            </>
          ) : (
            <EmptyState compact icon="📊" title="주간 집계를 불러오는 중이에요" hint="매일 06:17 자동 갱신 시 갱신됩니다." />
          )}
        </section>

        <section className="panel">
          <h3>🧠 추천 가중치 학습</h3>
          {cal ? (
            <>
              <p className="small">
                상태: <b>{cal.active ? "✅ 활성 (±15% 보정 적용)" : "⏳ 표본 누적 중"}</b>
              </p>
              <div className="parts">
                <div className="part">
                  <span className="part-name">양성(Cue)</span>
                  <span className="part-bar"><span style={{ width: `${Math.min(100, (cal.pos / Math.max(1, cal.min_samples)) * 100)}%` }} /></span>
                  <span className="part-val">{cal.pos}/{cal.min_samples}</span>
                </div>
                <div className="part">
                  <span className="part-name">음성(제외 등)</span>
                  <span className="part-bar"><span style={{ width: `${Math.min(100, (cal.neg / Math.max(1, cal.min_samples)) * 100)}%` }} /></span>
                  <span className="part-val">{cal.neg}/{cal.min_samples}</span>
                </div>
              </div>
              <p className="small muted" style={{ marginTop: 8 }}>
                양성·음성 각 {cal.min_samples}건이 모이면 카테고리·포맷별 가중치가 자동으로 보정됩니다.
              </p>
            </>
          ) : (
            <EmptyState compact icon="🧠" title="학습 상태 정보가 아직 없어요" hint="calibrate 실행 후 표시됩니다." />
          )}
        </section>
      </div>

      {/* 접이식 수익 입력 & 개인 목표 설정 (하드코딩 0건, localStorage 전용) */}
      <details className="panel fold-panel" style={{ marginTop: 14 }}>
        <summary>
          💵 {month} 수익 기록 · 개인 목표 설정{" "}
          <span className="muted small">({maskedWon(total, masked)}{goalAmt > 0 ? ` / 목표 ${maskedWon(goalAmt, masked)}` : " · 목표 미설정"})</span>
        </summary>
        <div className="kpis kpis-2" style={{ marginTop: 10 }}>
          <div className="kpi">
            <span>{month} 누적</span>
            <b>{maskedWon(total, masked)}</b>
            <small>{goalAmt > 0 ? `목표의 ${Math.round((total / goalAmt) * 100)}%` : "아래에서 목표를 입력하세요"}</small>
          </div>
          <div className="kpi">
            <span>목표까지 남은 금액</span>
            <b>{goalAmt > 0 ? maskedWon(Math.max(0, goalAmt - total), masked) : "–"}</b>
            <small>{monthsLeft !== null ? `기한까지 약 ${monthsLeft}개월` : "이 기기에만 저장"}</small>
          </div>
        </div>
        {goalAmt > 0 && (
          <div className="part" style={{ margin: "10px 0" }}>
            <span className="part-bar wide">
              <span style={{ width: `${Math.min(100, (total / goalAmt) * 100)}%`, background: "var(--cue)" }} />
            </span>
          </div>
        )}
        <div className="calc-grid" style={{ marginTop: 10 }}>
          <label>
            개인 월 목표 금액 (원 · 기기 저장)
            <input
              type="number"
              min={0}
              step={100000}
              value={goal.amount || ""}
              placeholder="예: 3000000"
              onChange={(e) => updateGoal({ amount: Math.max(0, Number(e.target.value) || 0) })}
              data-testid="goal-amount-input"
            />
          </label>
          <label>
            목표 기한 (선택 · 기기 저장)
            <input
              type="date"
              value={goal.targetDate}
              onChange={(e) => updateGoal({ targetDate: e.target.value })}
            />
          </label>
          {STREAMS.map((k) => (
            <label key={k}>
              {k}
              <input
                type="number"
                value={cur[k] ?? ""}
                placeholder="0"
                onChange={(e) => saveRev({ ...rev, [month]: { ...cur, [k]: Number(e.target.value) || 0 } })}
              />
            </label>
          ))}
          <label>
            마지막 블로그 발행일
            <input
              type="date"
              value={lastBlog}
              onChange={(e) => { setLastBlog(e.target.value); writeString("ccs.lastBlog", e.target.value); }}
            />
          </label>
        </div>

        <h4 style={{ marginTop: 14 }}>월별 추이</h4>
        {Object.keys(rev).length === 0 ? (
          <EmptyState compact icon="📅" title="저장된 월별 수익 기록이 없어요" hint="위 칸에 입력하면 이 기기에만 안전하게 저장됩니다." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>월</th><th>합계</th><th>목표 대비</th></tr></thead>
              <tbody>
                {Object.keys(rev).sort().reverse().map((m) => {
                  const row = isRecord(rev[m]) ? rev[m] : {};
                  const mt = Object.values(row).reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);
                  return (
                    <tr key={m}>
                      <td>{m}</td>
                      <td>{maskedWon(mt, masked)}</td>
                      <td>{goalAmt > 0 ? `${Math.round((mt / goalAmt) * 100)}%` : "–"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </details>
    </section>
  );
}
export default CockpitPage;
