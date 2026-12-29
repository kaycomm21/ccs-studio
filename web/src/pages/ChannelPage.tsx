import { useState } from "react";
import type { ChannelDetail, Summary } from "../api";
import { useData } from "../hooks/useData";
import { Heatmap, LineChart } from "../charts";
import { dur, n, pct, won } from "../fmt";
import { GRADE_AXES } from "../lib/constants";
import { addDays, kstToday } from "../lib/date";
import { safeHref } from "../lib/url";
import { EmptyState, Loading } from "../components/EmptyState";
import { PeriodPicker, periodRange, type Period } from "../components/PeriodPicker";
import { Est, ExcludeChannel, Seg, VideoCard } from "../components/VideoCard";

function med(xs: number[]) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}
function ratio(a: number | null, b: number | null) {
  return a && b && b !== 0 ? `${(a / b).toFixed(1)}배` : "–";
}
function delta(x: number | null) {
  return x === null ? "" : x > 0 ? "up" : x < 0 ? "down" : "";
}
function sign(x: number | null) {
  return x === null ? "–" : `${x >= 0 ? "+" : ""}${n(x)}`;
}
function ms(d: string | null | undefined, cur: number | null, target: number) {
  if (cur !== null && cur >= target) return "달성";
  return d ? `${d} 도달 예상` : "예측 불가(감소·정체 또는 10년 초과)";
}

