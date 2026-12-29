import { Seg } from "./VideoCard";

export type Period = { key: string; from: string; to: string };

const PERIODS: [string, string, number][] = [
  ["7", "일주일", 7],
  ["30", "한달", 30],
  ["90", "분기", 90],
  ["180", "반기", 180],
  ["365", "1년", 365],
  ["custom", "직접", 0],
];

export function periodRange(p: Period, last: string, addDaysFn: (iso: string, d: number) => string): [string, string] {
  if (p.key === "custom") return [p.from || "2000-01-01", p.to || last];
  const days = PERIODS.find((x) => x[0] === p.key)?.[2] ?? 30;
  return [addDaysFn(last, -(days - 1)), last];
}

export function PeriodPicker({ value, onChange }: { value: Period; onChange: (p: Period) => void }) {
  return (
    <div className="period">
      <Seg value={value.key} onChange={(k) => onChange({ ...value, key: k })} options={PERIODS.map(([k, l]) => [k, l] as [string, string])} />
      {value.key === "custom" && (
        <div className="period-dates">
          <input type="date" value={value.from} onChange={(e) => onChange({ ...value, from: e.target.value })} aria-label="시작일" />
          <span>~</span>
          <input type="date" value={value.to} onChange={(e) => onChange({ ...value, to: e.target.value })} aria-label="종료일" />
        </div>
      )}
    </div>
  );
}
