import { useEffect, useState } from "react";
import type { Summary } from "../api";
import { useData } from "../hooks/useData";
import { n } from "../fmt";
import { DEFAULT_GROUPS } from "../lib/constants";
import { issueUrlAnalyze } from "../lib/issues";
import { EmptyState, Loading } from "../components/EmptyState";

type SearchRow = [string, string | null, string | null, number | null, string | null];

export function SearchPage({ q: initial }: { q: string }) {
  const [idx, e] = useData<SearchRow[]>("search.json");
  const [s] = useData<Summary>("summary.json");
  const [q, setQ] = useState(initial);
  const [g, setG] = useState("");

  // 헤더 검색바 재검색 시 동기화 (A-16)
  useEffect(() => {
    setQ(initial);
  }, [initial]);

  useEffect(() => {
    const h = `#/search?q=${encodeURIComponent(q)}`;
    if (location.hash !== h && location.hash.startsWith("#/search")) {
      history.replaceState(null, "", h);
    }
  }, [q]);

  if (!idx) return <Loading err={e} />;
  const groups = s?.groups?.length ? s.groups : DEFAULT_GROUPS;
  const k = q.trim().toLowerCase().replace(/^@/, "");
  const hits = k.length === 0
    ? []
    : idx.filter((r) =>
        (r[1] ?? "").toLowerCase().includes(k) ||
        (r[2] ?? "").toLowerCase().replace(/^@/, "").includes(k) ||
        r[0].toLowerCase() === k,
      ).slice(0, 30);

  return (
    <section>
      <h2>🔍 채널 검색 · 분석</h2>
      <div className="search">
        <input autoFocus value={q} onChange={(x) => setQ(x.target.value)} placeholder="채널 이름 · @핸들 · 유튜브 주소" aria-label="채널 검색" />
      </div>
      <p className="small muted">추적 중인 {idx.length.toLocaleString()}개 채널에서 즉시 검색합니다.</p>

      {k.length === 0 && (
        <EmptyState compact icon="🔍" title="찾고 싶은 채널을 입력해 보세요" hint="채널 이름·@핸들·유튜브 주소로 검색하거나 새 채널 분석을 요청할 수 있습니다." />
      )}

      {hits.length > 0 && (
        <ol className="rank-list">
          {hits.map((r) => (
            <li key={r[0]} className="rank-row">
              <div className="grow">
                <a className="vtitle" href={`#/ch/${encodeURIComponent(r[0])}`}>{r[1] ?? r[0]}</a>
                <div className="small muted">{r[2] ?? ""} · 구독 {n(r[3])} · {r[4] ?? "그룹 미지정"}</div>
              </div>
              <a className="btn small" href={`#/ch/${encodeURIComponent(r[0])}`}>분석 보기</a>
            </li>
          ))}
        </ol>
      )}

      {k.length > 0 && (
        <div className="vcard">
          <b>{hits.length === 0 ? "추적 중인 채널에 없습니다." : "찾는 채널이 목록에 없나요?"}</b>
          <p className="small">URL·@핸들 요청은 약 3유닛, 이름 검색은 100유닛(일 20회 한도)을 사용합니다.</p>
          <div className="filters">
            <select value={g} onChange={(x) => setG(x.target.value)} aria-label="내 채널 그룹">
              <option value="">내 채널 그룹(선택)</option>
              {groups.map((x) => <option key={x}>{x}</option>)}
            </select>
          </div>
          <a className="btn cue wide" href={issueUrlAnalyze(q.trim(), g)} target="_blank" rel="noreferrer">
            🔍 "{q.trim()}" 분석 요청
          </a>
        </div>
      )}
    </section>
  );
}
export default SearchPage;
