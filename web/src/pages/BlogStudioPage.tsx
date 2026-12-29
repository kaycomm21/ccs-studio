import { useEffect, useState } from "react";
import { buildIssueWithFallback, copyToClipboard, escapeFenceJson } from "../lib/issues";
import { readString, writeString } from "../lib/storage";
import { splitHash } from "../lib/url";
import { Seg } from "../components/VideoCard";

export function BlogStudioPage({ pkg }: { pkg?: string }) {
  const [, qs] = splitHash(location.hash);
  const init = new URLSearchParams(qs);
  const [mode, setMode] = useState<"keyword" | "rewrite">(pkg ? "rewrite" : "keyword");
  const [kw, setKw] = useState(init.get("kw") ?? "");
  const [draft, setDraft] = useState("");
  const [yt, setYt] = useState("");
  const [ch, setCh] = useState(() => readString("ccs.channel", ""));
  const [len, setLen] = useState(2500);
  const [tone, setTone] = useState("친근한 전문가");
  const [wp, setWp] = useState(true);
  const [nv, setNv] = useState(true);
  const [toast, setToast] = useState("");

  useEffect(() => {
    writeString("ccs.channel", ch);
  }, [ch]);

  const platforms = [wp && "wordpress", nv && "naver"].filter(Boolean) as string[];
  const cfg = {
    action: "blog",
    mode,
    package: pkg || null,
    keyword: kw,
    youtube: yt || null,
    channel_url: ch || null,
    length: len,
    tone,
    platforms,
  };
  const body = [
    "<!-- radar-blog: 아래 JSON 블록은 수정하지 마세요 -->",
    "```json",
    escapeFenceJson(cfg),
    "```",
    "",
    "## 초안",
    draft,
    "",
    "<!-- 사진: 이 줄 아래에 사진 파일을 끌어다 놓으세요 -->",
    "",
  ].join("\n");

  const title = `[블로그] ${mode === "keyword" ? (kw.trim() || "새 글") : (draft.trim().slice(0, 30) || "초안 다듬기")}`;
  const built = buildIssueWithFallback(title, body, "blog");
  const hasPlatform = platforms.length > 0;
  const ok = hasPlatform && (Boolean(pkg) || (mode === "keyword" ? kw.trim().length > 0 : draft.trim().length > 10));

  const onRequest = async (e: React.MouseEvent<HTMLAnchorElement>) => {
    if (!ok) {
      e.preventDefault();
      setToast(!hasPlatform ? "워드프레스 또는 네이버 중 최소 1개 플랫폼을 선택하세요." : "키워드 또는 초안(10자 이상)을 입력하세요.");
      return;
    }
    if (built.tooLong) {
      const copied = await copyToClipboard(built.body);
      setToast(
        copied
          ? `본문(${built.byteLength}B)이 7KB를 초과해 전체 본문을 클립보드에 복사했어요! 열린 Issue 본문에 Ctrl+V 로 붙여넣으세요.`
          : "클립보드 자동 복사에 실패했습니다. 아래 [전체 본문 복사] 버튼을 눌러 주세요.",
      );
    } else {
      setToast("GitHub Issue 화면이 열렸습니다. Create 버튼을 누르면 30일 보관용 Artifact로 글이 생성돼요.");
    }
  };

  return (
    <section>
      <h2>✍️ 글공방 <span className="muted small">워드프레스 · 네이버 투트랙</span></h2>
      {pkg && <div className="banner small">📦 생산 패키지 대본을 블로그 글로 변환합니다: <code>{pkg}</code></div>}
      {toast && <div className="banner small" data-testid="blog-toast">{toast}</div>}
      <div className="filters">
        <Seg value={mode} onChange={setMode} options={[["keyword", "🔑 키워드로 글쓰기"], ["rewrite", "📝 초안 → 블로그 글"]]} />
      </div>
      <div className="panel calc-grid">
        <label>
          {mode === "keyword" ? "핵심 키워드" : "참고 키워드 (선택)"}
          <input value={kw} onChange={(e) => setKw(e.target.value)} placeholder="예: 금리 인상 대출 갈아타기" />
        </label>
        <label>
          분량
          <select value={len} onChange={(e) => setLen(Number(e.target.value))}>
            <option value={1500}>짧게 (1,500자)</option>
            <option value={2500}>보통 (2,500자)</option>
            <option value={4000}>길게 (4,000자)</option>
          </select>
        </label>
        <label style={{ gridColumn: "1 / -1" }}>
          {mode === "rewrite" ? "막 쓴 초안 (한글 800자+ 입력 시 자동 클립보드 Fallback)" : "메모 (선택)"}
          <textarea
            rows={8}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="생각나는 대로 적으세요"
            data-testid="blog-draft"
          />
        </label>
        <label>
          톤
          <select value={tone} onChange={(e) => setTone(e.target.value)}>
            {["친근한 전문가", "차분한 정보형", "현장 경험담", "리뷰형"].map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label>
          연결할 유튜브 영상 주소
          <input value={yt} onChange={(e) => setYt(e.target.value)} placeholder="https://youtu.be/..." />
        </label>
        <label>
          내 채널 주소 (기기 저장)
          <input value={ch} onChange={(e) => setCh(e.target.value)} placeholder="https://www.youtube.com/@channel" />
        </label>
        <div className="check-row">
          <label className="check-label"><input type="checkbox" checked={wp} onChange={(e) => setWp(e.target.checked)} /> 워드프레스</label>
          <label className="check-label"><input type="checkbox" checked={nv} onChange={(e) => setNv(e.target.checked)} /> 네이버</label>
        </div>
      </div>

      {!hasPlatform && <p className="small warn">⚠️ 발행할 플랫폼(워드프레스/네이버)을 최소 1개 선택해야 합니다.</p>}
      {built.tooLong && (
        <p className="small warn" data-testid="blog-toolong">
          ⚠️ 요청 URL 크기({built.byteLength.toLocaleString()}B)가 7KB를 초과했습니다. 버튼 클릭 시 본문 전체가 클립보드에 자동 복사됩니다.
        </p>
      )}

      <a
        className={`btn cue wide ${ok ? "" : "disabled"}`}
        href={ok ? built.url : undefined}
        target="_blank"
        rel="noreferrer"
        onClick={onRequest}
        data-testid="blog-submit-link"
      >
        ✍️ 글 만들기 요청{built.tooLong ? " (클립보드 복사 + 짧은 Issue)" : ""}
      </a>
      <button
        type="button"
        className="btn small"
        onClick={async () => {
          const copied = await copyToClipboard(built.body);
          setToast(copied ? "전체 요청 본문을 클립보드에 복사했어요." : "복사에 실패했어요.");
        }}
      >
        📋 전체 본문 수동 복사
      </button>

      <div className="panel small" style={{ marginTop: 12 }}>
        <b>🔒 비공개 보호</b> — 블로그 초안은 공개 저장소에 커밋하지 않고 GitHub Actions Artifact(30일 보관)로 생성됩니다.<br />
        <b>✅ 발행 원칙</b> — 생성된 글의 <code>[✍️ 직접 경험 한 줄]</code> 2곳을 직접 채운 뒤 발행하세요.
      </div>
    </section>
  );
}
export default BlogStudioPage;
