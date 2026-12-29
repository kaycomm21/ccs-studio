import { useEffect, useState } from "react";
import type { RankRow, Summary } from "../api";
import { useData } from "../hooks/useData";
import { n, won } from "../fmt";
import { EmptyState, Loading } from "../components/EmptyState";
import { Est } from "../components/VideoCard";

export function CalcPage({ id }: { id: string }) {
  const [s, e] = useData<Summary>("summary.json");
  const [rk] = useData<{ items: RankRow[] }>("rankings.json");
  const [daily, setDaily] = useState(10000);
  const [longPct, setLongPct] = useState(70);
  const [cat, setCat] = useState("27");
  const [fin, setFin] = useState(false);
  const [target, setTarget] = useState(3000000);
  const [pick, setPick] = useState(id);

  // 해시 id 변경 시 동기화 (A-19)
  useEffect(() => {
    if (id) setPick(id);
  }, [id]);

  useEffect(() => {
    const r = rk?.items.find((x) => x.id === pick);
    if (r) setDaily(Math.max(1, Math.round((r.v30 || 0) / 30)));
  }, [pick, rk]);

  if (!s) return <Loading err={e} />;
  const rpm = s.rpm[cat] ?? s.rpm["default"] ?? [800, 2500];
  const sh = s.rpm["shorts"] ?? [30, 120];
  const k = fin ? (s.rpm["kw_finance"]?.[0] ?? 1.6) : 1;
  const per1000 = (i: 0 | 1) => (longPct / 100) * rpm[i] * k + (1 - longPct / 100) * sh[i];
  const p0 = per1000(0), p1 = per1000(1);
  const day = [daily * p0 / 1000, daily * p1 / 1000];
  const need: [number | null, number | null] = [
    p1 > 0 ? (target / 30 / p1) * 1000 : null,
    p0 > 0 ? (target / 30 / p0) * 1000 : null,
  ];
  const chosen = rk?.items.find((x) => x.id === pick);

  return (
    <section>
      <h2>💰 유튜브 수익 계산기 <Est formula="일 조회수 × (롱폼비율 × 카테고리 RPM + 쇼츠비율 × 쇼츠 RPM) ÷ 1000" /></h2>
      <div className="panel calc-grid">
        <label>
          채널에서 불러오기
          <select value={pick} onChange={(ev) => setPick(ev.target.value)}>
            <option value="">직접 입력</option>
            {rk?.items.slice().sort((a, b) => (b.subs ?? 0) - (a.subs ?? 0)).slice(0, 400).map((r) => (
              <option key={r.id} value={r.id}>{r.t}</option>
            ))}
          </select>
        </label>
        <label>
          일 평균 조회수
          <input type="number" value={daily} min={0} onChange={(ev) => { setDaily(Math.max(0, Number(ev.target.value) || 0)); setPick(""); }} />
        </label>
        <label>
          롱폼 비율 {longPct}% (쇼츠 {100 - longPct}%)
          <input type="range" min={0} max={100} value={longPct} onChange={(ev) => setLongPct(Number(ev.target.value))} />
        </label>
        <label>
          카테고리
          <select value={cat} onChange={(ev) => setCat(ev.target.value)}>
            {Object.keys(s.rpm).filter((x) => /^\d+$/.test(x)).map((x) => (
              <option key={x} value={x}>{s.categories[x] ?? x} ({n(s.rpm[x][0])}~{n(s.rpm[x][1])}원)</option>
            ))}
          </select>
        </label>
        <label className="check-label">
          <input type="checkbox" checked={fin} onChange={(ev) => setFin(ev.target.checked)} />
          금융·재테크 주제 (RPM ×{s.rpm["kw_finance"]?.[0] ?? 1.6})
        </label>
        <label>
          시뮬레이션 월 목표 (원)
          <input type="number" value={target} min={0} step={500000} onChange={(ev) => setTarget(Math.max(0, Number(ev.target.value) || 0))} />
        </label>
      </div>
      {chosen && <p className="small muted">불러온 채널: {chosen.t} · 최근 30일 업로드 조회 {n(chosen.v30)}</p>}
      <div className="kpis" style={{ marginTop: 12 }}>
        <div className="kpi"><span>예상 일 수익</span><b>{won(day[0])}~{won(day[1])}</b><small>추정</small></div>
        <div className="kpi"><span>예상 월 수익</span><b>{won(day[0] * 30)}~{won(day[1] * 30)}</b><small>추정</small></div>
        <div className="kpi"><span>예상 연 수익</span><b>{won(day[0] * 365)}~{won(day[1] * 365)}</b><small>추정</small></div>
        <div className="kpi"><span>목표 달성 일 조회</span><b>{n(need[0])}~{n(need[1])}</b><small>RPM 상한~하한</small></div>
      </div>
      {p0 <= 0 && <EmptyState compact icon="⚠️" title="선택한 RPM 조건으로는 필요 조회수를 계산할 수 없어요" hint="다른 카테고리를 선택해 주세요." />}
    </section>
  );
}
export default CalcPage;
