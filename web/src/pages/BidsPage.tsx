import { useState } from "react";
import type { Bid } from "../api";
import { useData } from "../hooks/useData";
import { won } from "../fmt";
import { REPO } from "../lib/constants";
import { issueUrl } from "../lib/issues";
import { safeHref } from "../lib/url";
import { EmptyState, Loading } from "../components/EmptyState";

export function BidsPage() {
  const [d, e] = useData<{ date: string; mode: string; items: Bid[]; formula: string }>("bids.json");
  const [pk] = useData<{ proposals: { dir: string; name: string }[] }>("packages.json");
  const [home, setHome] = useState(false);
  const [nego, setNego] = useState(false);

  if (e) return <EmptyState icon="🏛" title="입찰 데이터가 아직 없어요" hint="매일 06:17 자동 수집 후 표시됩니다." />;
  if (!d) return <Loading />;

  const list = d.items.filter((b) => (!home || b.parts.region === 25) && (!nego || b.method.includes("협상")));

  return (
    <section>
      <h2>🏛 입찰레이더 <span className="muted small">{d.date} · {list.length}건</span></h2>
      {d.mode === "fixture" && (
        <div className="banner small">
          🧪 예시 데이터입니다. 공공데이터포털 <b>조달청_나라장터 입찰공고정보서비스</b> Decoding 키를 Secret <code>DATA_GO_KR_KEY</code> 로 등록하면 실공고로 전환됩니다.
        </div>
      )}
      <p className="small muted">{d.formula}</p>
      <div className="filters">
        <button type="button" className={`chip chip-btn ${home ? "on" : ""}`} onClick={() => setHome(!home)}>📍 대구·경북만</button>
        <button type="button" className={`chip chip-btn ${nego ? "on" : ""}`} onClick={() => setNego(!nego)}>📝 협상계약만</button>
      </div>
      {list.length === 0 ? (
        <EmptyState compact icon="🔎" title="조건에 맞는 공고가 없어요" hint="필터를 해제하거나 내일 자동 수집 결과를 확인해 보세요." />
      ) : (
        list.map((b) => {
          const safeUrl = safeHref(b.url);
          const matchedProp = pk?.proposals.find((p) => p.dir.includes(b.no));
          return (
            <article key={b.no} className="vcard">
              <div className="vcard-top">
                <span className={`grade ${b.score >= 70 ? "g-A" : b.score >= 50 ? "g-B" : "g-C"}`}>{b.score}</span>
                <div className="vcard-meta">
                  {d.mode === "fixture" && <span className="chip">🧪 예시</span>}
                  {safeUrl ? (
                    <a className="vtitle" href={safeUrl} target="_blank" rel="noreferrer">{b.name}</a>
                  ) : (
                    <span className="vtitle">{b.name}</span>
                  )}
                  <div className="small muted">
                    {b.org}{b.demand && b.demand !== b.org ? ` · 수요 ${b.demand}` : ""} · {b.method || "계약방식 미상"}
                  </div>
                  <div className="small">
                    예산 <b>{b.budget ? won(b.budget) : "–"}</b> · 마감{" "}
                    <b className={b.dleft !== null && b.dleft <= 5 ? "hot" : ""}>
                      {b.close?.slice(0, 16) ?? "–"} (D-{b.dleft ?? "?"})
                    </b>
                  </div>
                  <div className="chips">{b.why.map((w) => <span key={w} className="chip">{w}</span>)}</div>
                </div>
              </div>
              <div className="row-actions">
                {matchedProp ? (
                  <a className="btn small" href={`https://github.com/${REPO}/tree/main/${matchedProp.dir}`} target="_blank" rel="noreferrer">📄 제안서 초안</a>
                ) : (
                  <a className="btn small cue" target="_blank" rel="noreferrer" href={issueUrl("queue", { id: `bid:${b.no}`, title: b.name, channel: b.org, group: "입찰", recipe: "제안" }, `[입찰] ${b.name}`)}>🎬 제안서 Cue</a>
                )}
                {safeUrl && <a className="btn small" href={safeUrl} target="_blank" rel="noreferrer">나라장터 원문</a>}
              </div>
            </article>
          );
        })
      )}
    </section>
  );
}
export default BidsPage;
