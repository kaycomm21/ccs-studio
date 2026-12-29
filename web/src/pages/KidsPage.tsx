import { useState } from "react";
import type { PackagesData } from "../api";
import { useData } from "../hooks/useData";
import { CONCEPTS, REPO } from "../lib/constants";
import { buildIssueWithFallback, escapeFenceJson } from "../lib/issues";
import { EmptyState } from "../components/EmptyState";

export function KidsPage() {
  const [concept, setConcept] = useState("기다리면 더 좋은 것 (저축)");
  const [age, setAge] = useState("3-5");
  const [pk] = useData<PackagesData>("packages.json");

  const body = [
    "<!-- radar-kids: 아래 JSON 블록은 수정하지 마세요 -->",
    "```json",
    escapeFenceJson({ action: "kids", concept, age }),
    "```",
  ].join("\n");
  const built = buildIssueWithFallback(`[부자아이] ${concept} (${age}세)`, body, "kids");

  return (
    <section>
      <h2>🐷 부자아이 공방 <span className="muted small">그림책·활동지·부모 가이드·쇼츠</span></h2>
      <div className="chips">
        {CONCEPTS.map(([a, c]) => (
          <button key={c} type="button" className={`chip chip-btn ${concept === c ? "on" : ""}`} onClick={() => { setConcept(c); setAge(a); }}>
            {a}세 · {c}
          </button>
        ))}
      </div>
      <div className="panel calc-grid">
        <label>금융 개념<input value={concept} onChange={(e) => setConcept(e.target.value)} /></label>
        <label>
          연령
          <select value={age} onChange={(e) => setAge(e.target.value)}>
            <option value="3-5">만 3~5세</option>
            <option value="6-7">만 6~7세</option>
            <option value="8-10">초등 저학년</option>
            <option value="11-13">초등 고학년</option>
          </select>
        </label>
      </div>
      <a className={`btn cue wide ${concept.trim() ? "" : "disabled"}`} href={concept.trim() ? built.url : undefined} target="_blank" rel="noreferrer">
        🐷 세트 만들기 요청
      </a>
      <p className="small muted">GitHub Create 후 1~2분 내 그림책 12장면·인쇄용 활동지·부모 가이드·쇼츠 대본이 생성됩니다.</p>

      <h3>📚 만든 세트</h3>
      {!pk?.kids?.length ? (
        <EmptyState compact icon="📚" title="아직 만든 부자아이 세트가 없어요" hint="위에서 금융 개념을 고르고 [세트 만들기 요청]을 눌러 보세요." />
      ) : (
        <ul className="rank-list">
          {pk.kids.map((k) => (
            <li key={k.dir} className="rank-row">
              <div className="grow">
                <a className="vtitle" href={`https://github.com/${REPO}/tree/main/${k.dir}`} target="_blank" rel="noreferrer">{k.title}</a>
                <div className="small muted">{k.age}세 · {k.concept}</div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
export default KidsPage;