export function ChannelPage({ id }: { id: string }) {
  const [c, e] = useData<ChannelDetail>(`channels/${id}.json`);
  const [s] = useData<Summary>("summary.json");
  const [metric, setMetric] = useState<"subs" | "views">("subs");
  const [vsort, setVsort] = useState<"mx" | "views" | "recent">("mx");
  const [per, setPer] = useState<Period>({ key: "30", from: "", to: "" });

  if (!c) return <Loading err={e} />;
  const lastDate = c.hist.length ? c.hist[c.hist.length - 1][0] : kstToday();
  const [pf, pt] = periodRange(per, lastDate, addDays);
  const inP = (d: string) => d >= pf && d <= pt;
  const pVideos = c.videos.filter((v) => inP(v.pub));
  const pStats = pVideos.length
    ? {
        n: pVideos.length,
        avg: pVideos.reduce((a, v) => a + (v.v ?? 0), 0) / pVideos.length,
        like: med(pVideos.filter((v) => v.v).map((v) => (v.lk ?? 0) / (v.v as number))),
        cm: med(pVideos.filter((v) => v.v).map((v) => (v.cm ?? 0) / (v.v as number))),
      }
    : null;
  const f = c.f;
  const F = s?.formulas ?? {};
  const idx = metric === "subs" ? 1 : 2;
  const fc = metric === "subs" ? c.fc_subs : c.fc_views;
  const hist = c.hist.filter((h) => inP(h[0])).map((h) => ({ x: h[0], y: h[idx] as number | null }));
  const last = c.hist[c.hist.length - 1];
  const fcPts = fc && last ? [{ x: last[0], y: last[idx] as number | null }, ...[30, 90].map((d) => ({ x: addDays(last[0], d), y: fc.forecast[String(d)] }))] : [];
  const diff = (days: number) => {
    if (c.hist.length < 2 || !last) return null;
    const target = addDays(last[0], -days);
    const base = c.hist.find((h) => h[0] >= target);
    return base && base[idx] !== null && last[idx] !== null ? (last[idx] as number) - (base[idx] as number) : null;
  };
  const sortedVids = vsort === "views"
    ? c.top_videos
    : [...c.videos].sort((a, b) => (vsort === "recent" ? b.pub.localeCompare(a.pub) : (b.mx ?? 0) - (a.mx ?? 0)));
  const gb = c.group_benchmark;

  return (
    <section>
      <div className="ch-head">
        {c.th ? <img src={safeHref(c.th)} alt="" className="avatar lg" /> : <span className="avatar lg" />}
        <div className="grow">
          <h2>{c.t}</h2>
          <div className="small muted">
            {c.handle} · {c.g ?? "그룹 미지정"} · {c.src === "seed" ? "레퍼런스" : "차트 편입"} ·{" "}
            <a href={safeHref(`https://www.youtube.com/channel/${c.id}`)} target="_blank" rel="noreferrer">유튜브 열기</a>
          </div>
          {f.flags.length > 0 && (
            <div className="warn small">⚠️ 이상 신호: {f.flags.join(", ")} <Est formula={F.fake ?? ""} kind="기준" /></div>
          )}
        </div>
        <div className="grade-wrap">
          <span className={`grade lg g-${c.grade.letter ?? "na"}`}>{c.grade.letter ?? "–"}</span>
          <Est kind={`등급 ${c.grade.score ?? "–"}점`} formula={F.grade ?? ""} />
        </div>
      </div>

      <div className="kpis">
        <div className="kpi"><span>구독자</span><b>{n(f.subs)}</b><small>7일 {sign(diff(7))} · 30일 {sign(diff(30))}</small></div>
        <div className="kpi"><span>30일 업로드 조회</span><b>{n(f.views30_uploads)}</b><small>{f.uploads30}편</small></div>
        <div className="kpi"><span>예상 월 광고수익 <Est formula={F.revenue ?? ""} /></span><b>{won(f.rev[0])}~{won(f.rev[1])}</b><small>추정치</small></div>
        <div className="kpi"><span>예상 PPL 단가 <Est formula={F.ppl ?? ""} /></span><b>{f.ppl ? `${won(f.ppl[0])}~${won(f.ppl[1])}` : "–"}</b><small>1편 추정</small></div>
        <div className="kpi"><span>참여율(중앙값)</span><b>{pct(f.engagement, 2)}</b><small>(좋아요+댓글)÷조회</small></div>
      </div>

      <div className="row-actions">
        <a className="btn small" href={`#/calc?id=${encodeURIComponent(c.id)}`}>💰 수익 계산기</a>
        <a className="btn small" href={`#/compare?add=${encodeURIComponent(c.id)}`}>⚖️ 비교 담기</a>
        <ExcludeChannel id={c.id} title={c.t ?? c.id} />
      </div>

      <div className="chips rank-chips">
        <span className="chip">구독 {c.ranks.subs ?? "–"}/{c.ranks.n}위</span>
        <span className="chip">인기도 {c.ranks.pop ?? "–"}위</span>
        <span className="chip">30일 조회 {c.ranks.views30 ?? "–"}위</span>
        <span className="chip">{s?.categories[c.ranks.cat_id ?? ""] ?? "카테고리"} {c.ranks.cat ?? "–"}/{c.ranks.cat_n}위</span>
      </div>

      <h3>⚔️ 경쟁 대비 성과</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>비교</th><th>평균 조회</th><th>대비</th></tr></thead>
          <tbody>
            <tr><td>이 채널</td><td>{n(c.perf.avg_views)}</td><td>–</td></tr>
            {c.perf.group && <tr><td>그룹({c.perf.group}) 중앙값</td><td>{n(c.perf.group_median)}</td><td>{ratio(c.perf.avg_views, c.perf.group_median)}</td></tr>}
            <tr><td>카테고리({c.perf.category ?? "–"}) 중앙값</td><td>{n(c.perf.category_median)}</td><td>{ratio(c.perf.avg_views, c.perf.category_median)}</td></tr>
          </tbody>
        </table>
      </div>

      {/* 신규 #3: 경쟁 채널 업로드 주기·포맷 비교 */}
      {gb && (
        <div className="panel" style={{ marginTop: 12 }}>
          <b>🧩 {gb.group} 그룹 포맷·주기 벤치마크</b>
          <div className="table-wrap" style={{ marginTop: 8 }}>
            <table>
              <thead><tr><th>지표</th><th>이 채널</th><th>그룹 기준 ({gb.sample_channels}채널)</th></tr></thead>
              <tbody>
                <tr><td>업로드 간격(중앙값)</td><td>{c.fmt.upload_interval_days != null ? `${c.fmt.upload_interval_days}일` : "–"}</td><td>{gb.upload_interval_days != null ? `${gb.upload_interval_days}일` : "–"}</td></tr>
                <tr><td>롱폼 평균 / 최적 길이</td><td>{dur(Math.round(c.fmt.avg_dur))}</td><td>{gb.optimal_dur_s ? dur(gb.optimal_dur_s) : "–"}</td></tr>
                <tr><td>쇼츠 비율</td><td>{pct(c.fmt.short_ratio, 0)}</td><td>{pct(gb.short_ratio, 0)}</td></tr>
                <tr><td>그룹 우세 포맷</td><td>–</td><td>{gb.best_format === "long" ? "롱폼" : "쇼츠"}</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="panel" style={{ marginTop: 14 }}>
        <b>📆 분석 기간</b> <span className="small muted">({pf} ~ {pt})</span>
        <PeriodPicker value={per} onChange={setPer} />
      </div>

      <h3>🎞 영상 분석</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>지표</th><th>이 채널</th><th>카테고리 평균</th></tr></thead>
          <tbody>
            <tr><td>영상 수</td><td>{pStats?.n ?? 0}</td><td>–</td></tr>
            <tr><td>평균 조회</td><td>{n(pStats?.avg)}</td><td>{n(c.video_stats.category?.avg_views)}</td></tr>
            <tr><td>좋아요율</td><td>{pct(pStats?.like, 2)}</td><td>{pct(c.video_stats.category?.like_rate, 2)}</td></tr>
            <tr><td>댓글율</td><td>{pct(pStats?.cm, 3)}</td><td>{pct(c.video_stats.category?.comment_rate, 3)}</td></tr>
          </tbody>
        </table>
      </div>

      <h3>📅 일별 변화</h3>
      {c.daily.length === 0 ? (
        <EmptyState compact icon="📅" title="2일째 데이터부터 표시돼요" hint="내일 수집이 완료되면 일별 증감이 표시됩니다." />
      ) : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>날짜</th><th>구독 변화</th><th>구독자</th><th>조회 변화</th></tr></thead>
            <tbody>
              {c.daily.filter((r) => inP(r.d)).map((r) => (
                <tr key={r.d}><td>{r.d.slice(5)}</td><td className={delta(r.ds)}>{sign(r.ds)}</td><td>{n(r.subs)}</td><td className={delta(r.dv)}>{sign(r.dv)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h3>📈 추이 · 예측</h3>
      <div className="filters"><Seg value={metric} onChange={setMetric} options={[["subs", "구독자"], ["views", "총 조회수"]]} /></div>
      <LineChart series={[{ name: "실측", color: "var(--accent)", points: hist }, ...(fcPts.length ? [{ name: "모델 예측", color: "var(--hot-fg)", points: fcPts, dashed: true }] : [])]} />
      {fc ? (
        <p className="small">
          모델 예측 <Est kind="예측" formula={F.forecast ?? ""} />: 30일 <b>{n(fc.forecast["30"])}</b> · 90일 {n(fc.forecast["90"])} · 365일 {n(fc.forecast["365"])}
          {metric === "subs" && <> · 10만 {ms(c.milestones["100000"], f.subs, 1e5)} · 100만 {ms(c.milestones["1000000"], f.subs, 1e6)}</>}
        </p>
      ) : (
        <p className="small muted">예측은 일별 데이터 7일 이상부터 계산합니다 (현재 {f.days_hist}일).</p>
      )}

      <h3>🏅 투명 등급 {c.grade.score ?? "–"}점</h3>
      <div className="parts">
        {GRADE_AXES.map((a) => {
          const v = c.grade.parts[a.key];
          return (
            <div key={a.key} className="part">
              <span className="part-name">{a.label}</span>
              <span className="part-bar"><span style={{ width: v == null ? 0 : `${(v / a.max) * 100}%` }} /></span>
              <span className="part-val">{v ?? "–"}/{a.max}</span>
            </div>
          );
        })}
      </div>

      <h3>🧩 업로드 시간 히트맵 (KST)</h3>
      <Heatmap heat={c.fmt.heat} />

      <h3>🎬 영상 목록</h3>
      <div className="filters"><Seg value={vsort} onChange={setVsort} options={[["mx", "배수 순"], ["views", "조회수 TOP"], ["recent", "최신 순"]]} /></div>
      {sortedVids.length === 0 ? (
        <EmptyState compact icon="🎬" title="수집된 영상이 아직 없어요" hint="다음 자동 수집 때 채널의 최근 영상을 불러옵니다." />
      ) : (
        sortedVids.slice(0, 15).map((v) => <VideoCard key={v.id} v={v} groups={s?.groups} />)
      )}

      <h3>🧭 유사 채널</h3>
      {c.similar.length === 0 ? (
        <EmptyState compact icon="🧭" title="비슷한 규모의 채널을 찾지 못했어요" hint="카테고리 표본이 더 모이면 자동으로 추천합니다." />
      ) : (
        <ol className="rank-list">
          {c.similar.map((x) => (
            <li key={x.id} className="rank-row">
              {x.th ? <img src={safeHref(x.th)} alt="" className="avatar" loading="lazy" /> : <span className="avatar" />}
              <div className="grow">
                <a href={`#/ch/${encodeURIComponent(x.id)}`} className="vtitle">{x.t ?? x.id}</a>
                <div className="small muted">구독 {n(x.subs)} · 평균 조회 {n(x.avg)}</div>
                <div className="row-actions"><a className="btn small" href={`#/compare?add=${encodeURIComponent(x.id)}`}>비교 담기</a></div>
              </div>
              <span className={`grade g-${x.gr ?? "na"}`}>{x.gr ?? "–"}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
export default ChannelPage;
