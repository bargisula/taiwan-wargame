/**
 * DS MonteCarlo — 沙漠風暴蒙地卡羅分析
 * API response shape:
 *   { scenario_id, n, outcome_counts, grade_counts,
 *     avg_kuwait_liberation, avg_rgfc_escaped,
 *     avg_scud_pressure, avg_coalition_casualties, win_rate }
 */
import React, { useState } from 'react';

const SCENARIOS = [
  { id: 'DS_HISTORICAL',        label: '歷史基準' },
  { id: 'DS_SCHWARZKOPF_IDEAL', label: '史瓦茲柯夫理想' },
  { id: 'DS_SCUD_CRISIS',       label: 'Scud危機' },
  { id: 'DS_IRAQ_BEST',         label: '伊拉克最佳' },
  { id: 'DS_RUSH',              label: '急攻方案' },
];

const OUTCOME_CFG = {
  COALITION_PERFECT_WIN:   { label: '聯軍完美勝利', barClass: 'bg-emerald-500', side: 'coalition', textClass: 'text-emerald-300', borderClass: 'border-emerald-700' },
  COALITION_FULL_WIN:      { label: '聯軍完整勝利', barClass: 'bg-blue-500',    side: 'coalition', textClass: 'text-blue-300',    borderClass: 'border-blue-700' },
  COALITION_LIMITED_WIN:   { label: '聯軍有限勝利', barClass: 'bg-sky-500',     side: 'coalition', textClass: 'text-sky-300',     borderClass: 'border-sky-700' },
  COALITION_POLITICAL_WIN: { label: '聯軍政治勝利', barClass: 'bg-teal-500',    side: 'coalition', textClass: 'text-teal-300',    borderClass: 'border-teal-700' },
  IRAQ_POLITICAL_WIN:      { label: '伊拉克政治勝利', barClass: 'bg-amber-500', side: 'iraq',      textClass: 'text-amber-300',   borderClass: 'border-amber-700' },
  IRAQ_ATTRIT_WIN:         { label: '伊拉克消耗勝利', barClass: 'bg-orange-500',side: 'iraq',      textClass: 'text-orange-300',  borderClass: 'border-orange-700' },
  IRAQ_TIME_WIN:           { label: '伊拉克時間勝利', barClass: 'bg-red-500',   side: 'iraq',      textClass: 'text-red-300',     borderClass: 'border-red-700' },
};

function OutcomeBar({ outcomeKey, count, total }) {
  const cfg = OUTCOME_CFG[outcomeKey] ?? { label: outcomeKey, barClass: 'bg-slate-500', textClass: 'text-slate-300', borderClass: 'border-slate-600' };
  const pct = total > 0 ? (count / total) * 100 : 0;
  return (
    <div className="flex items-center gap-3">
      <div className={`text-xs px-2 py-0.5 rounded border w-36 shrink-0 text-center ${cfg.textClass} ${cfg.borderClass} bg-slate-900/40`}>
        {cfg.label}
      </div>
      <div className="flex-1 h-2 bg-slate-700 rounded overflow-hidden">
        <div className={`h-full rounded transition-all duration-700 ${cfg.barClass}`}
          style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs font-mono text-slate-300 w-16 text-right">
        {count}次 {pct.toFixed(1)}%
      </span>
    </div>
  );
}

function StatCard({ label, value, sub, colorClass = 'text-slate-200' }) {
  return (
    <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-3">
      <div className="text-xs text-slate-500 mb-1">{label}</div>
      <div className={`text-base font-bold font-mono ${colorClass}`}>{value}</div>
      {sub && <div className="text-xs text-slate-600 mt-0.5">{sub}</div>}
    </div>
  );
}

