import { useState } from "react";
import type { VCard } from "../api";
import { useData } from "../hooks/useData";
import { useCart } from "../hooks/useCart";
import { n } from "../fmt";
import { issueUrl } from "../lib/issues";
import { safeHref } from "../lib/url";
import { EmptyState, Loading } from "../components/EmptyState";
import { Seg } from "../components/VideoCard";

type LocPlan = { ko_title_meaning?: string; why_hit?: string; group?: string | null; ko_titles?: string[]; ko_angle?: string; fit?: number };

export function OverseasPage() {
  const [d, e] = useData<{ date: string; charts: Record<string, { name: string; long: VCard[]; short: VCard[] }>; plans: Record<string, LocPlan> }>("overseas.json");
  const [key, setKey] = useState("US:0");
  const [fmt, setFmt] = useState<"long" | "short">("long");
  const { add, remove, has } = useCart();

  if (e) return <EmptyState icon="🌍" title="해외 차트 데이터가 아직 없어요" hint="매일 06:17 자동 수집 후 표시됩니다." />;
  if (!d) return <Loading />;
  const chartKeys = Object.keys(d.charts);
  if (chartKeys.length === 0) return <EmptyState compact icon="🌍" title="수집된 해외 차트가 없어요" hint="내일 자동 수집 결과를 확인해 주세요." />;
  const ch = d.charts[key] ?? d.charts[chartKeys[0]];
  const all = (ch?.[fmt] ?? []).filter((v) => !(v.cc === "KR" || v.lang === "ko"));
  const fitOf = (v: VCard) => d.plans[v.id]?.fit ?? -1;
  const list = all.filter((v) => v.cat !== "10" && fitOf(v) !== 0).sort((a, b) => fitOf(b) - fitOf(a));
  const hidden = all.length - list.length;

  return (
    <section>
      <h2>🌍 해외 레퍼런스 → 한국화 <span className="muted small">{d.date}</span></h2>
      <p className="small muted">주제와 공식만 차용해 한국 맥락으로 재기획(R6). 원본 번역·짜깁기 금지.</p>
      <div className="chips">
        {Object.entries(d.charts).map(([k, v]) => (
          <button key={k} type="button" className={`chip chip-btn ${key === k ? "on" : ""}`} onClick={() => setKey(k)}>{v.name}</button>
        ))}
      </div>
      <div className="filters"><Seg value={fmt} onChange={setFmt} options={[["long", "롱폼"], ["short", "쇼츠"]]} /></div>
      {hidden > 0 && <p className="small muted">음악·적합도 0점 {hidden}건 숨김</p>}
      {list.length === 0 ? (
        <EmptyState compact icon="🌍" title="조건에 맞는 해외 영상이 없어요" hint="다른 국가 또는 포맷을 선택해 보세요." />
      ) : (
        list.map((v, i) => {
          const pl = d.plans[v.id];
          const inCart = has(v.id);
          return (
            <article key={v.id} className="vcard">
              <div className="vcard-top">
                <span className="badge">{i + 1}</span>
                {v.th ? <img src={safeHref(v.th)} alt="" className="thumb" loading="lazy" /> : <div className="thumb" />}
                <div className="vcard-meta">
                  <a className="vtitle" href={safeHref(`https://www.youtube.com/watch?v=${v.id}`)} target="_blank" rel="noreferrer">{v.t}</a>
                  <div className="small muted">{v.ct} · 조회 {n(v.v)}{v.v24 ? ` · 24h +${n(v.v24)}` : ""}</div>
                  {pl && <div className="small"><b>뜻</b> {pl.ko_title_meaning} · <b>이유</b> {pl.why_hit}</div>}
                </div>
              </div>
              {pl && (
                <details className="small" open>
                  <summary>🤖 한국화 기획안 → {pl.group ?? "매핑 없음"} (적합 {pl.fit ?? "–"}/10)</summary>
                  <ol>{(pl.ko_titles ?? []).map((t) => <li key={t}>{t}</li>)}</ol>
                  <p>{pl.ko_angle}</p>
                </details>
              )}
              <div className="row-actions">
                <a className="btn small cue" target="_blank" rel="noreferrer" href={issueUrl("queue", { id: v.id, title: v.t, channel: v.ct, group: pl?.group ?? "", recipe: "R6" }, `[한국화] ${pl?.ko_titles?.[0] ?? v.t}`)}>
                  🎬 Cue (한국화)
                </a>
                <button
                  type="button"
                  className={`btn small ${inCart ? "is-on" : ""}`}
                  onClick={() => (inCart ? remove(v.id) : add({ id: v.id, title: v.t, channel: v.ct ?? v.c, group: pl?.group ?? "", recipe: "R6" }))}
                >
                  {inCart ? "✓ 담김" : "+ 바구니"}
                </button>
                <a className="btn small" href={`#/blog?kw=${encodeURIComponent(pl?.ko_titles?.[0] ?? v.t)}`}>✍️ 글공방</a>
              </div>
            </article>
          );
        })
      )}
    </section>
  );
}
export default OverseasPage;
