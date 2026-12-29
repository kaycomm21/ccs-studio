// 집계 JSON 타입과 로더. 파이썬 radar/export/ 출력과 1:1.
export type Score = {
  total: number;
  max: number;
  norm?: number;
  excluded: boolean;
  low_fit?: boolean;
  reasons: string[];
  parts: {
    burst: number;
    money: number;
    fit: number | null;
    replicable: number;
    life: number;
    policy: number;
    small_bonus?: number;
  };
};

export type Decision = {
  tier: "small_hit" | "small" | "mid" | "big" | null;
  ratio: number | null;
  eng: number | null;
  rev: [number, number] | null;
  ref: number;
  golden_h: number | null;
  archive_d: number | null;
};

export type VCard = {
  id: string;
  t: string;
  c: string;
  ct: string | null;
  pub: string;
  dur: number;
  sh: number;
  cat: string | null;
  v: number | null;
  lk: number | null;
  cm: number | null;
  th: string | null;
  mx: number | null;
  med: number | null;
  v24: number | null;
  rk: number | null;
  lb: string[];
  g: string | null;
  rule_g?: string | null;
  ai_g?: string | null;
  low_fit?: boolean;
  region_scope?: "kr" | "overseas";
  is_news_clip?: boolean;
  sc: Score;
  rc: [string, string];
  rpm: [number, number];
  src: string | null;
  ai?: { angle?: string; reason?: string; buzz_24h?: number } | null;
  lang?: string;
  cc?: string | null;
  subs?: number | null;
  dec?: Decision;
};

