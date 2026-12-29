import { useState } from "react";
import type { Summary, Trends } from "../api";
import { useData } from "../hooks/useData";
import { useCart } from "../hooks/useCart";
import { issueUrl } from "../lib/issues";
import { safeHref } from "../lib/url";
import { EmptyState, Loading } from "../components/EmptyState";
import { Seg } from "../components/VideoCard";

type GItem = {
  kw: string;
  traffic: string | null;
  pub: string | null;
  news: { title: string; url: string; source: string }[];
  plan: { group: string | null; titles: string[]; hook: string; outline: string[]; life: string; blog_angle?: string; risk?: string; by: string };
};

export function TrendPage() {
  const [src, setSrc] = useState<"yt" | "google">("google");
  return (
    <>
      <div className="filters" style={{ marginTop: 14 }}>
        <Seg value={src} onChange={setSrc} options={[["google", "🔎 구글 급상승 → 기획안"], ["yt", "▶ 유튜브 차트 키워드"]]} />
      </div>
      {src === "google" ? <GoogleTrends /> : <YtTrends />}
    </>
  );
}

function GoogleTrends() {
  const [d, e] = useData<{ date: string; items: GItem[] }>("gtrends.json");
  const { add, remove, has } = useCart();
  if (e) return <EmptyState icon="🔎" title="구글 트렌드 데이터가 아직 없어요" hint="매일 06:17 자동 수집 후 표시됩니다." />;
  if (!d) return <Loading />;
  if (d.items.length === 0) return <EmptyState compact icon="🔎" title="오늘 급상승 검색어가 없어요" hint="내일 자동 수집을 기다려 주세요." />;
  return (
    <section>
      <h2>🔎 구글 급상승 검색어 <span className="muted small">{d.date}</span></h2>
      <p className="small muted">출처: Google Trends 공식 RSS · 기획안: {d.items[0]?.plan.by ?? "–"}</p>
      {d.items.map((it) => {
        const cid = `gt:${it.kw}`;
        const inCart = has(cid);
        return (
          <article key={it.kw} className="vcard">
            <div className="vcard-top">
              <span className="badge">🔥</span>
              <div className="vcard-meta">
                <b className="vtitle">{it.kw}</b>
                <div className="small muted">검색 {it.traffic ?? "–"} · → {it.plan.group ?? "매핑 없음"} · {it.plan.life}</div>
                <ul className="small reasons-plain">
                  {it.news.map((nw, i) => {
                    const href = safeHref(nw.url);
                    return (
                      <li key={`${nw.url}-${i}`}>
                        {href ? <a href={href} target="_blank" rel="noreferrer">{nw.title}</a> : nw.title}{" "}
                        <span className="muted">{nw.source}</span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </div>
            <details className="small">
              <summary>📝 콘텐츠 기획안 보기</summary>
              <p><b>제목 후보</b></p>
              <ol>{it.plan.titles.map((t) => <li key={t}>{t}</li>)}</ol>
              <p><b>첫 3초</b> {it.plan.hook}</p>
              <p><b>구성</b></p>
              <ol>{it.plan.outline.map((t) => <li key={t}>{t}</li>)}</ol>
              {it.plan.blog_angle && <p><b>블로그 각도</b> {it.plan.blog_angle}</p>}
              {it.plan.risk && <p className="warn">⚠️ {it.plan.risk}</p>}
            </details>
            <div className="row-actions">
              <a className="btn small cue" target="_blank" rel="noreferrer" href={issueUrl("queue", { id: cid, title: `구글트렌드 기획: ${it.kw}`, channel: "구글 트렌드", group: it.plan.group ?? "", recipe: "R2" }, `구글트렌드 기획: ${it.kw}`)}>🎬 Cue</a>
              <button
                type="button"
                className={`btn small ${inCart ? "is-on" : ""}`}
                onClick={() => (inCart ? remove(cid) : add({ id: cid, title: `구글트렌드: ${it.kw}`, channel: "구글 트렌드", group: it.plan.group ?? "", recipe: "R2" }))}
              >
                {inCart ? "✓ 담김" : "+ 바구니"}
              </button>
              <a className="btn small" href={`#/blog?kw=${encodeURIComponent(it.kw)}`}>✍️ 블로그 글로</a>
            </div>
          </article>
        );
      })}
    </section>
  );
}

function YtTrends() {
  const [d, e] = useData<Trends>("trends.json");
  const [s] = useData<Summary>("summary.json");
  const [mode, setMode] = useState<"rising" | "frequent">("rising");
  const { add, remove, has } = useCart();
  if (!d) return <Loading err={e} />;
  const list = mode === "rising" && d.has_prev ? d.rising : d.frequent;
  const max = Math.max(1, ...list.map((x) => x.n));
  return (
    <section>
      <h2>📈 주제 트렌드 <span className="muted small">{d.window[0]} ~ {d.window[1]}</span></h2>
      <p className="small muted">{d.formula}</p>
      <div className="filters"><Seg value={mode} onChange={setMode} options={[["rising", "🚀 급부상"], ["frequent", "🔁 많이 나온"]]} /></div>
      {mode === "rising" && !d.has_prev && <div className="banner small">지난주 데이터가 7일 이상 쌓이면 급부상 순위가 켜집니다. 지금은 빈도 순입니다.</div>}
      {list.length === 0 ? (
        <EmptyState compact icon="📈" title="아직 집계된 키워드가 없어요" hint="국내 인기 차트 수집이 누적되면 자동으로 표시됩니다." />
      ) : (
        <ol className="rank-list">
          {list.map((k, i) => {
            const cid = `kw:${k.kw}`;
            const inCart = has(cid);
            return (
              <li key={k.kw} className="rank-row">
                <span className="badge">{i + 1}</span>
                <div className="grow">
                  <b>{k.kw}</b> <span className="small muted">{k.n}편{k.growth ? ` · 지난주 ${k.prev}편 → ${k.growth}배` : ""}</span>
                  <div className="part"><span className="part-bar wide"><span style={{ width: `${(k.n / max) * 100}%` }} /></span></div>
                  <ul className="small reasons-plain">
                    {k.examples.map((x) => (
                      <li key={x.id}><a href={safeHref(`https://www.youtube.com/watch?v=${x.id}`)} target="_blank" rel="noreferrer">{x.t}</a></li>
                    ))}
                  </ul>
                  <div className="row-actions">
                    <a className="btn small cue" target="_blank" rel="noreferrer" href={issueUrl("queue", { id: cid, title: `키워드 기획: ${k.kw}`, channel: "키워드", group: s?.groups[0] ?? "", recipe: "R2" }, `키워드 기획: ${k.kw}`)}>▶ 큐로</a>
                    <button
                      type="button"
                      className={`btn small ${inCart ? "is-on" : ""}`}
                      onClick={() => (inCart ? remove(cid) : add({ id: cid, title: `키워드: ${k.kw}`, channel: "키워드", group: "", recipe: "R2" }))}
                    >
                      {inCart ? "✓ 담김" : "+ 바구니"}
                    </button>
                    <a className="btn small" target="_blank" rel="noreferrer" href={safeHref(`https://www.youtube.com/results?search_query=${encodeURIComponent(k.kw)}`)}>유튜브</a>
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
export default TrendPage;
