import { useState } from "react";
import type { Queue, Summary } from "../api";
import { useData } from "../hooks/useData";
import { EmptyState, Loading } from "../components/EmptyState";
import { VideoCard } from "../components/VideoCard";

export function QueuePage() {
  const [q, e] = useData<Queue>("queue.json");
  const [s] = useData<Summary>("summary.json");
  const [showArch, setShowArch] = useState(false);

  if (!q) return <Loading err={e} />;
  return (
    <>
      {s?.mode === "fixture" && <div className="banner">🧪 fixture(예시 데이터) 모드입니다. 실제 수집이 돌면 자동으로 바뀝니다.</div>}
      <section>
        <h2>🎯 오늘의 생산 큐 후보 <span className="muted small">{q.date}</span></h2>
        <p className="small muted">
          100점 환산 점수 상위 3건(그룹 다양성 우선 · AI 부적합 자동 강등). [+ 바구니]로 여러 건을 담아 Issue 1회로 일괄 Cue 할 수 있어요.
        </p>
        {q.top3.length === 0 ? (
          <EmptyState icon="🎬" title="오늘은 기준을 넘는 후보가 없어요" hint="내일 06:17 자동 수집 후 갱신됩니다. 급상승 영상 탭에서 직접 담아 보세요." ctaLabel="급상승 영상 보기" ctaHref="#/surge" />
        ) : (
          q.top3.map((v, i) => (
            <VideoCard key={v.id} v={v} detail bench={v.g ? q.bench?.[v.g] : undefined} groups={s?.groups} rankBadge={<span className="badge">{i + 1}</span>} />
          ))
        )}
      </section>

      <section>
        <h2>🗂 판정 대기 카드 <span className="muted small">{q.pending.length}건</span></h2>
        {q.pending.length === 0 ? (
          <EmptyState compact icon="🗂" title="추가 대기 카드가 없어요" hint="해외 레퍼런스나 트렌드에서 새 소재를 발굴해 보세요." ctaLabel="트렌드 보기" ctaHref="#/trend" />
        ) : (
          q.pending.map((v) => (
            <VideoCard key={v.id} v={v} bench={v.g ? q.bench?.[v.g] : undefined} groups={s?.groups} />
          ))
        )}
      </section>

      <section style={{ marginTop: 14 }}>
        <button type="button" className="btn ghost" onClick={() => setShowArch(!showArch)}>
          📦 자동 보관 {q.archived.length}건 {showArch ? "접기" : "보기"}
        </button>
        {showArch && (
          q.archived.length === 0
            ? <EmptyState compact icon="📦" title="자동 보관된 카드가 없어요" hint="7일 동안 판정하지 않은 카드가 이곳으로 이동됩니다." />
            : q.archived.map((v) => <VideoCard key={v.id} v={v} groups={s?.groups} />)
        )}
      </section>
    </>
  );
}
export default QueuePage;
