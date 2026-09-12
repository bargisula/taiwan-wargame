import React, { useState, useEffect } from 'react';
import { useScenarios } from '../hooks/useScenarios';
import api from '../utils/api';

/* ── Constants ─────────────────────────────────────────── */
const TABS = [
  { id: 'sensitivity', label: '敏感度分析', icon: '📈' },
  { id: 'counterfactual', label: '反事實分析', icon: '🔄' },
  { id: 'ml', label: 'ML 分析', icon: '🧠' },
];

const PARAM_OPTIONS = [
  { path: 'roc_preparation.mine_density', name: '佈雷密度', min: 0, max: 100, step: 10 },
  { path: 'roc_preparation.ammo_stockpile_days', name: '彈藥庫存天數', min: 0, max: 120, step: 10 },
  { path: 'roc_preparation.fuel_reserve_days', name: '燃料儲備天數', min: 0, max: 120, step: 10 },
  { path: 'roc_preparation.intelligence.quality', name: 'ROC情報品質', min: 0, max: 1, step: 0.1 },
  { path: 'pla_initial.intelligence.quality', name: 'PLA情報品質', min: 0, max: 1, step: 0.1 },
  { path: 'events.typhoon_probability', name: '颱風機率', min: 0, max: 1, step: 0.1 },
];

const CF_PRESETS = [
  { name: '增加佈雷至80', changes: { 'roc_preparation.mine_density': 80 } },
  { name: '彈藥增至60天', changes: { 'roc_preparation.ammo_stockpile_days': 60 } },
  { name: '美國中度支援', changes: {
    'third_party.us_japan_support.level': 'MEDIUM',
    'third_party.us_japan_support.intervention_day': 7,
    'third_party.us_japan_support.enabled_items': ['satellite_intel','awacs_support','electronic_warfare','logistics_support']
  }},
  { name: '美國重度支援', changes: {
    'third_party.us_japan_support.level': 'HEAVY',
    'third_party.us_japan_support.intervention_day': 5,
    'third_party.us_japan_support.enabled_items': ['satellite_intel','awacs_support','electronic_warfare','logistics_support','anti_ship_missile','air_defense_upgrade']
  }},
  { name: 'PLA 斬首戰略', changes: { 'pla_initial.strategy': 'DECAPITATION' } },
  { name: 'PLA 封鎖戰略', changes: { 'pla_initial.strategy': 'BLOCKADE' } },
];

