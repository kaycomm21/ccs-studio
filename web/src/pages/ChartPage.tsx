import { useState } from "react";
import type { Charts, Summary } from "../api";
import { useData } from "../hooks/useData";
import { EmptyState, Loading } from "../components/EmptyState";
import { Seg, VideoCard } from "../components/VideoCard";

export function ChartPage() {
  const [c, e] = useData<Charts>("charts.json");
  const [s] = useData<Summary>("summary.json");
  const [cat, setCat] = useState("0");
  const [fmt, setFmt] = useState<"long" | "short">("long");
  const [limit, setLimit] = useState(30);

  if (!c) return <Loading err={e} />;
  const items = c.charts[cat]?.[fmt] ?? [];

  return (
    <section>
      <h2>🌐 국내 인기 차트 <span className="muted small">{c.date}</span></h2>
      <div className="filters">
        <select value={cat} onChange={(x) => { setCat(x.target.value); setLimit(30); }} aria-label="카테고리">
          {Object.entries(c.categories).map(([k, v]) => (
            <option key={k} value={k} disabled={!c.charts[k]}>{v}{!c.charts[k] ? " (차트 없음)" : ""}</option>
          ))}
        </select>
        <Seg value={fmt} onChange={setFmt} options={[["long", "롱폼"], ["short", "쇼츠"]]} />
      </div>
      <div className="chips">
        {Object.entries(c.categories).filter(([k]) => c.charts[k]).map(([k, v]) => (
          <button key={k} type="button" className={`chip chip-btn ${cat === k ? "on" : ""}`} onClick={() => { setCat(k); setLimit(30); }}>
            {v}
          </button>
        ))}
      </div>
      <p className="small muted">해외 차트가 격리된 국내 인기 차트입니다. 해외 원본은 🌍 해외 레퍼런스를 확인하세요.</p>
      {items.length === 0 ? (
        <EmptyState compact icon="🌐" title="이 조건의 오늘 차트가 없어요" hint="다른 카테고리나 포맷(롱폼/쇼츠)을 선택해 보세요." />
      ) : (
        items.slice(0, limit).map((v) => (
          <VideoCard
            key={v.id}
            v={v}
            groups={s?.groups}
            rankBadge={
              <span className="badge rank">
                {v.rank}
                <small className={v.delta === null ? "new" : v.delta > 0 ? "up" : v.delta < 0 ? "down" : ""}>
                  {v.delta === null ? "NEW" : v.delta > 0 ? `▲${v.delta}` : v.delta < 0 ? `▼${-v.delta}` : "–"}
                </small>
              </span>
            }
          />
        ))
      )}
      {items.length > limit && (
        <button type="button" className="btn wide" onClick={() => setLimit(limit + 30)}>
          더 보기 ({items.length - limit})
        </button>
      )}
    </section>
  );
}
export default ChartPage;