export type Bench = { n: number; views: number; eng: number; dur: number };
export type ChartItem = VCard & { rank: number; delta: number | null };
export type Queue = {
  date: string;
  top3: VCard[];
  pending: VCard[];
  archived: VCard[];
  decided: number;
  card_age: Record<string, string>;
  bench?: Record<string, Bench>;
};
export type Charts = {
  date: string;
  categories: Record<string, string>;
  charts: Record<string, { long: ChartItem[]; short: ChartItem[] }>;
};
export type VStats = { n: number; avg_views: number; like_rate: number | null; comment_rate: number | null };
export type GroupBenchmark = {
  group: string;
  sample_channels: number;
  sample_videos: number;
  optimal_dur_s: number;
  upload_interval_days: number | null;
  short_ratio: number;
  long_ratio: number;
  best_format: "long" | "short";
};
export type RankRow = {
  id: string;
  t: string | null;
  h?: string | null;
  cat?: string | null;
  pop?: number;
  g: string | null;
  src: string;
  th: string | null;
  subs: number | null;
  sg: number | null;
  sgr: number | null;
  vg: number | null;
  v30: number;
  avg: number | null;
  up30: number;
  gr: string | null;
  gs: number | null;
  fl: string[];
  rev: [number, number];
  top: { id: string; t: string; mx: number | null; rc: [string, string] } | null;
  dh: number;
};
export type Grade = { score: number | null; letter: string | null; coverage: number; parts: Record<string, number | null> };
export type Forecast = { alpha: number; beta: number; level: number; trend_per_day: number; forecast: Record<string, number> } | null;
export type ChannelDetail = {
  id: string;
  t: string | null;
  handle: string | null;
  g: string | null;
  src: string;
  th: string | null;
  country: string | null;
  hist: [string, number | null, number | null, number | null][];
  f: {
    subs: number | null; growth: number | null; sub_gain: number | null; view_gain: number | null; efficiency: number | null;
    engagement: number | null; consistency: number | null; outlier_freq: number | null; avg_views: number | null;
    views30_uploads: number; uploads30: number; rev: [number, number]; flags: string[]; days_hist: number; ppl: [number, number] | null;
  };
  ranks: { subs: number | null; pop: number | null; views30: number | null; cat: number | null; cat_n: number; n: number; cat_id: string | null };
  daily: { d: string; subs: number | null; ds: number | null; views: number | null; dv: number | null }[];
  video_stats: { mine: VStats | null; category: VStats | null };
  perf: { avg_views: number | null; group_median: number | null; category_median: number | null; group: string | null; category: string | null };
  group_benchmark?: GroupBenchmark | null;
  similar: { id: string; t: string | null; th: string | null; subs: number | null; avg: number | null; gr: string | null }[];
  rev_year: [number, number];
  top_videos: VCard[];
  grade: Grade;
  fc_subs: Forecast;
  fc_views: Forecast;
  milestones: Record<string, string | null>;
  fmt: {
    n: number; short_ratio: number | null; avg_dur: number; upload_interval_days?: number | null;
    title_len: number | null; title_num: number | null; title_q: number | null; heat: number[][];
  };
  videos: VCard[];
};
export type WeeklyReport = {
  date: string;
  window_7d: [string, string];
  verdicts_total: number;
  verdicts_7d: number;
  actions_total: Record<string, number>;
  actions_7d: Record<string, number>;
  queue_total: number;
  queue_packaged: number;
  packages_total: number;
  shown_30d: number;
  cue_30d: number;
  conversion_rate: number;
  drop_candidates: { category: string; shown: number; queued: number; rate: number }[];
};
export type CalibrationStatus = {
  active: boolean;
  pos: number;
  neg: number;
  min_samples: number;
  updated_at?: string | null;
};
export type Summary = {
  date: string;
  generated_at: string;
  mode: string;
  repo: string;
  counts: Record<string, number>;
  quota: { budget: number; today: number; by_endpoint: { endpoint: string; job: string; units: number; calls: number }[]; history: { date: string; u: number }[] };
  formulas: Record<string, string>;
  rpm: Record<string, [number, number]>;
  categories: Record<string, string>;
  groups: string[];
  seed_excluded: { group: string; q: string; channel: string | null; reason: string }[];
  calibration?: CalibrationStatus;
  weekly_report?: WeeklyReport;
  channel_benchmarks?: Record<string, GroupBenchmark>;
};
export type ABSet = { strategy: string; title: string; thumb_text: string };
export type Pkg = {
  dir: string;
  source_id?: string | null;
  detail_file?: string | null;
  title: string | null;
  channel: string | null;
  secs: number | null;
  shots: number;
  has_shorts: boolean;
  auto: boolean;
  date: string;
  ab_sets?: ABSet[];
  status?: string;
};
export type PkgDetail = {
  dir: string;
  source_id?: string | null;
  title: string | null;
  ab_sets?: ABSet[];
  script: string;
  titles: string;
  factcheck: string;
  shorts: string;
  brief: string;
  storyboard: { shots?: { shot: number; section: string; duration_s: number; broll_ko: string; prompt_en: string }[] };
  meta: Record<string, unknown>;
};
export type PackagesData = {
  date: string;
  items: Pkg[];
  proposals: { dir: string; name: string; org?: string; close?: string; budget?: number }[];
  kids: { dir: string; title: string; age: string; concept: string }[];
  queue: { id: string; title: string; group: string | null; status: string; issue: string }[];
};
export type Bid = {
  no: string; name: string; org: string | null; demand: string | null; budget: number | null;
  method: string; close: string | null; dleft: number | null; url: string; score: number;
  parts: Record<string, number>; why: string[]; matches: string[];
};
export type Trend = { kw: string; n: number; prev: number | null; growth: number | null; examples: { id: string; t: string }[] };
export type Trends = { date: string; window: [string, string]; has_prev: boolean; rising: Trend[]; frequent: Trend[]; formula: string };

const cache = new Map<string, Promise<unknown>>();
export function load<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    const base = import.meta.env.BASE_URL || "./";
    const p = fetch(`${base}data/${path}`)
      .then((r) => {
        if (!r.ok) throw new Error(`${path}: ${r.status}`);
        return r.json();
      })
      .catch((err) => {
        cache.delete(path);
        throw err;
      });
    cache.set(path, p);
  }
  return cache.get(path) as Promise<T>;
}
