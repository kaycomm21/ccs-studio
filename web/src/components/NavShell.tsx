import { useEffect, useState, type ReactNode } from "react";
import { useCart } from "../hooks/useCart";
import { CartDrawer } from "./CartDrawer";

type NavItem = [href: string, ic: string, label: string, shortLabel?: string];

export const CORE_TABS: NavItem[] = [
  ["#/", "🎯", "관제탑", "관제탑"],
  ["#/queue", "🎬", "생산 큐", "큐"],
  ["#/packages", "📦", "패키지", "패키지"],
  ["#/blog", "✍️", "글공방", "글공방"],
  ["#/bids", "🏛", "입찰", "입찰"],
];

export const MORE_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "발굴 (6)",
    items: [
      ["#/yt", "🏠", "유튜브 홈"],
      ["#/surge", "🚀", "급상승 영상"],
      ["#/chart", "🌐", "인기 차트"],
      ["#/rank", "🏆", "채널 순위"],
      ["#/overseas", "🌍", "해외 레퍼런스"],
      ["#/trend", "📈", "트렌드 (유튜브·구글)"],
    ],
  },
  {
    title: "도구 (3)",
    items: [
      ["#/search", "🔍", "채널 검색"],
      ["#/compare", "⚖️", "채널 비교"],
      ["#/calc", "💰", "수익 계산기"],
    ],
  },
  {
    title: "공방·정의 (2)",
    items: [
      ["#/kids", "🐷", "부자아이 공방"],
      ["#/about", "📐", "지표 정의"],
    ],
  },
];

export function NavShell({
  activeHash,
  children,
}: {
  activeHash: string;
  children: ReactNode;
}) {
  const { items: cartItems, setOpen: setCartOpen } = useCart();
  const [moreOpen, setMoreOpen] = useState(false);

  const normalized =
    activeHash === "#/cockpit" ? "#/"
      : activeHash.startsWith("#/ch/") ? "#/rank"
      : activeHash;
  const isCoreActive = CORE_TABS.some(([href]) => href === normalized);

  useEffect(() => {
    setMoreOpen(false);
  }, [activeHash]);

  return (
    <div className="shell">
      <aside className="side" aria-label="주 메뉴">
        <a href="#/" className="brand">
          🎨 CCS
          <small className="brand-sub">Creative Craft Studio</small>
        </a>
        <nav>
          <div className="nav-section">핵심</div>
          {CORE_TABS.map(([href, ic, label]) => (
            <a key={href} href={href} className={normalized === href ? "on" : ""}>
              <span>{ic}</span>{label}
            </a>
          ))}
          {MORE_GROUPS.map((grp) => (
            <div key={grp.title}>
              <div className="nav-section">{grp.title}</div>
              {grp.items.map(([href, ic, label]) => (
                <a key={href} href={href} className={normalized === href ? "on" : ""}>
                  <span>{ic}</span>{label}
                </a>
              ))}
            </div>
          ))}
        </nav>
        <div className="side-foot small muted">매일 06:17 자동 갱신</div>
      </aside>

      <div className="body">
        <header className="top">
          <a href="#/" className="mobile-brand" aria-label="CCS 관제탑">CCS</a>
          <form
            className="hsearch"
            onSubmit={(e) => {
              e.preventDefault();
              const input = e.currentTarget.elements.namedItem("q") as HTMLInputElement;
              location.hash = `#/search?q=${encodeURIComponent(input.value)}`;
            }}
          >
            <input name="q" placeholder="🔍 채널 · @핸들 · 유튜브 주소" aria-label="채널 검색" />
          </form>
          <button
            type="button"
            className="btn cart-trigger"
            onClick={() => setCartOpen(true)}
            aria-label={`일괄 Cue 바구니 (${cartItems.length}건)`}
            data-testid="cart-trigger"
          >
            🧺 <span className="cart-count">{cartItems.length}</span>
          </button>
        </header>

        <main>{children}</main>
      </div>

      {/* 모바일 <900px 하단 고정 5+1 탭바 */}
      <nav className="bottom-tabs" aria-label="모바일 하단 메뉴">
        {CORE_TABS.map(([href, ic, label, shortLabel]) => (
          <a
            key={href}
            href={href}
            className={`btab ${normalized === href ? "on" : ""}`}
            aria-label={label}
          >
            <span className="btab-ic">{ic}</span>
            <span className="btab-lbl">{shortLabel ?? label}</span>
          </a>
        ))}
        <button
          type="button"
          className={`btab ${!isCoreActive || moreOpen ? "on" : ""}`}
          onClick={() => setMoreOpen(!moreOpen)}
          aria-expanded={moreOpen}
          aria-label="더보기 메뉴"
          data-testid="more-tab-btn"
        >
          <span className="btab-ic">⋯</span>
          <span className="btab-lbl">더보기</span>
        </button>
      </nav>

      {moreOpen && (
        <>
          <div className="scrim show" onClick={() => setMoreOpen(false)} />
          <div className="more-sheet" role="dialog" aria-label="전체 메뉴 더보기" data-testid="more-sheet">
            <div className="more-head">
              <b>전체 메뉴</b>
              <button type="button" className="btn ghost small" onClick={() => setMoreOpen(false)}>✕ 닫기</button>
            </div>
            {MORE_GROUPS.map((grp) => (
              <div key={grp.title} className="more-group">
                <div className="nav-section">{grp.title}</div>
                <div className="more-grid">
                  {grp.items.map(([href, ic, label]) => (
                    <a
                      key={href}
                      href={href}
                      className={`more-link ${normalized === href ? "on" : ""}`}
                      onClick={() => setMoreOpen(false)}
                    >
                      <span>{ic}</span> {label}
                    </a>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <CartDrawer />
    </div>
  );
}