export default function DSMonteCarlo() {
  const [scenarioId, setScenarioId] = useState('DS_HISTORICAL');
  const [n, setN] = useState(100);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  async function runMC() {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch('/api/ds-combat/monte-carlo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario_id: scenarioId, n }),
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => '');
        throw new Error(`HTTP ${res.status}${txt ? ': ' + txt.slice(0, 80) : ''}`);
      }
      const data = await res.json();
      setResult(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  // 從 outcome_counts 計算各方勝率
  const outcomeCounts = result?.outcome_counts ?? {};
  const total = result?.n ?? n;
  const coalitionTotal = Object.entries(outcomeCounts)
    .filter(([k]) => k.startsWith('COALITION'))
    .reduce((s, [, v]) => s + v, 0);
  const iraqTotal = total - coalitionTotal;

  const coalitionOutcomes = Object.entries(outcomeCounts)
    .filter(([k]) => k.startsWith('COALITION'))
    .sort(([, a], [, b]) => b - a);
  const iraqOutcomes = Object.entries(outcomeCounts)
    .filter(([k]) => !k.startsWith('COALITION'))
    .sort(([, a], [, b]) => b - a);

  return (
    <div className="space-y-6">

      {/* 控制區 */}
      <div className="bg-slate-800/40 border border-slate-700 rounded-lg p-4 space-y-4">
        <h3 className="text-sm font-semibold text-slate-300">模擬設定</h3>

        {/* 情境選擇 */}
        <div>
          <div className="text-xs text-slate-500 mb-2">情境</div>
          <div className="flex flex-wrap gap-2">
            {SCENARIOS.map(s => (
              <button
                key={s.id}
                onClick={() => setScenarioId(s.id)}
                className={`px-3 py-1.5 text-xs rounded border transition-colors ${
                  scenarioId === s.id
                    ? 'border-amber-500 bg-amber-900/20 text-amber-200'
                    : 'border-slate-700 text-slate-500 hover:text-slate-300 hover:border-slate-600'
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        {/* 模擬次數 */}
        <div className="flex items-center gap-4 flex-wrap">
          <div>
            <div className="text-xs text-slate-500 mb-1">模擬次數</div>
            <div className="flex gap-1 flex-wrap">
              {[10, 50, 100, 200, 500].map(v => (
                <button
                  key={v}
                  onClick={() => setN(v)}
                  className={`px-3 py-1 text-xs rounded transition-colors ${
                    n === v
                      ? 'bg-amber-700/50 text-amber-200 border border-amber-600'
                      : 'text-slate-500 hover:text-slate-300 border border-slate-700'
                  }`}
                >
                  {v}
                </button>
              ))}
            </div>
          </div>
          <button
            onClick={runMC}
            disabled={loading}
            className="ml-auto px-6 py-2 text-sm bg-amber-700 hover:bg-amber-600 disabled:bg-slate-700 disabled:text-slate-500 text-white rounded-lg transition-colors font-semibold"
          >
            {loading ? `執行中（${n}次）…` : `▶ 執行 ${n} 次模擬`}
          </button>
        </div>
      </div>

      {/* 錯誤 */}
      {error && (
        <div className="bg-red-900/30 border border-red-700 rounded-lg p-3 text-sm text-red-300">
          ⚠ 錯誤：{error}
        </div>
      )}

      {/* 等待提示 */}
      {!result && !loading && !error && (
        <div className="text-center py-12 text-slate-600 text-sm">
          選擇情境後點擊「執行模擬」以查看結果分布
        </div>
      )}

      {/* 載入中 */}
      {loading && (
        <div className="text-center py-12 text-slate-500 text-sm">
          <div className="inline-block w-5 h-5 border-2 border-amber-500 border-t-transparent rounded-full animate-spin mr-2 align-middle" />
          正在執行 {n} 次模擬，請稍候…
        </div>
      )}

      {/* 結果 */}
      {result && !loading && (
        <div className="space-y-5">

          {/* 摘要卡片 */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <StatCard
              label="聯軍勝率"
              value={`${((coalitionTotal / total) * 100).toFixed(1)}%`}
              sub={`${coalitionTotal} / ${total} 次`}
              colorClass="text-blue-400"
            />
            <StatCard
              label="伊拉克勝率"
              value={`${((iraqTotal / total) * 100).toFixed(1)}%`}
              sub={`${iraqTotal} / ${total} 次`}
              colorClass="text-red-400"
            />
            <StatCard
              label="平均聯軍傷亡"
              value={result.avg_coalition_casualties != null
                ? result.avg_coalition_casualties.toLocaleString()
                : '—'}
              sub="人"
              colorClass="text-slate-300"
            />
            <StatCard
              label="RGFC 平均逃脫"
              value={result.avg_rgfc_escaped != null
                ? `${(result.avg_rgfc_escaped * 100).toFixed(1)}%`
                : '—'}
              sub="越低越好"
              colorClass={
                (result.avg_rgfc_escaped ?? 0) < 0.3 ? 'text-emerald-400' :
                (result.avg_rgfc_escaped ?? 0) < 0.5 ? 'text-amber-400' : 'text-red-400'
              }
            />
          </div>

          {/* 次要統計 */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <StatCard
              label="科威特平均解放率"
              value={result.avg_kuwait_liberation != null
                ? `${(result.avg_kuwait_liberation * 100).toFixed(1)}%`
                : '—'}
              colorClass="text-amber-300"
            />
            <StatCard
              label="平均Scud壓力"
              value={result.avg_scud_pressure != null
                ? result.avg_scud_pressure.toFixed(1)
                : '—'}
              sub="/ 100"
              colorClass="text-orange-300"
            />
            <StatCard
              label="總模擬次數"
              value={total}
              sub="次"
              colorClass="text-slate-400"
            />
          </div>

          {/* 結果分布 */}
          <div className="bg-slate-800/40 border border-slate-700 rounded-lg p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-300">結果分布</h3>
              <span className="text-xs text-slate-600">共 {total} 次</span>
            </div>

            <div className="text-xs text-slate-500 mb-1">🟦 聯軍勝利 ({((coalitionTotal/total)*100).toFixed(1)}%)</div>
            {coalitionOutcomes.length > 0
              ? coalitionOutcomes.map(([k, v]) => (
                  <OutcomeBar key={k} outcomeKey={k} count={v} total={total} />
                ))
              : <div className="text-xs text-slate-600 italic">無聯軍勝利記錄</div>
            }

            <div className="border-t border-slate-700/50 pt-3 text-xs text-slate-500 mb-1">
              🟥 伊拉克勝利 ({((iraqTotal/total)*100).toFixed(1)}%)
            </div>
            {iraqOutcomes.length > 0
              ? iraqOutcomes.map(([k, v]) => (
                  <OutcomeBar key={k} outcomeKey={k} count={v} total={total} />
                ))
              : <div className="text-xs text-slate-600 italic">無伊拉克勝利記錄</div>
            }
          </div>

          {/* 歷史對比 */}
          <div className="bg-slate-800/30 border border-slate-700/50 rounded-lg p-4">
            <h3 className="text-sm font-semibold text-slate-300 mb-3">歷史參照</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              {[
                { label: '聯軍傷亡（歷史）', value: '~292人', note: `本次平均 ${result.avg_coalition_casualties?.toLocaleString() ?? '—'} 人` },
                { label: 'RGFC逃脫率（歷史）', value: '~60%', note: `本次平均 ${((result.avg_rgfc_escaped ?? 0) * 100).toFixed(1)}%` },
                { label: 'Scud壓力（歷史）', value: '約60/100', note: `本次平均 ${result.avg_scud_pressure?.toFixed(1) ?? '—'}` },
              ].map(r => (
                <div key={r.label} className="bg-slate-800/50 rounded p-2.5">
                  <div className="text-slate-500">{r.label}</div>
                  <div className="text-slate-200 font-semibold mt-0.5">{r.value}</div>
                  <div className="text-amber-400/80 mt-0.5">{r.note}</div>
                </div>
              ))}
            </div>
          </div>

        </div>
      )}

    </div>
  );
}
