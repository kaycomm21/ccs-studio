import { useState, type ReactNode } from "react";
import type { Bench, VCard } from "../api";
import { dur, LABELS, n, pct, won } from "../fmt";
import { safeHref } from "../lib/url";
import { ACTION_LABEL, issueUrl, type VerdictAction } from "../lib/issues";
import { isRecord, readJson, writeJson } from "../lib/storage";
import { DEFAULT_GROUPS } from "../lib/constants";
import { useCart } from "../hooks/useCart";

function readActed(): Record<string, string> {
  return readJson<Record<string, string>>("radar.acted", {}, isRecord as (v: unknown) => v is Record<string, string>);
}
function writeActed(id: string, val: string | null) {
  const m = readActed();
  if (val === null) delete m[id];
  else m[id] = val;
  writeJson("radar.acted", m);
}

export function Seg<T extends string>({ value, options, onChange }: { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <div className="seg" role="tablist">
      {options.map(([k, label]) => (
        <button
          key={k}
          type="button"
          role="tab"
          aria-selected={value === k}
          className={value === k ? "on" : ""}
          onClick={() => onChange(k)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

export function Est({ formula, kind = "추정" }: { formula: string; kind?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="est">
      <button type="button" className="est-tag" onClick={() => setOpen(!open)} aria-expanded={open} title={formula}>
        {kind} ⓘ
      </button>
      {open && <span className="est-pop" role="note">{formula}</span>}
    </span>
  );
}

export function Labels({ lb }: { lb: string[] }) {
  return <>{lb.map((l) => <span key={l} className={`chip chip-${l}`}>{LABELS[l] ?? l}</span>)}</>;
}

const PART_NAMES: [keyof VCard["sc"]["parts"], string, number][] = [
  ["burst", "터짐", 25],
  ["money", "수익성", 20],
  ["fit", "적합도(AI)", 20],
  ["replicable", "재현성", 15],
  ["life", "수명", 10],
  ["policy", "정책안전", 10],
];

export function ScoreBreakdown({ sc }: { sc: VCard["sc"] }) {
  const smallBonus = sc.parts.small_bonus;
  return (
    <div className="score">
      <div className="score-head">
        <b>{sc.total}</b>
        <span className="muted">
          /{sc.max}점 재가공 가치{sc.norm != null ? ` (환산 ${sc.norm}점)` : ""}
        </span>
      </div>
      <div className="parts">
        {PART_NAMES.map(([k, name, max]) => {
          const val = sc.parts[k];
          return (
            <div key={k} className="part" title={`${name} ${val ?? "미산정"}/${max}`}>
              <span className="part-name">{name}</span>
              <span className="part-bar">
                <span style={{ width: val === null || val === undefined ? 0 : `${Math.min(100, (val / max) * 100)}%` }} />
              </span>
              <span className="part-val">{val === null || val === undefined ? "AI 대기" : val}</span>
            </div>
          );
        })}
        {smallBonus != null && smallBonus > 0 && (
          <div className="part">
            <span className="part-name">소형가점</span>
            <span className="part-bar"><span style={{ width: "100%" }} /></span>
            <span className="part-val">+{smallBonus}</span>
          </div>
        )}
      </div>
      {sc.reasons.length > 0 && <ul className="reasons">{sc.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
    </div>
  );
}

export function ExcludeChannel({ id, title }: { id: string; title: string }) {
  const [acted, setActed] = useState<string | undefined>(() => readActed()[id]);
  if (acted) {
    return (
      <span className="muted small">
        ✔ {acted}{" "}
        <button type="button" className="btn ghost small" onClick={() => { writeActed(id, null); setActed(undefined); }}>되돌리기</button>
      </span>
    );
  }
  return (
    <a
      className="btn ghost small"
      target="_blank"
      rel="noreferrer"
      href={issueUrl("exclude_channel", { id, title, channel: title }, `채널 수집 제외: ${title}`)}
      onClick={() => { writeActed(id, "채널제외"); setActed("채널제외"); }}
    >
      수집 제외
    </a>
  );
}

export function Verdict({ v, groups }: { v: VCard; groups?: string[] }) {
  const [acted, setActed] = useState<string | undefined>(() => readActed()[v.id]);
  const [group, setGroup] = useState<string>(v.g ?? "");
  const [picking, setPicking] = useState(false);
  const { add, remove, has } = useCart();
  const inCart = has(v.id);
  const groupOpts = groups?.length ? groups : DEFAULT_GROUPS;
  const payload = { id: v.id, title: v.t, channel: v.ct ?? v.c, group, recipe: v.rc[0] };

  const mark = (a: VerdictAction) => {
    writeActed(v.id, ACTION_LABEL[a]);
    setActed(ACTION_LABEL[a]);
    setPicking(false);
  };

  const toggleCart = () => {
    if (inCart) remove(v.id);
    else add({ id: v.id, title: v.t, channel: v.ct ?? v.c, group, recipe: v.rc[0] });
  };

  if (acted) {
    return (
      <div className="acted">
        <span>✔ {acted} — GitHub 초록 <b>Create</b>를 눌러야 최종 기록됩니다.</span>
        <button
          type="button"
          className="btn ghost small"
          onClick={() => { writeActed(v.id, null); setActed(undefined); }}
        >
          ↩ 되돌리기
        </button>
      </div>
    );
  }

  return (
    <div className="verdict-wrap">
      {picking && (
        <div className="group-pick">
          <select aria-label="채널 그룹 선택" value={group} onChange={(e) => setGroup(e.target.value)}>
            <option value="">그룹 미지정</option>
            {groupOpts.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
          <a
            className="btn cue small"
            href={issueUrl("queue", payload, v.t)}
            target="_blank"
            rel="noreferrer"
            onClick={() => mark("queue")}
          >
            확인 · Issue 열기
          </a>
          <button type="button" className="btn ghost small" onClick={() => setPicking(false)}>취소</button>
        </div>
      )}
      <div className="verdict">
        <button type="button" className="btn cue" onClick={() => setPicking(!picking)} title="채널 그룹 선택 후 생산 큐에 넣기">
          🎬 Cue
        </button>
        <button
          type="button"
          className={`btn ${inCart ? "is-on" : ""}`}
          onClick={toggleCart}
          data-testid={`cart-add-${v.id}`}
        >
          {inCart ? "✓ 담김" : "+ 바구니"}
        </button>
        <a className="btn ghost" href={issueUrl("hold", payload, v.t)} target="_blank" rel="noreferrer" onClick={() => mark("hold")}>보류</a>
        <a className="btn ghost" href={issueUrl("drop", payload, v.t)} target="_blank" rel="noreferrer" onClick={() => mark("drop")}>폐기</a>
      </div>
    </div>
  );
}

const TIER: Record<string, string> = { small: "소형", mid: "중형", big: "대형" };

export function DecisionBadges({ v, bench }: { v: VCard; bench?: Bench }) {
  const d = v.dec;
  if (!d) return null;
  const benchRatio = bench && bench.views > 0 && v.v ? `${(v.v / bench.views).toFixed(1)}×` : "–";
  const engRatio = d.eng != null && bench && bench.eng > 0 ? `${(d.eng / bench.eng).toFixed(1)}×` : "–";
  return (
    <>
      <div className="chips small">
        {d.tier === "small_hit" ? (
          <span className="chip hot">🌱 소형 대박 · 구독 {n(v.subs)}{d.ratio != null ? ` · ${d.ratio}×` : ""}</span>
        ) : (
          d.tier && <span className="chip">{TIER[d.tier]} · 구독 {n(v.subs)}</span>
        )}
        {d.golden_h != null && (
          <span className={`chip ${d.golden_h > 0 ? "warm" : "muted"}`}>
            ⏳ 골든타임 {d.golden_h > 0 ? `${d.golden_h}h` : "지남"}
          </span>
        )}
        {d.archive_d != null && (
          <span className={`chip ${d.archive_d <= 2 ? "warm" : ""}`}>🗃 D-{d.archive_d}</span>
        )}
      </div>
      {d.rev && (
        <div className="small">
          💰 1편 기대수익 <b>{won(d.rev[0])}~{won(d.rev[1])}</b>{" "}
          <Est formula={`기준 조회 ${n(d.ref)}회 × 예상 RPM ${n(v.rpm[0])}~${n(v.rpm[1])}원 ÷ 1000`} />
        </div>
      )}
      {bench && v.v != null && (
        <details className="small">
          <summary>📊 {v.g} 그룹 기준치와 비교</summary>
          <div className="table-wrap">
            <table className="small">
              <thead><tr><th></th><th>이 영상</th><th>그룹 중앙값({bench.n}편)</th><th>배율</th></tr></thead>
              <tbody>
                <tr><td>조회</td><td>{n(v.v)}</td><td>{n(bench.views)}</td><td>{benchRatio}</td></tr>
                <tr><td>참여율</td><td>{pct(d.eng)}</td><td>{pct(bench.eng)}</td><td>{engRatio}</td></tr>
                <tr><td>길이</td><td>{dur(v.dur)}</td><td>{dur(bench.dur)}</td><td>–</td></tr>
              </tbody>
            </table>
          </div>
        </details>
      )}
    </>
  );
}

export function VideoCard({
  v,
  rankBadge,
  detail = false,
  extra,
  bench,
  groups,
}: {
  v: VCard;
  rankBadge?: ReactNode;
  detail?: boolean;
  extra?: ReactNode;
  bench?: Bench;
  groups?: string[];
}) {
  const watchUrl = safeHref(`https://www.youtube.com/watch?v=${v.id}`);
  const groupConflict = v.rule_g && v.ai_g && v.rule_g !== v.ai_g;
  return (
    <article className={`vcard ${v.low_fit ? "vcard-lowfit" : ""}`}>
      <div className="vcard-top">
        {rankBadge}
        {v.th ? (
          <img src={safeHref(v.th)} alt="" loading="lazy" className="thumb" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} />
        ) : (
          <div className="thumb" />
        )}
        <div className="vcard-meta">
          <a className="vtitle" href={watchUrl} target="_blank" rel="noreferrer">{v.t}</a>
          <div className="small muted">
            <a href={`#/ch/${encodeURIComponent(v.c)}`}>{v.ct ?? v.c}</a> · {v.pub} · {v.sh ? "쇼츠" : "롱폼"} {dur(v.dur)}
          </div>
          <div className="stats small">
            조회 <b>{n(v.v)}</b>
            {v.mx !== null && <> · <b className={v.mx >= 10 ? "hot" : v.mx >= 3 ? "warm" : ""}>{v.mx.toFixed(1)}×</b></>}
            {v.v24 !== null && <> · 24h +{n(v.v24)}</>}
            {v.rk !== null && <> · {v.rk}위</>}
          </div>
          <div className="chips">
            <Labels lb={v.lb} />
            {v.g && <span className="chip chip-group">→ {v.g}</span>}
            {groupConflict && (
              <span className="chip warn" title="규칙 분류와 AI 추천 그룹이 다릅니다">
                규칙:{v.rule_g} / AI:{v.ai_g}
              </span>
            )}
            {v.low_fit && <span className="chip hot">⚠️ AI 부적합</span>}
            {v.is_news_clip && <span className="chip">📰 뉴스</span>}
          </div>
        </div>
      </div>

      <Verdict v={v} groups={groups} />

      <details className="small card-details" open={detail}>
        <summary>
          {detail ? "상세 점수·AI 분석" : `상세 보기 · ${v.sc.total}/${v.sc.max}점${v.sc.parts.fit != null ? ` · AI 적합 ${v.sc.parts.fit}/20` : ""}`}
        </summary>
        <DecisionBadges v={v} bench={v.g ? bench : undefined} />
        <div className="recipe small">
          <b>{v.rc[0]} {v.rc[1]}</b> · 예상 RPM {n(v.rpm[0])}~{n(v.rpm[1])}원{" "}
          <Est formula="카테고리 RPM 가정치(config/rpm_kr.yaml) × 금융·건강 키워드 보정" />
        </div>
        {v.ai?.angle && (
          <div className="recipe small">
            🤖 AI 각도: {v.ai.angle}
            {v.ai.reason ? <span className="muted"> — {v.ai.reason}</span> : null}
          </div>
        )}
        {v.ai?.buzz_24h !== undefined && (
          <div className="small muted">📣 유튜브 밖 24시간 언급 {v.ai.buzz_24h}건</div>
        )}
        <ScoreBreakdown sc={v.sc} />
        {extra}
      </details>
    </article>
  );
}