/* ── SVG Line Chart ────────────────────────────────────── */
function LineChart({ points, width = 600, height = 300 }) {
  if (!points || points.length === 0) return null;
  const pad = { top: 30, right: 30, bottom: 50, left: 60 };
  const w = width - pad.left - pad.right;
  const h = height - pad.top - pad.bottom;

  const xVals = points.map(p => p.param_value);
  const yVals = points.map(p => p.roc_win_rate);
  const xMin = Math.min(...xVals), xMax = Math.max(...xVals);
  const yMin = 0, yMax = 100;

  const sx = v => pad.left + ((v - xMin) / (xMax - xMin || 1)) * w;
  const sy = v => pad.top + (1 - (v - yMin) / (yMax - yMin)) * h;

  // CI band
  const ciPath = points.map((p, i) => {
    const ci = p.roc_win_ci_95 || [p.roc_win_rate, p.roc_win_rate];
    return { x: sx(p.param_value), yLo: sy(ci[0]), yHi: sy(ci[1]) };
  });
  const bandUp = ciPath.map((c, i) => `${i === 0 ? 'M' : 'L'}${c.x},${c.yHi}`).join(' ');
  const bandDn = [...ciPath].reverse().map((c, i) => `${i === 0 ? 'M' : 'L'}${c.x},${c.yLo}`).join(' ');
  const bandD = bandUp + ' ' + bandDn.replace('M', 'L') + ' Z';

  // Main line
  const lineD = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${sx(p.param_value)},${sy(p.roc_win_rate)}`).join(' ');

  // 50% reference line
  const y50 = sy(50);

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" style={{ maxHeight: height }}>
      {/* Grid lines */}
      {[0, 25, 50, 75, 100].map(v => (
        <g key={v}>
          <line x1={pad.left} y1={sy(v)} x2={width - pad.right} y2={sy(v)}
            stroke={v === 50 ? '#f59e0b55' : '#333'} strokeDasharray={v === 50 ? '6,3' : '2,4'} />
          <text x={pad.left - 8} y={sy(v) + 4} fill="#888" fontSize="11" textAnchor="end">{v}%</text>
        </g>
      ))}
      {/* X axis labels */}
      {points.map(p => (
        <text key={p.param_value} x={sx(p.param_value)} y={height - 10}
          fill="#888" fontSize="11" textAnchor="middle">{p.param_value}</text>
      ))}
      {/* CI band */}
      <path d={bandD} fill="#3b82f622" />
      {/* Line */}
      <path d={lineD} fill="none" stroke="#3b82f6" strokeWidth="2.5" />
      {/* Dots */}
      {points.map(p => (
        <circle key={p.param_value} cx={sx(p.param_value)} cy={sy(p.roc_win_rate)} r="4"
          fill="#3b82f6" stroke="#0d1117" strokeWidth="2" />
      ))}
    </svg>
  );
}

/* ── Bar Chart (horizontal) ────────────────────────────── */
function HBar({ items, maxVal = 100, colorFn }) {
  if (!items || items.length === 0) return null;
  return (
    <div className="space-y-3">
      {items.map((item, i) => (
        <div key={i}>
          <div className="flex justify-between text-sm mb-1">
            <span className="text-[var(--color-text-muted)]">{item.label}</span>
            <span style={{ color: colorFn ? colorFn(item.value) : '#3b82f6' }} className="font-mono font-bold">
              {item.value > 0 ? '+' : ''}{item.value.toFixed(1)}{item.unit || '%'}
            </span>
          </div>
          <div className="h-2 bg-[#1a1f26] rounded-full overflow-hidden">
            <div className="h-full rounded-full transition-all"
              style={{
                width: `${Math.min(100, Math.abs(item.value) / maxVal * 100)}%`,
                backgroundColor: colorFn ? colorFn(item.value) : '#3b82f6'
              }} />
          </div>
        </div>
      ))}
    </div>
  );
}

/* ── Sensitivity Tab ───────────────────────────────────── */
function SensitivityTab({ scenarios }) {
  const [scenarioId, setScenarioId] = useState('');
  const [paramPath, setParamPath] = useState(PARAM_OPTIONS[0].path);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const param = PARAM_OPTIONS.find(p => p.path === paramPath);
  const makeValues = (p) => {
    const vals = [];
    for (let v = p.min; v <= p.max; v += p.step) vals.push(Math.round(v * 100) / 100);
    return vals;
  };

  const run = async () => {
    if (!scenarioId) return setError('請選擇情境');
    setLoading(true); setError(''); setResult(null);
    try {
      const { data } = await api.post('/analysis/sensitivity', {
        scenario_id: scenarioId,
        param_path: paramPath,
        param_values: makeValues(param),
        mc_runs_per_point: 50,
        seed: 42,
      });
      setResult(data);
    } catch (e) {
      setError(e.response?.data?.detail || e.message);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-xs text-[var(--color-text-muted)] mb-1">情境</label>
          <select value={scenarioId} onChange={e => setScenarioId(e.target.value)}
            className="w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
            <option value="">選擇情境...</option>
            {scenarios.map(s => <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs text-[var(--color-text-muted)] mb-1">掃描參數</label>
          <select value={paramPath} onChange={e => setParamPath(e.target.value)}
            className="w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
            {PARAM_OPTIONS.map(p => <option key={p.path} value={p.path}>{p.name}</option>)}
          </select>
        </div>
        <div className="flex items-end">
          <button onClick={run} disabled={loading}
            className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-900 rounded text-sm font-medium transition-colors">
            {loading ? '分析中...' : '執行分析'}
          </button>
        </div>
      </div>

      {error && <div className="text-red-400 text-sm bg-red-900/20 border border-red-800 rounded p-3">{error}</div>}

      {result && (
        <div className="space-y-4">
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
            <h3 className="text-sm text-[var(--color-text-muted)] mb-3">
              {result.param_name} vs ROC 勝率（{result.total_simulations} 次模擬，耗時 {result.elapsed_seconds}s）
            </h3>
            <LineChart points={result.points} />
          </div>
          <div className="grid grid-cols-4 gap-3">
            {[
              { label: '最高勝率', value: `${result.summary.max_roc_rate}%`, color: '#22c55e' },
              { label: '最低勝率', value: `${result.summary.min_roc_rate}%`, color: '#ef4444' },
              { label: '50%門檻值', value: result.summary.min_for_50pct_win != null ? result.summary.min_for_50pct_win : 'N/A', color: '#f59e0b' },
              { label: '相關係數', value: result.summary.correlation, color: '#3b82f6' },
            ].map(s => (
              <div key={s.label} className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4 text-center">
                <div className="text-xs text-[var(--color-text-muted)]">{s.label}</div>
                <div className="text-xl font-bold mt-1" style={{ color: s.color }}>{s.value}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/* ── Counterfactual Tab ────────────────────────────────── */
function CounterfactualTab({ scenarios }) {
  const [scenarioId, setScenarioId] = useState('');
  const [selected, setSelected] = useState([0, 2]); // default: 佈雷 + 美國中度
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const toggle = (idx) => {
    setSelected(prev => prev.includes(idx) ? prev.filter(i => i !== idx) : [...prev, idx]);
  };

  const run = async () => {
    if (!scenarioId) return setError('請選擇情境');
    if (selected.length === 0) return setError('請選擇至少一個假設');
    setLoading(true); setError(''); setResult(null);
    try {
      const mods = selected.map(i => CF_PRESETS[i]);
      const { data } = await api.post('/analysis/counterfactual', {
        scenario_id: scenarioId,
        modifications: mods,
        mc_runs: 100,
        seed: 42,
      });
      setResult(data);
    } catch (e) {
      setError(e.response?.data?.detail || e.message);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-xs text-[var(--color-text-muted)] mb-1">基線情境</label>
          <select value={scenarioId} onChange={e => setScenarioId(e.target.value)}
            className="w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
            <option value="">選擇情境...</option>
            {scenarios.map(s => <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs text-[var(--color-text-muted)] mb-1">假設情境（可多選）</label>
          <div className="flex flex-wrap gap-1.5">
            {CF_PRESETS.map((p, i) => (
              <button key={i} onClick={() => toggle(i)}
                className={`px-2 py-1 rounded text-xs transition-colors ${
                  selected.includes(i) ? 'bg-blue-600 text-white' : 'bg-[var(--color-surface)] border border-[var(--color-border)] text-[var(--color-text-muted)]'
                }`}>{p.name}</button>
            ))}
          </div>
        </div>
        <div className="flex items-end">
          <button onClick={run} disabled={loading}
            className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-900 rounded text-sm font-medium transition-colors">
            {loading ? '分析中...' : '執行分析'}
          </button>
        </div>
      </div>

      {error && <div className="text-red-400 text-sm bg-red-900/20 border border-red-800 rounded p-3">{error}</div>}

      {result && (
        <div className="space-y-4">
          {/* Baseline */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
            <div className="flex items-center gap-4 mb-4">
              <span className="text-sm text-[var(--color-text-muted)]">基線勝率</span>
              <span className="text-3xl font-bold text-blue-400">{result.baseline.roc_win_rate}%</span>
              <span className="text-sm text-[var(--color-text-muted)]">平均存活 {result.baseline.avg_survival_days} 天</span>
            </div>
            <HBar
              items={result.counterfactuals.map(cf => ({
                label: cf.name,
                value: cf.delta.roc_win_rate_change,
                unit: `% ${cf.delta.is_significant ? '✱顯著' : ''}`,
              }))}
              maxVal={Math.max(...result.counterfactuals.map(cf => Math.abs(cf.delta.roc_win_rate_change)), 10)}
              colorFn={v => v > 0 ? '#22c55e' : '#ef4444'}
            />
          </div>
          {/* Ranking */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
            <h3 className="text-sm text-[var(--color-text-muted)] mb-3">影響力排名</h3>
            <div className="space-y-2">
              {result.ranking.map((r, i) => (
                <div key={i} className="flex items-center gap-3">
                  <span className="text-lg font-bold text-[var(--color-text-muted)] w-6">#{i + 1}</span>
                  <span className="text-sm flex-1">{r.name}</span>
                  <span className={`font-mono font-bold ${r.roc_win_rate_change > 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {r.roc_win_rate_change > 0 ? '+' : ''}{r.roc_win_rate_change}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/* ── ML Tab ────────────────────────────────────────────── */
function MLTab({ scenarios }) {
  const [scenarioId, setScenarioId] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const run = async () => {
    if (!scenarioId) return setError('請選擇情境');
    setLoading(true); setError(''); setResult(null);
    try {
      const { data } = await api.post('/analysis/ml', {
        scenario_id: scenarioId, mc_runs: 200, k_clusters: 3, n_samples: 20, seed: 42,
      });
      setResult(data);
    } catch (e) {
      setError(e.response?.data?.detail || e.message);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-xs text-[var(--color-text-muted)] mb-1">情境</label>
          <select value={scenarioId} onChange={e => setScenarioId(e.target.value)}
            className="w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
            <option value="">選擇情境...</option>
            {scenarios.map(s => <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>)}
          </select>
        </div>
        <div />
        <div className="flex items-end">
          <button onClick={run} disabled={loading}
            className="w-full px-4 py-2 bg-purple-600 hover:bg-purple-500 disabled:bg-purple-900 rounded text-sm font-medium transition-colors">
            {loading ? 'ML 分析中（約30秒）...' : '執行 ML 分析'}
          </button>
        </div>
      </div>

      {error && <div className="text-red-400 text-sm bg-red-900/20 border border-red-800 rounded p-3">{error}</div>}

      {result && (
        <div className="grid grid-cols-2 gap-4">
          {/* Feature Importance */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
            <h3 className="text-sm text-[var(--color-text-muted)] mb-4">關鍵因素排名 (Random Forest)</h3>
            <HBar
              items={result.influence_rankings.map(r => ({
                label: PARAM_OPTIONS.find(p => p.path === r.param_path)?.name || r.param_path,
                value: r.importance_score * 100,
                unit: '%',
              }))}
              maxVal={Math.max(...result.influence_rankings.map(r => r.importance_score * 100))}
              colorFn={() => '#8b5cf6'}
            />
          </div>
          {/* Failure Clusters */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
            <h3 className="text-sm text-[var(--color-text-muted)] mb-4">失敗模式聚類 (K-Means)</h3>
            <div className="space-y-4">
              {result.failure_clusters.map((c, i) => {
                const colors = ['#3b82f6', '#ef4444', '#f59e0b'];
                return (
                  <div key={i} className="border border-[var(--color-border)] rounded-lg p-4">
                    <div className="flex items-center gap-2 mb-2">
                      <div className="w-3 h-3 rounded-full" style={{ backgroundColor: colors[i % 3] }} />
                      <span className="font-medium text-sm">{c.pattern_name}</span>
                      <span className="text-xs text-[var(--color-text-muted)] ml-auto">{c.percentage}% ({c.size} 場)</span>
                    </div>
                    <div className="grid grid-cols-3 gap-2 text-xs">
                      <div className="text-center">
                        <div className="text-[var(--color-text-muted)]">存活天數</div>
                        <div className="font-mono font-bold text-lg">{c.centroid.survival_days}</div>
                      </div>
                      <div className="text-center">
                        <div className="text-[var(--color-text-muted)]">ROC剩餘戰力</div>
                        <div className="font-mono font-bold text-lg">{c.centroid.roc_total_strength.toFixed(1)}</div>
                      </div>
                      <div className="text-center">
                        <div className="text-[var(--color-text-muted)]">PLA剩餘戰力</div>
                        <div className="font-mono font-bold text-lg">{c.centroid.pla_total_strength.toFixed(1)}</div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/* ── Methodology Panel ──────────────────────────────────── */
function MethodologyPanel() {
  return (
    <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-6 space-y-5 text-sm leading-relaxed">
      <h3 className="text-base font-bold text-blue-400">分析方法論說明</h3>

      {/* 核心比較表 */}
      <div className="overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="border-b border-[var(--color-border)]">
              <th className="text-left py-2 pr-3 text-[var(--color-text-muted)] font-medium w-28">方法</th>
              <th className="text-left py-2 pr-3 text-[var(--color-text-muted)] font-medium">回答的問題</th>
              <th className="text-left py-2 pr-3 text-[var(--color-text-muted)] font-medium">誰決定參數怎麼變</th>
              <th className="text-left py-2 pr-3 text-[var(--color-text-muted)] font-medium">一次動幾個</th>
              <th className="text-left py-2 text-[var(--color-text-muted)] font-medium">輸出</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--color-border)]">
            <tr>
              <td className="py-2 pr-3 font-medium text-yellow-400">🎲 蒙地卡羅</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">「這個情境下，勝率是多少？分布如何？」</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">參數固定，戰場事件隨機</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">0（參數不動）</td>
              <td className="py-2 text-[var(--color-text-muted)]">勝率 + 信賴區間</td>
            </tr>
            <tr>
              <td className="py-2 pr-3 font-medium text-emerald-400">📈 敏感度</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">「這個參數往上調，勝率會跟著動嗎？」</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">分析師設定掃描範圍，系統逐步遞增</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">1個（控制變因）</td>
              <td className="py-2 text-[var(--color-text-muted)]">折線圖 + 相關係數</td>
            </tr>
            <tr>
              <td className="py-2 pr-3 font-medium text-blue-400">🔄 反事實</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">「換成這個條件，勝率差多少？」</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">分析師手動設計情境（你決定改什麼、改多少）</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">1～多個（視情境設計）</td>
              <td className="py-2 text-[var(--color-text-muted)]">Δ勝率 + 顯著性</td>
            </tr>
            <tr>
              <td className="py-2 pr-3 font-medium text-purple-400">🧠 ML重要性</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">「所有參數都可以動時，哪個最關鍵？」</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">演算法自動隨機探索，不需要你提假設</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">全部同時（隨機擾動）</td>
              <td className="py-2 text-[var(--color-text-muted)]">特徵重要性排名</td>
            </tr>
            <tr>
              <td className="py-2 pr-3 font-medium text-purple-400">🧠 ML聚類</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">「輸的時候，通常是哪種輸法？」</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">不改參數，對失敗案例做結構分類</td>
              <td className="py-2 pr-3 text-[var(--color-text-muted)]">0（參數不動）</td>
              <td className="py-2 text-[var(--color-text-muted)]">失敗模式分類</td>
            </tr>
          </tbody>
        </table>
      </div>

      {/* 各方法說明 */}
      <div className="border-t border-[var(--color-border)] pt-4 space-y-4">

        <div>
          <h4 className="font-bold text-yellow-400 mb-1">🎲 蒙地卡羅模擬（Monte Carlo）</h4>
          <p className="text-[var(--color-text-muted)]">
            所有參數固定不動，只讓戰場隨機事件（命中率、損傷判定）自然波動，重複跑 N 次，得出勝率分布。
            這是其他所有分析方法的「底層引擎」——敏感度、反事實、ML 都是在不同的參數設定下各自跑一批蒙地卡羅。
          </p>
          <p className="text-[var(--color-text-muted)] mt-1 text-xs">
            <span className="text-yellow-500">適合用在：</span>確認基線勝率、了解結果的不確定性範圍。
          </p>
        </div>

        <div>
          <h4 className="font-bold text-emerald-400 mb-1">📈 敏感度分析（Sensitivity Analysis）</h4>
          <p className="text-[var(--color-text-muted)]">
            每次只改一個參數，從最小值到最大值系統性掃描，其他參數鎖定在基線。
            回答「方向」問題：佈雷密度從 0 拉到 100，勝率是線性上升、還是有邊際遞減？
          </p>
          <p className="text-[var(--color-text-muted)] mt-1 text-xs">
            <span className="text-yellow-500">與蒙地卡羅的差別：</span>蒙地卡羅不動參數，敏感度系統性地動一個參數。<br/>
            <span className="text-yellow-500">與反事實的差別：</span>敏感度是連續掃描曲線，反事實是點對點比較幾個特定情境。<br/>
            <span className="text-yellow-500">限制：</span>一次只能看一個參數，無法捕捉參數之間的交互作用。
          </p>
        </div>

        <div>
          <h4 className="font-bold text-blue-400 mb-1">🔄 反事實分析（Counterfactual Analysis）</h4>
          <p className="text-[var(--color-text-muted)]">
            你設計幾個具體情境（例如「美國重度支援」= 介入等級 0.9 + 情報品質 0.85 + 外援天數 60），
            與基線用相同隨機種子對比，排除波動只看你設計的條件帶來的差異。
            可以一次改多個參數，但<span className="text-white">所有改動都是你事先設計好的假設</span>。
          </p>
          <p className="text-[var(--color-text-muted)] mt-1 text-xs">
            <span className="text-yellow-500">與ML重要性的關鍵差別：</span>反事實是「你提假設，系統幫你驗證」；ML是「你不提假設，演算法自己探索哪個參數重要」。
            如果你不知道哪些因素重要，用ML；已經有明確政策選項要比較，用反事實。
          </p>
        </div>

        <div>
          <h4 className="font-bold text-purple-400 mb-1">🧠 ML 分析（Machine Learning）</h4>
          <p className="text-[var(--color-text-muted)]">
            <span className="font-medium text-purple-300">Random Forest 特徵重要性：</span>
            同時對 6 個參數做隨機擾動，跑 20 組模擬，讓隨機森林模型自動學出哪個參數最能預測勝率。
            你不需要事先指定「我要測這個情境」——演算法自己決定探索方向，最後給你一個重要性排名。
          </p>
          <p className="text-[var(--color-text-muted)] mt-2">
            <span className="font-medium text-purple-300">K-Means 失敗模式：</span>
            只取 PLA 獲勝的樣本，用存活天數與雙方剩餘戰力做聚類，找出幾種典型輸法。
            不回答「怎麼贏」，而是回答「輸了的話，通常是哪一種輸法」，協助針對性補強弱點。
          </p>
          <p className="text-[var(--color-text-muted)] mt-1 text-xs">
            <span className="text-yellow-500">注意：</span>這裡的 ML 是統計學習（sklearn Random Forest / K-Means），不是神經網路或強化學習。
          </p>
        </div>

      </div>
    </div>
  );
}

/* ── Main Page ─────────────────────────────────────────── */
export default function AnalysisPage() {
  const { scenarios } = useScenarios();
  const [tab, setTab] = useState('sensitivity');
  const [showMethodology, setShowMethodology] = useState(false);

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">進階分析</h1>
          <p className="text-sm text-[var(--color-text-muted)] mt-1">
            敏感度掃描、反事實比較、機器學習聚類與特徵分析
          </p>
        </div>
        <button onClick={() => setShowMethodology(!showMethodology)}
          className="px-3 py-1.5 rounded text-xs border border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-white transition-colors">
          {showMethodology ? '隱藏' : '📖 方法論說明'}
        </button>
      </div>

      {showMethodology && <MethodologyPanel />}

      {/* Tab bar */}
      <div className="flex gap-1 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-1">
        {TABS.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={`flex-1 px-4 py-2 rounded-md text-sm transition-colors ${
              tab === t.id ? 'bg-blue-600/20 text-blue-400 font-medium' : 'text-[var(--color-text-muted)] hover:bg-[var(--color-border)]/30'
            }`}>
            <span className="mr-1.5">{t.icon}</span>{t.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {tab === 'sensitivity' && <SensitivityTab scenarios={scenarios} />}
      {tab === 'counterfactual' && <CounterfactualTab scenarios={scenarios} />}
      {tab === 'ml' && <MLTab scenarios={scenarios} />}
    </div>
  );
}
