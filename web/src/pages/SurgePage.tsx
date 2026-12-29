import { useState } from "react";
import type { Summary, VCard } from "../api";
import { useData } from "../hooks/useData";
import { EmptyState, Loading } from "../components/EmptyState";
import { Seg, VideoCard } from "../components/VideoCard";

export function SurgePage() {
  const [d, e] = useData<{ date: string; items: VCard[] }>("surging.json");
  const [s] = useData<Summary>("summary.json");
  const [min, setMin] = useState<"3" | "10">("3");
  const [fmt, setFmt] = useState<"all" | "long" | "short">("all");
  const [scope, setScope] = useState<"kr" | "overseas" | "all">("kr");
  const [hideNews, setHideNews] = useState(true);

  if (!d) return <Loading err={e} />;
  const items = d.items.filter((v) => {
    if ((v.mx ?? 0) < Number(min)) return false;
    if (fmt !== "all" && (fmt === "short") !== Boolean(v.sh)) return false;
    const rs = v.region_scope ?? (v.cc === "KR" || v.lang === "ko" ? "kr" : "overseas");
    if (scope !== "all" && rs !== scope) return false;
    if (hideNews && v.is_news_clip) return false;
    return true;
  });

  return (
    <section>
      <h2>🚀 급상승 영상 (최근 14일) <span className="muted small">{items.length}건</span></h2>
      <p className="small muted">{s?.formulas.surge_rank ?? s?.formulas.outlier}</p>
      <div className="filters">
        <Seg value={scope} onChange={setScope} options={[["kr", "🇰🇷 국내"], ["overseas", "🌍 해외"], ["all", "전체"]]} />
        <Seg value={min} onChange={setMin} options={[["3", "🔥 3배↑"], ["10", "💥 10배↑"]]} />
        <Seg value={fmt} onChange={setFmt} options={[["all", "전체"], ["long", "롱폼"], ["short", "쇼츠"]]} />
        <button
          type="button"
          className={`chip chip-btn ${hideNews ? "on" : ""}`}
          onClick={() => setHideNews(!hideNews)}
          data-testid="news-filter-toggle"
        >
          📰 뉴스 클립 {hideNews ? "숨김 중" : "포함 중"}
        </button>
      </div>
      {items.length === 0 ? (
        <EmptyState compact icon="🚀" title="조건에 맞는 급상승 영상이 없어요" hint="뉴스 클립 숨김을 끄거나 [전체] 탭으로 넓혀 확인해 보세요." />
      ) : (
        items.slice(0, 100).map((v) => <VideoCard key={v.id} v={v} groups={s?.groups} />)
      )}
    </section>
  );
}
export default SurgePage;
