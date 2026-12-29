import { useState } from "react";
import { load, type PackagesData, type Pkg, type PkgDetail } from "../api";
import { useData } from "../hooks/useData";
import { REPO, STEPS } from "../lib/constants";
import { copyToClipboard } from "../lib/issues";
import { isRecord, readJson, writeJson } from "../lib/storage";
import { EmptyState, Loading } from "../components/EmptyState";
import { Seg } from "../components/VideoCard";

type StepMap = Record<string, boolean[]>;
type PreviewTab = "script" | "titles" | "factcheck" | "shorts" | "brief";

function loadSteps(): StepMap {
  const v2 = readJson<StepMap>("ccs.steps.v2", {}, isRecord as (v: unknown) => v is StepMap);
  if (Object.keys(v2).length > 0) return v2;
  // 구 정수형(ccs.steps) 호환 마이그레이션
  const legacy = readJson<Record<string, number>>("ccs.steps", {}, isRecord as (v: unknown) => v is Record<string, number>);
  const migrated: StepMap = {};
  for (const [k, cnt] of Object.entries(legacy)) {
    if (typeof cnt === "number" && Number.isFinite(cnt)) {
      migrated[k] = STEPS.map((_, idx) => idx < cnt);
    }
  }
  return migrated;
}

export function PackagesPage() {
  const [d, e] = useData<PackagesData>("packages.json");
  const [tab, setTab] = useState<"active" | "waiting" | "done">("active");
  const [steps, setSteps] = useState<StepMap>(loadSteps);
  const [openDir, setOpenDir] = useState<string | null>(null);
  const [detailCache, setDetailCache] = useState<Record<string, PkgDetail>>({});
  const [previewTab, setPreviewTab] = useState<PreviewTab>("script");
  const [toast, setToast] = useState("");

  if (!d) return <Loading err={e} />;

  const ghTree = `https://github.com/${REPO}/tree/main/`;
  const matchedIds = new Set(d.items.map((p) => p.source_id).filter(Boolean) as string[]);

  const arrOf = (dir: string): boolean[] => {
    const cur = steps[dir];
    return Array.isArray(cur) && cur.length === STEPS.length ? cur : STEPS.map(() => false);
  };
  const toggleStep = (dir: string, idx: number) => {
    const cur = arrOf(dir);
    const nextArr = cur.map((v, i) => (i === idx ? !v : v));
    const nx = { ...steps, [dir]: nextArr };
    setSteps(nx);
    writeJson("ccs.steps.v2", nx);
  };

  const isDone = (p: Pkg) => arrOf(p.dir)[STEPS.length - 1];
  const activeItems = d.items.filter((p) => !isDone(p)).slice().reverse();
  const doneItems = d.items.filter((p) => isDone(p)).slice().reverse();
  const waiting = d.queue.filter((q) => {
    if (q.status === "패키지완료") return false;
    if (matchedIds.has(q.id)) return false;
    return !d.items.some((p) => p.dir.includes(q.id));
  });

  const flash = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2800);
  };

  const openPreview = async (p: Pkg) => {
    if (openDir === p.dir) {
      setOpenDir(null);
      return;
    }
    setOpenDir(p.dir);
    setPreviewTab("script");
    if (p.detail_file && !detailCache[p.dir]) {
      try {
        const res = await load<PkgDetail>(p.detail_file);
        setDetailCache((m) => ({ ...m, [p.dir]: res }));
      } catch {
        flash("상세 파일 미리보기를 불러오지 못했어요.");
      }
    }
  };

  const copyPrompt = async (p: Pkg) => {
    const prompt = `CCS Studio 패키지 렌더 작업 지시\n- 패키지 경로: ${p.dir}\n- 제목: ${p.title ?? p.dir}\n- 채널: ${p.channel ?? "미지정"}\n- 예상 길이: 약 ${Math.round((p.secs ?? 0) / 60)}분 / B롤 ${p.shots}샷\n\n1) factcheck.md 의 [확인 필요] 항목 검증\n2) script.md 톤 다듬기 및 TTS 생성\n3) storyboard.json 기준 B롤·키프레임(Strict I2V) 준비\n4) 최종 16:9 본편 및 shorts.md 쇼츠 렌더링 후 QC`;
    const ok = await copyToClipboard(prompt);
    flash(ok ? "로컬 CC 렌더 지시어를 복사했어요." : "복사에 실패했어요.");
  };

  const copyText = async (txt: string, label: string) => {
    const ok = await copyToClipboard(txt);
    flash(ok ? `${label} 복사 완료!` : "복사에 실패했어요.");
  };

  const renderList = (list: Pkg[], emptyTitle: string) => {
    if (list.length === 0) {
      return <EmptyState compact icon="📦" title={emptyTitle} hint="생산 큐에서 소재를 Cue 하면 패키지가 자동으로 준비됩니다." ctaLabel="생산 큐 가기" ctaHref="#/queue" />;
    }
    return list.map((p) => {
      const checked = arrOf(p.dir);
      const det = detailCache[p.dir];
      const activeText =
        previewTab === "script" ? det?.script
          : previewTab === "titles" ? det?.titles
          : previewTab === "factcheck" ? det?.factcheck
          : previewTab === "shorts" ? det?.shorts
          : det?.brief;
      return (
        <article key={p.dir} className="vcard">
          <b className="vtitle">{p.title ?? p.dir}</b>
          <div className="small muted">
            {p.channel || "그룹 미지정"} · 약 {Math.round((p.secs ?? 0) / 60)}분 · B롤 {p.shots}샷
            {p.has_shorts ? " · 쇼츠 포함" : ""} · {p.auto ? "🤖 자동" : "✍️ 수동"} · {p.date}
          </div>

          {/* 독립 7단계 체크박스 */}
          <div className="step-grid" role="group" aria-label="7단계 체크리스트">
            {STEPS.map((label, i) => (
              <label key={label} className={`step-chip ${checked[i] ? "on" : ""}`}>
                <input
                  type="checkbox"
                  checked={checked[i]}
                  onChange={() => toggleStep(p.dir, i)}
                  data-testid={`pkg-step-${i}`}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          {/* A/B 테스트 3세트 후보 카드 (신규 #2) */}
          {p.ab_sets && p.ab_sets.length > 0 && (
            <details className="small ab-details">
              <summary>🎨 썸네일·제목 A/B 3세트 보기</summary>
              <div className="ab-grid">
                {p.ab_sets.map((ab, idx) => (
                  <div key={idx} className="ab-card">
                    <span className="chip">{ab.strategy}</span>
                    <div className="ab-title">{ab.title}</div>
                    {ab.thumb_text && <div className="small muted">썸네일: <b>{ab.thumb_text}</b></div>}
                    <button
                      type="button"
                      className="btn ghost small"
                      onClick={() => copyText(`${ab.title}\n썸네일: ${ab.thumb_text}`, `A/B 세트 ${idx + 1}`)}
                    >
                      📋 세트 복사
                    </button>
                  </div>
                ))}
              </div>
            </details>
          )}

          <div className="row-actions">
            <button type="button" className="btn small" onClick={() => openPreview(p)} data-testid="pkg-preview-btn">
              {openDir === p.dir ? "미리보기 닫기" : "👁 미리보기·복사"}
            </button>
            <button type="button" className="btn small" onClick={() => copyPrompt(p)}>📋 CC 렌더 지시어</button>
            <a className="btn small" href={ghTree + p.dir} target="_blank" rel="noreferrer">📂 GitHub 파일</a>
            <a className="btn small cue" href={`#/blog?pkg=${encodeURIComponent(p.dir)}`}>✍️ 블로그 변환</a>
          </div>

          {openDir === p.dir && (
            <div className="preview-box" data-testid="pkg-preview-box">
              <div className="filters">
                <Seg
                  value={previewTab}
                  onChange={setPreviewTab}
                  options={[
                    ["script", "대본"],
                    ["titles", "제목·A/B"],
                    ["factcheck", "팩트체크"],
                    ["shorts", "쇼츠"],
                    ["brief", "브리프"],
                  ]}
                />
                {activeText && (
                  <button type="button" className="btn small" onClick={() => copyText(activeText, previewTab)}>
                    📋 전체 복사
                  </button>
                )}
              </div>
              {!det ? (
                <p className="small muted">{p.detail_file ? "불러오는 중…" : "미리보기 JSON 이 아직 생성되지 않았습니다. GitHub 파일 열기를 이용해 주세요."}</p>
              ) : activeText ? (
                <pre className="preview-pre">{activeText}</pre>
              ) : (
                <p className="small muted">이 패키지에는 해당 파일이 없습니다.</p>
              )}
            </div>
          )}
        </article>
      );
    });
  };

  return (
    <section>
      <h2>📦 생산 패키지 <span className="muted small">진행중 {activeItems.length} · 대기 {waiting.length} · 완료 {doneItems.length}</span></h2>
      {toast && <div className="banner small">{toast}</div>}
      <div className="filters">
        <Seg
          value={tab}
          onChange={setTab}
          options={[
            ["active", `진행중 (${activeItems.length})`],
            ["waiting", `대기 Cue (${waiting.length})`],
            ["done", `완료 (${doneItems.length})`],
          ]}
        />
      </div>
      {tab === "active" && renderList(activeItems, "진행 중인 패키지가 없어요")}
      {tab === "done" && renderList(doneItems, "아직 공개 완료 처리된 패키지가 없어요")}
      {tab === "waiting" && (
        waiting.length === 0 ? (
          <EmptyState compact icon="⏳" title="패키지 대기 중인 Cue 가 없어요" hint="모든 Cue 항목이 패키지화되었거나 아직 큐에 담긴 항목이 없습니다." />
        ) : (
          <ul className="rank-list">
            {waiting.map((q) => (
              <li key={q.id} className="rank-row">
                <span className="badge">#{q.issue || "–"}</span>
                <div className="grow">
                  <div className="vtitle">{q.title}</div>
                  <div className="small muted">{q.group || "그룹 미지정"} · 상태: {q.status}</div>
                </div>
              </li>
            ))}
          </ul>
        )
      )}
    </section>
  );
}
export default PackagesPage;
