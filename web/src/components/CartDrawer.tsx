import { useState } from "react";
import { useCart } from "../hooks/useCart";
import { useData } from "../hooks/useData";
import type { Summary } from "../api";
import { DEFAULT_GROUPS } from "../lib/constants";
import { buildBatchCueIssue, copyToClipboard } from "../lib/issues";

export function CartDrawer() {
  const { items, open, setOpen, remove, setGroup, clear } = useCart();
  const [summary] = useData<Summary>("summary.json");
  const [toast, setToast] = useState<string>("");
  const groups = summary?.groups?.length ? summary.groups : DEFAULT_GROUPS;
  const issue = buildBatchCueIssue(items);

  if (!open) return null;

  const onSubmit = async (e: React.MouseEvent<HTMLAnchorElement>) => {
    if (items.length === 0) {
      e.preventDefault();
      return;
    }
    if (issue.tooLong) {
      const ok = await copyToClipboard(issue.body);
      setToast(ok ? "본문이 7KB를 넘어 클립보드에 복사했어요. GitHub 화면에서 Ctrl+V 로 붙여넣으세요." : "클립보드 복사 실패 — 아래 [본문 복사] 버튼을 눌러 주세요.");
    } else {
      setToast("GitHub Issue 화면이 열렸습니다. 초록 Create 버튼을 누르면 일괄 Cue 가 기록돼요.");
    }
  };

  const onCopyJson = async () => {
    const ok = await copyToClipboard(issue.body);
    setToast(ok ? "일괄 Cue 본문을 클립보드에 복사했어요." : "복사에 실패했어요.");
  };

  return (
    <>
      <div className="scrim show" onClick={() => setOpen(false)} />
      <aside className="cart-drawer" aria-label="일괄 Cue 바구니">
        <div className="cart-head">
          <h3>🧺 일괄 Cue 바구니 ({items.length})</h3>
          <button type="button" className="btn ghost small" onClick={() => setOpen(false)} aria-label="바구니 닫기">✕ 닫기</button>
        </div>
        <p className="small muted">여러 소재를 한 번에 담아 GitHub Issue 1회 제출로 일괄 생산 큐에 넣어요.</p>
        {toast && <div className="banner small">{toast}</div>}
        {items.length === 0 ? (
          <div className="empty-card compact">
            <div className="empty-title">아직 담은 소재가 없어요</div>
            <p className="small muted">생산 큐·급상승·해외·트렌드 카드에서 [+ 바구니]를 눌러 보세요.</p>
          </div>
        ) : (
          <ul className="cart-list">
            {items.map((it) => (
              <li key={it.id} className="cart-item">
                <div className="cart-title">{it.title}</div>
                <div className="small muted">{it.channel} · {it.recipe}</div>
                <div className="cart-controls">
                  <select
                    aria-label={`${it.title} 채널 그룹`}
                    value={it.group}
                    onChange={(e) => setGroup(it.id, e.target.value)}
                  >
                    <option value="">그룹 미지정</option>
                    {groups.map((g) => <option key={g} value={g}>{g}</option>)}
                  </select>
                  <button type="button" className="btn ghost small" onClick={() => remove(it.id)}>삭제</button>
                </div>
              </li>
            ))}
          </ul>
        )}
        <div className="cart-foot">
          <a
            className={`btn cue wide ${items.length === 0 ? "disabled" : ""}`}
            href={items.length ? issue.url : undefined}
            target="_blank"
            rel="noreferrer"
            onClick={onSubmit}
            data-testid="batch-cue-link"
          >
            🎬 {items.length}건 일괄 Cue (Issue 1회)
          </a>
          <div className="row-actions">
            <button type="button" className="btn small" disabled={items.length === 0} onClick={onCopyJson}>📋 본문 복사</button>
            <button type="button" className="btn ghost small" disabled={items.length === 0} onClick={clear}>비우기</button>
          </div>
          {issue.tooLong && items.length > 0 && (
            <div className="small warn">⚠️ 본문({issue.byteLength}B)이 URL 한도(7KB)를 초과해 자동 클립보드 복사로 전환됩니다.</div>
          )}
        </div>
      </aside>
    </>
  );
}
