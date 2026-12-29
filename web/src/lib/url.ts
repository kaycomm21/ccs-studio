// URL 안전 검증 및 해시 파싱 유틸리티
const HTTP_RE = /^https?:\/\//i;

export function safeHref(raw: string | null | undefined): string | undefined {
  if (!raw) return undefined;
  const trimmed = raw.trim();
  if (!HTTP_RE.test(trimmed)) return undefined;
  try {
    return encodeURI(trimmed);
  } catch {
    return undefined;
  }
}

export function safeDecode(raw: string): string {
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export function splitHash(hash: string): [string, string] {
  const s = (hash || "#/").startsWith("#") ? hash.slice(1) : hash;
  const idx = s.indexOf("?");
  if (idx < 0) return [s || "/", ""];
  return [s.slice(0, idx) || "/", s.slice(idx + 1)];
}
