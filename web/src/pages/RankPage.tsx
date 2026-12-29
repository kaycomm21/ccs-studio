import { useMemo, useState } from "react";
import type { GroupBenchmark, RankRow, Summary } from "../api";
import { useData } from "../hooks/useData";
import { dur, n, pct } from "../fmt";
import { issueUrl } from "../lib/issues";
import { safeHref } from "../lib/url";
import { EmptyState, Loading } from "../components/EmptyState";
import { Est, ExcludeChannel, Seg } from "../components/VideoCard";

type SortKey = "subs" | "sg" | "sgr" | "v30" | "avg" | "gs" | "pop";
const SORTS: [SortKey, string][] = [
  ["gs", "등급"],
  ["pop", "인기도(조회+좋아요×10)"],
  ["sgr", "구독 급상승율"],
  ["sg", "구독 급상승 수"],
  ["v30", "30일 조회"],
  ["avg", "평균 조회"],
  ["subs", "구독자"],
];

export function RankPage() {
  const [d, e] = useData<{ date: string; items: RankRow[]; benchmarks?: Record<string, GroupBenchmark> }>("rankings.json");
  const [s] = useData<Summary>("summary.json");
  const [sort, setSort] = useState<SortKey>("gs");
  const [group, setGroup] = useState("");
  const [src, setSrc] = useState<"all" | "seed" | "chart">("all");
  const [limit, setLimit] = useState(50);

  const rows = useMemo(() => {
    if (!d) return [];
    return d.items
      .filter((r) => (!group || r.g === group) && (src === "all" || r.src === src))
      .sort((a, b) => {
        const av = a[sort];
        const bv = b[sort];
        const aOk = typeof av === "number" && Number.isFinite(av);
        const bOk = typeof bv === "number" && Number.isFinite(bv);
        if (!aOk && !bOk) return 0;
        if (!aOk) return 1;
        if (!bOk) return -1;
        return bv - av;
      });
  }, [d, sort, group, src]);

  if (!d) return <Loading err={e} />;
  const benchmarks = d.benchmarks ?? s?.channel_benchmarks ?? {};
  const activeBench = group ? benchmarks[group] : undefined;

  return (
    <section>
      <h2>🏆 채널 순위 <span className="muted small">{rows.length}채널</span></h2>
      <div className="filters">
        <select value={sort} onChange={(x) => setSort(x.target.value as SortKey)} aria-label="정렬">
          {SORTS.map(([k, l]) => <option key={k} value={k}>{l} 순</option>)}
        </select>
        <select value={group} onChange={(x) => setGroup(x.target.value)} aria-label="그룹">
          <option value="">전체 그룹</option>
          {s?.groups.map((g) => <option key={g}>{g}</option>)}
        </select>
        <Seg value={src} onChange={setSrc} options={[["all", "전체"], ["seed", "레퍼런스"], ["chart", "차트 편입"]]} />
      </div>
      <p className="small muted">
        구독 급상승은 30일 창 기준. 등급은 <Est kind="공식 공개" formula={s?.formulas.grade ?? ""} />
      </p>

      {/* 신규 #3: 경쟁 채널 업로드 주기·포맷 벤치마크 */}
      {activeBench ? (
        <div className="panel" style={{ marginBottom: 12 }}>
          <b>📊 {activeBench.group} 경쟁 채널 포맷·업로드 주기</b>{" "}
          <span className="muted small">({activeBench.sample_channels}채널 · {activeBench.sample_videos}편)</span>
          <div className="kpis" style={{ marginTop: 8 }}>
            <div className="kpi"><span>최적 롱폼 길이</span><b>{activeBench.optimal_dur_s ? dur(activeBench.optimal_dur_s) : "–"}</b><small>상위 25% 중앙값</small></div>
            <div className="kpi"><span>업로드 간격</span><b>{activeBench.upload_interval_days != null ? `${activeBench.upload_interval_days}일` : "–"}</b><small>중앙값</small></div>
            <div className="kpi"><span>쇼츠 비율</span><b>{pct(activeBench.short_ratio, 0)}</b><small>롱폼 {pct(activeBench.long_ratio, 0)}</small></div>
            <div className="kpi"><span>우세 포맷</span><b>{activeBench.best_format === "long" ? "롱폼" : "쇼츠"}</b><small>평균 조회 기준</small></div>
          </div>
        </div>
      ) : Object.keys(benchmarks).length > 0 && (
        <details className="panel fold-panel" style={{ marginBottom: 12 }}>
          <summary>📊 그룹별 경쟁 채널 업로드 주기·포맷 벤치마크 보기</summary>
          <div className="table-wrap" style={{ marginTop: 8 }}>
            <table>
              <thead><tr><th>그룹</th><th>채널 수</th><th>최적 길이</th><th>업로드 간격</th><th>쇼츠%</th><th>우세</th></tr></thead>
              <tbody>
                {Object.values(benchmarks).map((b) => (
                  <tr key={b.group}>
                    <td><button type="button" className="link-btn" onClick={() => setGroup(b.group)}>{b.group}</button></td>
                    <td>{b.sample_channels}</td>
                    <td>{b.optimal_dur_s ? dur(b.optimal_dur_s) : "–"}</td>
                    <td>{b.upload_interval_days != null ? `${b.upload_interval_days}일` : "–"}</td>
                    <td>{pct(b.short_ratio, 0)}</td>
                    <td>{b.best_format === "long" ? "롱폼" : "쇼츠"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      {rows.length === 0 ? (
        <EmptyState compact icon="🏆" title="조건에 맞는 채널이 없어요" hint="그룹이나 출처 필터를 전체로 돌려 보세요." />
      ) : (
        <ol className="rank-list">
          {rows.slice(0, limit).map((r, i) => (
            <li key={r.id} className="rank-row">
              <span className="badge">{i + 1}</span>
              {r.th ? <img src={safeHref(r.th)} alt="" className="avatar" loading="lazy" /> : <span className="avatar" />}
              <div className="grow">
                <a href={`#/ch/${encodeURIComponent(r.id)}`} className="vtitle">{r.t ?? r.id}</a>
                <div className="small muted">
                  {r.g ?? "그룹 미지정"} · {r.src === "seed" ? "레퍼런스" : "차트 편입"}{" "}
                  {r.fl.length > 0 && <span className="warn">⚠️ {r.fl.join(", ")}</span>}
                </div>
                <div className="small">
                  구독 <b>{n(r.subs)}</b> · 30일 {r.sg === null ? "–" : `${r.sg >= 0 ? "+" : ""}${n(r.sg)} (${pct(r.sgr)})`} · 평균조회 {n(r.avg)} · 업로드 {r.up30}
                </div>
                {r.top && (
                  <div className="small">
                    🔥 최고 히트: <a href={safeHref(`https://www.youtube.com/watch?v=${r.top.id}`)} target="_blank" rel="noreferrer">{r.top.t}</a> ({r.top.mx?.toFixed(1) ?? "–"}×)
                  </div>
                )}
                <div className="row-actions">
                  {r.top && (
                    <a className="btn small cue" target="_blank" rel="noreferrer" href={issueUrl("queue", { id: r.top.id, title: r.top.t, channel: r.t, group: r.g ?? "", recipe: r.top.rc[0] }, r.top.t)}>
                      ▶ 히트 큐로
                    </a>
                  )}
                  <a className="btn small" href={`#/compare?add=${encodeURIComponent(r.id)}`}>비교 담기</a>
                  <ExcludeChannel id={r.id} title={r.t ?? r.id} />
                </div>
              </div>
              <span className={`grade g-${r.gr ?? "na"}`} title={`${r.gs ?? "–"}점`}>{r.gr ?? "–"}</span>
            </li>
          ))}
        </ol>
      )}
      {rows.length > limit && (
        <button type="button" className="btn wide" onClick={() => setLimit(limit + 50)}>더 보기</button>
      )}
    </section>
  );
}
export default RankPage;
