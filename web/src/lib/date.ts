// KST (UTC+9) 기준 날짜·월 계산
const KST_OFFSET_MS = 9 * 60 * 60 * 1000;

export function kstToday(): string {
  return new Date(Date.now() + KST_OFFSET_MS).toISOString().slice(0, 10);
}

export function kstMonth(): string {
  return kstToday().slice(0, 7);
}

export function addDays(iso: string, d: number): string {
  const t = new Date(iso + "T00:00:00Z");
  t.setUTCDate(t.getUTCDate() + d);
  return t.toISOString().slice(0, 10);
}

export function monthsBetween(targetIso: string): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(targetIso)) return null;
  const now = new Date(Date.now() + KST_OFFSET_MS);
  const [y, m] = targetIso.split("-").map(Number);
  return Math.max(0, (y - now.getUTCFullYear()) * 12 + (m - 1 - now.getUTCMonth()));
}
