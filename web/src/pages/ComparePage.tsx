import { useEffect, useMemo, useState } from "react";
import { load, type ChannelDetail, type RankRow } from "../api";
import { useData } from "../hooks/useData";
import { LineChart, RadarChart } from "../charts";
import { n, pct, won } from "../fmt";
import { GRADE_AXES, SERIES_COLORS } from "../lib/constants";
import { isStringArray, readJson, writeJson } from "../lib/storage";
import { EmptyState } from "../components/EmptyState";
import { Seg } from "../components/VideoCard";

export function ComparePage({ ids: initial, add }: { ids: string[]; add?: string }) {
  const [rank] = useData<{ date: string; items: RankRow[] }>("rankings.json");
  const [ids, setIds] = useState<string[]>(() => {
    const stored = readJson<string[]>("radar.compare", [], isStringArray);
    const base = initial.length ? initial : stored;
    return Array.from(new Set([...base, ...(add ? [add] : [])])).slice(-4);
  });
  const [details, setDetails] = useState<Record<string, ChannelDetail>>({});
  const [qtext, setQ] = useState("");
  const [metric, setMetric] = useState<"subs" | "views">("subs");

  // 해시 쿼리 변경 시 상태 동기화 (A-19)
  const initialKey = initial.join(",");
  useEffect(() => {
    if (!initialKey && !add) return;
    setIds((prev) => {
      const base = initialKey ? initialKey.split(",").filter(Boolean) : prev;
      const merged = Array.from(new Set([...base, ...(add ? [add] : [])])).slice(-4);
      return merged.join(",") === prev.join(",") ? prev : merged;
    });
  }, [initialKey, add]);

  useEffect(() => {
    writeJson("radar.compare", ids);
    const h = `#/compare?ids=${ids.join(",")}`;
    if (location.hash !== h && location.hash.startsWith("#/compare")) {
      history.replaceState(null, "", h);
    }
  }, [ids]);

  useEffect(() => {
    ids.forEach((id) => {
      if (!details[id]) {
        load<ChannelDetail>(`channels/${id}.json`)
          .then((d) => setDetails((m) => ({ ...m, [id]: d })))
          .catch(() => undefined);
      }
    });
  }, [ids, details]);

  const matches = useMemo(
    () => (rank && qtext.length >= 1 ? rank.items.filter((r) => (r.t ?? "").toLowerCase().includes(qtext.toLowerCase()) && !ids.includes(r.id)).slice(0, 8) : []),
    [rank, qtext, ids],
  );
  const ds = ids.map((id) => details[id]).filter(Boolean);
  const idx = metric === "subs" ? 1 : 2;

  return (
    <section>
      <h2>⚖️ 채널 비교 <span className="muted small">최대 4채널</span></h2>
      <div className="chips">
        {ids.map((id, i) => (
          <span key={id} className="chip chip-sel">
            <i style={{ background: SERIES_COLORS[i % SERIES_COLORS.length] }} />
            {details[id]?.t ?? id}
            <button type="button" aria-label={`${details[id]?.t ?? id} 빼기`} onClick={() => setIds(ids.filter((x) => x !== id))}>✕</button>
          </span>
        ))}
      </div>
      {ids.length < 4 && (
        <div className="search">
          <input value={qtext} onChange={(e) => setQ(e.target.value)} placeholder="채널 이름으로 추가…" aria-label="채널 검색" />
          {matches.length > 0 && (
            <ul className="suggest">
              {matches.map((m) => (
                <li key={m.id}>
                  <button type="button" onClick={() => { setIds([...ids, m.id]); setQ(""); }}>
                    {m.t} <span className="muted small">{n(m.subs)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      {ds.length === 0 ? (
        <EmptyState icon="⚖️" title="비교할 채널을 추가해 보세요" hint="위 검색창이나 채널 순위 화면의 [비교 담기] 버튼으로 최대 4개까지 비교할 수 있어요." ctaLabel="채널 순위 가기" ctaHref="#/rank" />
      ) : (
        <>
          <h3>📈 추이 (첫날 = 100 지수화)</h3>
          <div className="filters"><Seg value={metric} onChange={setMetric} options={[["subs", "구독자"], ["views", "총 조회수"]]} /></div>
          <LineChart indexed series={ds.map((d) => ({ name: d.t ?? d.id, color: SERIES_COLORS[ids.indexOf(d.id) % SERIES_COLORS.length], points: d.hist.map((h) => ({ x: h[0], y: h[idx] as number | null })) }))} />
          <h3>🏅 등급 항목</h3>
          <RadarChart axes={GRADE_AXES} series={ds.map((d) => ({ name: d.t ?? d.id, color: SERIES_COLORS[ids.indexOf(d.id) % SERIES_COLORS.length], values: d.grade.parts }))} />
          <div className="table-wrap">
            <table>
              <thead><tr><th>채널</th><th>등급</th><th>구독</th><th>30일 성장</th><th>평균 조회</th><th>참여율</th><th>예상 월수익</th></tr></thead>
              <tbody>
                {ds.map((d) => (
                  <tr key={d.id}>
                    <td>{d.t}</td><td>{d.grade.letter ?? "–"} ({d.grade.score ?? "–"})</td><td>{n(d.f.subs)}</td>
                    <td>{pct(d.f.growth)}</td><td>{n(d.f.avg_views)}</td><td>{pct(d.f.engagement, 2)}</td>
                    <td>{won(d.f.rev[0])}~{won(d.f.rev[1])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
export default ComparePage;
