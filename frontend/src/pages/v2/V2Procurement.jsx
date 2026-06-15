import React, { useState } from 'react';
import { runCapabilityCounterfactual } from '../../utils/api';

// 採購評估 —— 設定威脅條件 → 加各能力 → 比 Δ防禦成功率，得出「補哪個能力最有效」的優先序。
const SEL = {
  pla_strategy: [['BLOCKADE', '封鎖'], ['AMPHIBIOUS_ASSAULT', '兩棲突擊'], ['MISSILE_COERCION', '飛彈脅迫'], ['HYBRID', '混合作戰']],
  roc_leadership: [['WEAK', '弱勢'], ['MODERATE', '中等'], ['STRONG', '強硬']],
  us_support: [['NONE', '無'], ['LIGHT', '輕度'], ['MEDIUM', '中度'], ['HEAVY', '重度']],
  surprise: [['NONE', '無'], ['LOW', '低'], ['MEDIUM', '中'], ['HIGH', '高']],
};

function Field({ label, children }) {
  return (
    <div>
      <label className="block text-[11px] text-[var(--color-text-muted)] mb-1">{label}</label>
      {children}
    </div>
  );
}
function Pick({ value, onChange, options }) {
  return (
    <select value={value} onChange={e => onChange(e.target.value)} className="w-full text-sm">
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );
}

export default function V2Procurement() {
  const [base, setBase] = useState({ pla_strategy: 'BLOCKADE', roc_leadership: 'WEAK', us_support: 'NONE', surprise: 'HIGH' });
  const [units, setUnits] = useState(3);
  const [numRuns, setNumRuns] = useState(30);
  const setB = (k) => (v) => setBase(s => ({ ...s, [k]: v }));
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const run = async () => {
    setLoading(true); setError(null);
    try { setData(await runCapabilityCounterfactual({ base, num_runs: numRuns, units })); }
    catch (e) { setError(e.response?.data?.detail || e.message); }
    finally { setLoading(false); }
  };

  const maxDelta = data ? Math.max(0.02, ...data.results.map(r => Math.abs(r.delta_defense))) : 1;

  return (
    <div className="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">採購評估</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          設定威脅條件 → 各能力各加 N 單位 → 比較「Δ防禦成功率」，得出補哪個能力最有效。
        </p>
      </div>

      {/* 威脅條件 + 採購量 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg space-y-3">
        <div className="text-xs font-medium text-[var(--color-text-muted)]">威脅條件（基線）</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Field label="PLA 戰略"><Pick value={base.pla_strategy} onChange={setB('pla_strategy')} options={SEL.pla_strategy} /></Field>
          <Field label="ROC 領導"><Pick value={base.roc_leadership} onChange={setB('roc_leadership')} options={SEL.roc_leadership} /></Field>
          <Field label="美日支援"><Pick value={base.us_support} onChange={setB('us_support')} options={SEL.us_support} /></Field>
          <Field label="奇襲等級"><Pick value={base.surprise} onChange={setB('surprise')} options={SEL.surprise} /></Field>
          <Field label="每能力加幾單位"><Pick value={String(units)} onChange={x => setUnits(+x)} options={[['1', '1'], ['2', '2'], ['3', '3'], ['5', '5']]} /></Field>
          <Field label="模擬次數"><Pick value={String(numRuns)} onChange={x => setNumRuns(+x)} options={[['20', '20'], ['30', '30'], ['50', '50']]} /></Field>
        </div>
        <button onClick={run} disabled={loading}
          className="w-full px-4 py-2.5 text-sm bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors disabled:opacity-50">
          {loading ? '評估中…（跑基線 + 每個能力一輪，較久）' : '▶ 跑採購評估'}
        </button>
        {error && <div className="text-red-400 text-sm">錯誤：{error}（後端需在 :8000 運行）</div>}
      </div>

      {data && (
        <>
          <div className="text-xs text-[var(--color-text-muted)]">
            基線防禦成功率 <span className="font-mono text-[var(--color-text)]">{(data.baseline.defense_rate * 100).toFixed(0)}%</span>
            （= 1 − PLA 勝率）· 平均 {data.baseline.mean_days} 天 · 每能力 +{data.units_each} 單位 · {data.num_runs} 次模擬
          </div>

          {/* 採購優先序 */}
          <div className="space-y-2">
            {data.results.map((r, i) => {
              const pct = r.delta_defense * 100;
              const w = (Math.abs(r.delta_defense) / maxDelta) * 100;
              const pos = r.delta_defense >= 0;
              return (
                <div key={r.capability} className="p-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="text-sm">
                      <span className="text-[var(--color-text-muted)] mr-2">#{i + 1}</span>
                      <span className="font-bold">{r.label}</span>
                      <span className="text-[11px] text-[var(--color-text-muted)] ml-2">{r.unit_desc} ×{data.units_each}</span>
                    </span>
                    <span className="text-xs font-mono">
                      <span className={pos ? 'text-emerald-400' : 'text-red-400'}>Δ防禦 {pos ? '+' : ''}{pct.toFixed(0)}%</span>
                      <span className="text-[var(--color-text-muted)] ml-2">Δ天數 {r.delta_days >= 0 ? '+' : ''}{r.delta_days}</span>
                    </span>
                  </div>
                  <div className="h-3 rounded bg-[var(--color-bg)] overflow-hidden">
                    <div className="h-full rounded" style={{ width: `${w}%`, backgroundColor: pos ? '#10b981' : '#ef4444' }} />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="text-[11px] text-[var(--color-text-muted)] border-t border-[var(--color-border)] pt-3 space-y-1">
            <div>排序＝在此威脅下，每種能力對「ROC 不被打敗」的邊際貢獻。長條越長＝補這個能力越有效。</div>
            <div className="text-amber-400/90">⚠ 容量級近似、引擎仍校準中——現階段看<strong>相對排序</strong>（哪個較有效），絕對數字待校準後才可信。</div>
          </div>
        </>
      )}
    </div>
  );
}
