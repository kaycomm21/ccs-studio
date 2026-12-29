// 공용 상수 (개인 목표 금액·기한·호칭 하드코딩 없음)
export const REPO = `kaycomm21/${
  (typeof location !== "undefined" && location.hostname.endsWith("github.io") && location.pathname.split("/")[1]) || "ccs-studio"
}`;

export const STEPS = ["팩트체크", "톤 다듬기", "TTS·렌더", "B롤", "QC", "비공개 업로드", "공개"];

export const STREAMS = [
  "유튜브 광고",
  "블로그(애드센스·애드포스트)",
  "행사 기획·연출(입찰·프리)",
  "크몽·숨고",
  "PPL·협찬",
  "교재·출판",
  "기타",
];

export const CONCEPTS: [string, string][] = [
  ["3-5", "돈은 물건과 바꾸는 약속"],
  ["3-5", "기다리면 더 좋은 것 (저축)"],
  ["3-5", "필요한 것과 갖고 싶은 것"],
  ["6-7", "용돈 나누기 (쓰기·모으기·나누기)"],
  ["6-7", "가격 비교하기"],
  ["8-10", "용돈 기입장"],
  ["8-10", "광고는 왜 사고 싶게 만들까"],
  ["11-13", "이자와 복리"],
  ["11-13", "회사의 주인이 된다는 것 (주식 기초)"],
];

export const GRADE_AXES = [
  { key: "growth", label: "성장률", max: 30 },
  { key: "efficiency", label: "조회효율", max: 25 },
  { key: "engagement", label: "참여율", max: 20 },
  { key: "consistency", label: "일관성", max: 15 },
  { key: "outlier_freq", label: "터짐빈도", max: 10 },
];

export const SERIES_COLORS = ["var(--accent)", "var(--hot-fg)", "var(--s3)", "var(--s4)"];

export const DEFAULT_GROUPS = [
  "경제적자유구역", "지혜의숲", "히스토리X", "음악플레이리스트", "레트로TV",
  "국뽕두그릇", "부자아이", "새시대유감", "깡통봇", "REDPANG", "패밀리로그", "웃GO", "진영논리",
];
