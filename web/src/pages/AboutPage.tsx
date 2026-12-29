import type { Summary } from "../api";
import { useData } from "../hooks/useData";
import { n } from "../fmt";
import { EmptyState, Loading } from "../components/EmptyState";
import { Est } from "../components/VideoCard";

export function AboutPage() {
  const [s, e] = useData<Summary>("summary.json");
  if (!s) return <Loading err={e} />;
  const quotaPct = s.quota.budget > 0 ? Math.min(100, (s.quota.today / s.quota.budget) * 100) : 0;

  return (
    <section>
      <h2>📐 지표 정의 · 운영 현황</h2>
      <p className="small muted">갱신 {s.generated_at} · 모드 {s.mode === "live" ? "실제 수집" : s.mode}</p>

      <h3>오늘 쿼터 {n(s.quota.today)} / {n(s.quota.budget)} 유닛</h3>
      <div className="part"><span className="part-bar wide"><span style={{ width: `${quotaPct}%` }} /></span></div>
      {s.quota.by_endpoint.length === 0 ? (
        <EmptyState compact icon="🔋" title="오늘 API 호출 기록이 아직 없어요" hint="자동 수집이 실행되면 엔드포인트별 사용량이 표시됩니다." />
      ) : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>엔드포인트</th><th>호출</th><th>유닛</th></tr></thead>
            <tbody>
              {s.quota.by_endpoint.map((q) => (
                <tr key={q.endpoint + q.job}><td>{q.endpoint} ({q.job})</td><td>{q.calls}</td><td>{q.units}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h3>산식 정의</h3>
      <dl className="formulas">
        {Object.entries(s.formulas).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>

      <h3>RPM 가정치 (원/1,000회) <Est formula="config/rpm_kr.yaml — 실측 RPM 이 없으면 가정치 사용" /></h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>카테고리</th><th>하한</th><th>상한</th></tr></thead>
          <tbody>
            {Object.entries(s.rpm).map(([k, [lo, hi]]) => (
              <tr key={k}>
                <td>{s.categories[k] ?? k}</td>
                <td>{k.startsWith("kw_") ? `×${lo}` : n(lo)}</td>
                <td>{k.startsWith("kw_") ? `×${hi}` : n(hi)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3>시드에서 제외된 항목 ({s.seed_excluded.length})</h3>
      {s.seed_excluded.length === 0 ? (
        <EmptyState compact icon="✅" title="제외된 시드 항목이 없어요" hint="모든 시드 채널이 유효한 상태입니다." />
      ) : (
        <ul className="small">{s.seed_excluded.map((x) => <li key={x.group + x.q}>{x.group} · {x.q} — {x.reason}</li>)}</ul>
      )}
    </section>
  );
}
export default AboutPage;
