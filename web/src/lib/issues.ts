// GitHub Issue URL 생성기 (코드펜스 백틱 이스케이프 + 7KB 초과 클립보드 Fallback + 일괄 배열 지원)
import { REPO } from "./constants";

export type VerdictAction = "queue" | "hold" | "drop" | "exclude_channel";
export const ACTION_LABEL: Record<VerdictAction, string> = {
  queue: "생산큐",
  hold: "보류",
  drop: "폐기",
  exclude_channel: "채널제외",
};

const MAX_ISSUE_URL_BYTES = 7000;

export function escapeFenceJson(obj: unknown): string {
  // 문자열 내부 ``` 가 Issue 본문 정규식 경계를 깨뜨리지 않도록 유니코드 이스케이프
  return JSON.stringify(obj).replace(/```/g, "\\u0060\\u0060\\u0060");
}

export function issueUrl(
  action: VerdictAction,
  payload: Record<string, string | null | undefined>,
  title: string,
): string {
  const body = [
    "<!-- radar-verdict: 아래 JSON 블록은 수정하지 마세요. 메모는 맨 아래에 적으면 됩니다. -->",
    "```json",
    escapeFenceJson({ action, ...payload }),
    "```",
    "",
    "메모: ",
  ].join("\n");
  const q = new URLSearchParams({
    title: `[${ACTION_LABEL[action]}] ${title}`.slice(0, 120),
    body,
    labels: "verdict",
  });
  return `https://github.com/${REPO}/issues/new?${q.toString()}`;
}

export function issueUrlAnalyze(q: string, group: string): string {
  const body = [
    "<!-- radar-analyze: 아래 JSON 블록은 수정하지 마세요 -->",
    "```json",
    escapeFenceJson({ action: "analyze", q, group: group || null }),
    "```",
  ].join("\n");
  return `https://github.com/${REPO}/issues/new?${new URLSearchParams({ title: `[채널분석] ${q}`.slice(0, 100), body }).toString()}`;
}

export type IssueBuildResult = {
  url: string;
  body: string;
  tooLong: boolean;
  byteLength: number;
};

export function buildIssueWithFallback(
  title: string,
  body: string,
  labels?: string,
): IssueBuildResult {
  const params = new URLSearchParams({ title: title.slice(0, 120), body });
  if (labels) params.set("labels", labels);
  const fullUrl = `https://github.com/${REPO}/issues/new?${params.toString()}`;
  const byteLength = new TextEncoder().encode(fullUrl).length;
  if (byteLength <= MAX_ISSUE_URL_BYTES) {
    return { url: fullUrl, body, tooLong: false, byteLength };
  }
  const shortParams = new URLSearchParams({
    title: title.slice(0, 120),
    body: "<!-- 본문이 URL 한도를 초과하여 클립보드에 자동 복사되었습니다. 이 문구를 지우고 Ctrl+V 로 붙여넣으세요. -->\n",
  });
  if (labels) shortParams.set("labels", labels);
  return {
    url: `https://github.com/${REPO}/issues/new?${shortParams.toString()}`,
    body,
    tooLong: true,
    byteLength,
  };
}

export type CartCuePayload = {
  id: string;
  title: string;
  channel: string;
  group: string;
  recipe: string;
};

export function buildBatchCueIssue(items: CartCuePayload[]): IssueBuildResult {
  const arr = items.map((it) => ({
    action: "queue",
    id: it.id,
    title: it.title,
    channel: it.channel,
    group: it.group,
    recipe: it.recipe || "R2",
  }));
  const body = [
    "<!-- radar-verdict: 일괄 Cue JSON 배열입니다. 수정하지 마세요. -->",
    "```json",
    escapeFenceJson(arr),
    "```",
    "",
    "메모: ",
  ].join("\n");
  const title = arr.length === 1 ? `[생산큐] ${arr[0].title}` : `[일괄큐] ${arr.length}건 생산 큐 등록`;
  return buildIssueWithFallback(title, body, "verdict");
}

export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // 폴백 시도
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(ta);
    return ok;
  } catch {
    return false;
  }
}
