export const n = (x: number | null | undefined): string => {
  if (x === null || x === undefined || !Number.isFinite(x)) return "–";
  const a = Math.abs(x);
  if (a >= 1e8) return (x / 1e8).toFixed(1).replace(/\.0$/, "") + "억";
  if (a >= 1e4) return (x / 1e4).toFixed(a >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "만";
  return Math.round(x).toLocaleString("ko-KR");
};

export const won = (x: number | null | undefined): string => {
  if (x === null || x === undefined || !Number.isFinite(x)) return "–";
  return n(x) + "원";
};

export const maskedWon = (x: number | null | undefined, masked: boolean): string =>
  masked ? "••••원" : won(x);

export const pct = (x: number | null | undefined, d = 1): string =>
  x === null || x === undefined || !Number.isFinite(x) ? "–" : (x * 100).toFixed(d) + "%";

export const dur = (s: number | null | undefined): string => {
  if (s === null || s === undefined || !Number.isFinite(s) || s < 0) return "0:00";
  const sec = Math.floor(s);
  return sec >= 3600
    ? `${Math.floor(sec / 3600)}:${String(Math.floor((sec % 3600) / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`
    : `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
};

export const LABELS: Record<string, string> = { fire: "🔥 조회수 터짐", money: "💰 수익화 터짐", issue: "📣 이슈화" };
export const RECIPES: Record<string, string> = { R1: "포맷 이식", R2: "주제 이식", R3: "각도 반전", R4: "시리즈화", R5: "롱폼↔쇼츠", R6: "해외→한국" };
