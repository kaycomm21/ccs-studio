import type { Queue, VCard } from "../api";
import { useData } from "../hooks/useData";
import { n } from "../fmt";
import { safeHref } from "../lib/url";
import { EmptyState, Loading } from "../components/EmptyState";

type HomeData = {
  date: string;
  chart_long: VCard[];
  chart_short: VCard[];
  top24: VCard[];
  explode: VCard[];
  subs_rise: { id: string; t: string | null; th: string | null; subs: number | null; gain: number; rate: number | null; win: string }[];
  views_rise: { id: string; t: string | null; th: string | null; subs: number | null; gain: number }[];
};

function VList({ items, val }: { items: VCard[]; val: (v: VCard) => string }) {
  if (items.length === 0) {
    return <EmptyState compact icon="📭" title="표시할 영상이 없어요" hint="매일 06:17 국내 인기 차트 수집 후 표시됩니다." />;
  }
  return (
    <>
      {items.slice(0, 10).map((v, i) => (
        <div key={v.id} className="mini">
          <span className="no">{i + 1}</span>
          {v.th ? <img src={safeHref(v.th)} alt="" loading="lazy" /> : <span className="ph" />}
          <div className="tx">
            <a href={safeHref(`https://www.youtube.com/watch?v=${v.id}`)} target="_blank" rel="noreferrer">{v.t}</a>
            <a className="small muted" href={`#/ch/${encodeURIComponent(v.c)}`} style={{ fontWeight: 400 }}>{v.ct}</a>
          </div>
          <span className="val">{val(v)}</span>
        </div>
      ))}
    </>
  );
}

export function HomeBoardPage() {
  const [d, e] = useData<HomeData>("home.json");
  const [q] = useData<Queue>("queue.json");
  if (!d) return <Loading err={e} />;
  return (
    <>
      <div className="hero">
        <h2>🏠 유튜브 홈 <span className="muted small">{d.date} · 국내 격리 기준</span></h2>
        <p className="small muted">해외 차트 및 자동생성 음원(- Topic)을 제외한 국내 인기 동향입니다.</p>
        {q && q.top3.length > 0 && (
          <div className="row-actions">
            <a className="btn cue" href="#/queue">🎯 오늘의 생산 큐 후보 {q.top3.length}건 보기</a>
          </div>
        )}
      </div>
      <div className="board three">
        <section className="panel"><h3>🌐 인기 차트 (롱폼) <a href="#/chart">더보기</a></h3><VList items={d.chart_long} val={(v) => n(v.v)} /></section>
        <section className="panel"><h3>📱 인기 쇼츠 <a href="#/chart">더보기</a></h3><VList items={d.chart_short} val={(v) => n(v.v)} /></section>
        <section className="panel"><h3>⚡ 24h 최다 조회 증가 <a href="#/surge">더보기</a></h3><VList items={d.top24} val={(v) => "+" + n(v.v24)} /></section>
        <section className="panel">
          <h3>📈 구독자 급상승 <a href="#/rank">더보기</a></h3>
          {d.subs_rise.length === 0 ? (
            <EmptyState compact icon="📈" title="2일째 데이터부터 표시돼요" hint="채널 일별 스냅샷이 쌓이면 자동으로 순위가 나옵니다." />
          ) : d.subs_rise.slice(0, 10).map((r, i) => (
            <div key={r.id} className="mini">
              <span className="no">{i + 1}</span>
              {r.th ? <img className="round" src={safeHref(r.th)} alt="" loading="lazy" /> : <span className="ph" />}
              <div className="tx"><a href={`#/ch/${encodeURIComponent(r.id)}`}>{r.t}</a><span className="small muted">구독 {n(r.subs)}</span></div>
              <span className="val up">+{n(r.gain)} <small>({r.win})</small></span>
            </div>
          ))}
        </section>
        <section className="panel">
          <h3>👀 하루 조회 증가</h3>
          {d.views_rise.length === 0 ? (
            <EmptyState compact icon="👀" title="2일째 데이터부터 표시돼요" hint="어제와 오늘 조회수 차이가 계산되면 나타납니다." />
          ) : d.views_rise.slice(0, 10).map((r, i) => (
            <div key={r.id} className="mini">
              <span className="no">{i + 1}</span>
              {r.th ? <img className="round" src={safeHref(r.th)} alt="" loading="lazy" /> : <span className="ph" />}
              <div className="tx"><a href={`#/ch/${encodeURIComponent(r.id)}`}>{r.t}</a><span className="small muted">구독 {n(r.subs)}</span></div>
              <span className="val">+{n(r.gain)}</span>
            </div>
          ))}
        </section>
        <section className="panel">
          <h3>💥 이번 주 10배 터짐 <a href="#/surge">더보기</a></h3>
          <VList items={d.explode} val={(v) => `${v.mx?.toFixed(0) ?? 0}×`} />
        </section>
      </div>
    </>
  );
}
export default HomeBoardPage;
