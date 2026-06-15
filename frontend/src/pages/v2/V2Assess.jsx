import React, { useState } from 'react';
import { runQuickAssess } from '../../utils/api';
import MCMap from '../../components/MonteCarloMap';

// 現況評估 —— 你設計的核心迴圈：調變數 → 模擬 → 結果分布 + 戰鬥熱力區。
const OUTCOME_LABEL = {
  ROC_WIN: 'ROC 守住', PLA_WIN: 'PLA 勝',
  STALEMATE: '僵持', NEGOTIATED_CEASEFIRE: '外交停火',
  INTERNATIONAL_CEASEFIRE: '國際停火', ECONOMIC_SURRENDER: '能源投降',
  POLITICAL_COLLAPSE: '斬首政治崩潰', NUCLEAR_COERCION: '核威懾停火',
};
const OUTCOME_COLOR = {
  ROC_WIN: '#10b981', PLA_WIN: '#ef4444', ECONOMIC_SURRENDER: '#f97316',
  POLITICAL_COLLAPSE: '#fb923c', NUCLEAR_COERCION: '#a855f7',
  STALEMATE: '#64748b', NEGOTIATED_CEASEFIRE: '#94a3b8', INTERNATIONAL_CEASEFIRE: '#0ea5e9',
};

const SEL = {
  roc_leadership: [['WEAK', '弱勢'], ['MODERATE', '中等'], ['STRONG', '強硬']],
  pla_strategy: [['AMPHIBIOUS_ASSAULT', '兩棲突擊'], ['BLOCKADE', '封鎖'], ['MISSILE_COERCION', '飛彈脅迫'], ['HYBRID', '混合作戰'], ['DECAPITATION', '斬首']],
  pla_leadership: [['CONSERVATIVE', '保守'], ['CALCULATED', '算計'], ['AGGRESSIVE', '激進']],
  surprise: [['NONE', '無'], ['LOW', '低'], ['MEDIUM', '中'], ['HIGH', '高']],
  us_support: [['NONE', '無'], ['LIGHT', '輕度'], ['MEDIUM', '中度'], ['HEAVY', '重度'], ['DIRECT', '直接']],
  sanctions: [['NONE', '無'], ['MODERATE', '中度'], ['SEVERE', '嚴厲']],
  season: [['SPRING', '春'], ['SUMMER', '夏'], ['AUTUMN', '秋'], ['WINTER', '冬']],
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

export default function V2Assess() {
  const [v, setV] = useState({
    num_runs: 40,
    roc_leadership: 'MODERATE', reserve_mobilized: true, ammo_days: 30, fuel_days: 60, mine_density: 50,
    pla_strategy: 'AMPHIBIOUS_ASSAULT', pla_leadership: 'CALCULATED', surprise: 'LOW',
    us_support: 'MEDIUM', intervention_day: 3, sanctions: 'NONE', season: 'SPRING', typhoon_prob: 0.15,
  });
  const set = (k) => (val) => setV(s => ({ ...s, [k]: val }));
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const run = async () => {
    setLoading(true); setError(null);
    try { setData(await runQuickAssess(v)); }
    catch (e) { setError(e.response?.data?.detail || e.message); }
    finally { setLoading(false); }
  };

  const stats = data?.stats;
  const days = data?.runs?.map(r => r.survival_days) || [];
  const n = days.length || 1;
  const pctOver = (d) => Math.round(days.filter(x => x > d).length / n * 100);
  const outcomes = stats ? Object.entries(stats.outcome_distribution).sort((a, b) => b[1].count - a[1].count) : [];

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">現況評估</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          調整變數 → 跑蒙地卡羅 → 看結果分布（撐幾天 / 各結局占比）與戰鬥熱力區。
        </p>
      </div>

      {/* 變數面板 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg space-y-3">
        <div className="text-xs font-medium text-[var(--color-text-muted)]">變數設定</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Field label="ROC 領導"><Pick value={v.roc_leadership} onChange={set('roc_leadership')} options={SEL.roc_leadership} /></Field>
          <Field label="後備動員">
            <button onClick={() => set('reserve_mobilized')(!v.reserve_mobilized)}
              className={`w-full text-sm px-3 py-2 rounded border ${v.reserve_mobilized ? 'border-emerald-600/50 text-emerald-400 bg-emerald-900/20' : 'border-[var(--color-border)] text-[var(--color-text-muted)]'}`}>
              {v.reserve_mobilized ? '已動員' : '未動員'}
            </button>
          </Field>
          <Field label={`彈藥 ${v.ammo_days} 天`}><input type="range" min="0" max="120" value={v.ammo_days} onChange={e => set('ammo_days')(+e.target.value)} className="w-full" /></Field>
          <Field label={`佈雷密度 ${v.mine_density}`}><input type="range" min="0" max="100" value={v.mine_density} onChange={e => set('mine_density')(+e.target.value)} className="w-full" /></Field>
          <Field label="PLA 戰略"><Pick value={v.pla_strategy} onChange={set('pla_strategy')} options={SEL.pla_strategy} /></Field>
          <Field label="PLA 領導"><Pick value={v.pla_leadership} onChange={set('pla_leadership')} options={SEL.pla_leadership} /></Field>
          <Field label="奇襲等級"><Pick value={v.surprise} onChange={set('surprise')} options={SEL.surprise} /></Field>
          <Field label="美日支援"><Pick value={v.us_support} onChange={set('us_support')} options={SEL.us_support} /></Field>
          <Field label="國際制裁"><Pick value={v.sanctions} onChange={set('sanctions')} options={SEL.sanctions} /></Field>
          <Field label="季節"><Pick value={v.season} onChange={set('season')} options={SEL.season} /></Field>
          <Field label={`颱風機率 ${(v.typhoon_prob * 100).toFixed(0)}%`}><input type="range" min="0" max="100" value={v.typhoon_prob * 100} onChange={e => set('typhoon_prob')(+e.target.value / 100)} className="w-full" /></Field>
          <Field label="模擬次數"><Pick value={String(v.num_runs)} onChange={x => set('num_runs')(+x)} options={[['20', '20'], ['40', '40'], ['80', '80']]} /></Field>
        </div>
        <button onClick={run} disabled={loading}
          className="w-full px-4 py-2.5 text-sm bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors disabled:opacity-50">
          {loading ? '模擬中…' : '▶ 跑模擬'}
        </button>
        {error && <div className="text-red-400 text-sm">錯誤：{error}（後端需在 :8000 運行）</div>}
      </div>

      {stats && (
        <>
          {/* 撐幾天 */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              ['平均存活', `${stats.survival_days.mean} 天`],
              ['中位數', `${stats.survival_days.median} 天`],
              ['撐過 14 天', `${pctOver(14)}%`],
              ['撐過 30 天', `${pctOver(30)}%`],
            ].map(([k, val]) => (
              <div key={k} className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
                <div className="text-2xl font-bold text-emerald-400">{val}</div>
                <div className="text-xs text-[var(--color-text-muted)] mt-1">{k}</div>
              </div>
            ))}
          </div>

          {/* 結局分布（全部結局） */}
          <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
            <div className="text-sm font-bold mb-3">結局分布（{data.num_runs} 次模擬）</div>
            <div className="space-y-2">
              {outcomes.map(([code, o]) => (
                <div key={code} className="flex items-center gap-3">
                  <span className="w-28 text-xs shrink-0">{OUTCOME_LABEL[code] || code}</span>
                  <div className="flex-1 h-5 rounded bg-[var(--color-bg)] overflow-hidden">
                    <div className="h-full rounded" style={{ width: `${o.rate}%`, backgroundColor: OUTCOME_COLOR[code] || '#64748b' }} />
                  </div>
                  <span className="w-12 text-right text-xs font-mono">{o.rate}%</span>
                </div>
              ))}
            </div>
          </div>

          {/* 戰鬥熱力區 */}
          <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
            <div className="text-sm font-bold mb-1">戰鬥熱力區</div>
            <div className="text-xs text-[var(--color-text-muted)] mb-3">各區域平均交戰強度 + 灘頭突破率 → 判斷哪裡戰鬥最激烈、哪裡是破口。</div>
            <MCMap stats={stats} />
          </div>
        </>
      )}
    </div>
  );
}
