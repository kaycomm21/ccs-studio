export function EmptyState({
  icon = "📭",
  title,
  hint,
  ctaLabel,
  ctaHref,
  onCta,
  compact = false,
}: {
  icon?: string;
  title: string;
  hint?: string;
  ctaLabel?: string;
  ctaHref?: string;
  onCta?: () => void;
  compact?: boolean;
}) {
  return (
    <div className={`empty-card ${compact ? "compact" : ""}`}>
      <div className="empty-ic" aria-hidden="true">{icon}</div>
      <div className="empty-title">{title}</div>
      {hint && <p className="small muted">{hint}</p>}
      {ctaLabel && ctaHref && <a className="btn small" href={ctaHref}>{ctaLabel}</a>}
      {ctaLabel && onCta && !ctaHref && (
        <button type="button" className="btn small" onClick={onCta}>{ctaLabel}</button>
      )}
    </div>
  );
}

export function Loading({ err, retry }: { err?: string; retry?: () => void }) {
  if (err) {
    return (
      <EmptyState
        icon="⚠️"
        title="데이터를 불러오지 못했어요"
        hint={`원인: ${err} · 매일 06:17 자동 수집 후 다시 확인하거나 새로고침해 보세요.`}
        ctaLabel={retry ? "다시 시도" : "관제탑으로"}
        ctaHref={retry ? undefined : "#/"}
        onCta={retry}
      />
    );
  }
  return <EmptyState compact icon="⏳" title="데이터를 불러오는 중이에요" hint="잠시만 기다려 주세요." />;
}
