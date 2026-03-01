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
                        <div className="text-[var(--color-text-muted)]">ROC殘餘</div>
                        <div className="font-mono font-bold text-lg">{(c.centroid.roc_total_strength * 100).toFixed(0)}%</div>
                      </div>
                      <div className="text-center">
                        <div className="text-[var(--color-text-muted)]">PLA殘餘</div>
                        <div className="font-mono font-bold text-lg">{(c.centroid.pla_total_strength * 100).toFixed(0)}%</div>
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
      <p className="text-[var(--color-text-muted)]">
        本頁三種分析均基於蒙地卡羅模擬（MC）的統計方法，不使用 PyTorch 或神經網路。
        分析模組透過大量重複模擬，用統計方法找出參數影響與失敗模式。
      </p>

      <div className="border-t border-[var(--color-border)] pt-4">
        <h4 className="font-bold text-emerald-400 mb-2">📈 敏感度分析（Sensitivity Analysis）</h4>
        <p className="text-[var(--color-text-muted)]">
          選擇一個參數（例如佈雷密度），從最小值掃到最大值，每個值跑 N 場蒙地卡羅模擬，記錄勝率。
          畫出「參數值 vs 勝率」折線圖，藍色帶狀是 95% 信賴區間。
        </p>
        <div className="mt-2 bg-[#0d1117] rounded p-3 font-mono text-xs text-[var(--color-text-muted)]">
          做法：佈雷密度 = 0, 10, 20, ..., 100<br/>
          每個值 → 跑 50 場 MC → 統計勝率<br/>
          總計 11 × 50 = 550 場模擬<br/>
          輸出：折線圖 + 相關係數 + 轉折點 + 達 50% 勝率的門檻值
        </div>
      </div>

      <div className="border-t border-[var(--color-border)] pt-4">
        <h4 className="font-bold text-emerald-400 mb-2">🔄 反事實分析（Counterfactual Analysis）</h4>
        <p className="text-[var(--color-text-muted)]">
          「如果...會怎樣？」的分析。選擇一個基線情境，定義多組假設修改（例如「增加佈雷至 80」
          或「美國中度支援」），分別跑 MC 並比較與基線的勝率差異。
          使用相同隨機種子確保差異來自參數變化而非隨機波動。
        </p>
        <div className="mt-2 bg-[#0d1117] rounded p-3 font-mono text-xs text-[var(--color-text-muted)]">
          做法：基線情境 → 跑 100 場 MC (seed=42) → 勝率 31%<br/>
          修改情境 A → 跑 100 場 MC (seed=42) → 勝率 45% → Δ = +14%<br/>
          修改情境 B → 跑 100 場 MC (seed=42) → 勝率 52% → Δ = +21%<br/>
          顯著性判斷：|Δ| {'>'} 基線信賴區間寬度 → 標記為顯著 ✱
        </div>
      </div>

      <div className="border-t border-[var(--color-border)] pt-4">
        <h4 className="font-bold text-emerald-400 mb-2">🧠 ML 分析（Machine Learning）</h4>
        <p className="text-[var(--color-text-muted)]">
          兩項機器學習分析，使用 scikit-learn 函式庫：
        </p>
        <div className="mt-2 space-y-3">
          <div>
            <span className="font-medium text-purple-400">失敗模式聚類（K-Means）：</span>
            <span className="text-[var(--color-text-muted)]">
              篩選 PLA 勝利的模擬結果，用存活天數、ROC 殘餘兵力、PLA 殘餘兵力三個維度做 K-Means 聚類，
              自動歸類出 3 種典型失敗模式（例如「快速突破潰敗」「兵力消耗殆盡」「防禦體系瓦解」）。
            </span>
          </div>
          <div>
            <span className="font-medium text-purple-400">關鍵因素分析（Random Forest）：</span>
            <span className="text-[var(--color-text-muted)]">
              隨機擾動 6 個參數各 20 組，每組跑 50 場 MC，共 1000 場。
              用隨機森林迴歸模型學習「參數 → 勝率」的關係，
              提取各參數的特徵重要性分數，找出影響勝率最大的關鍵槓桿。
            </span>
          </div>
        </div>
        <div className="mt-3 bg-[#0d1117] rounded p-3 font-mono text-xs text-[var(--color-text-muted)]">
          注意：這三種分析都不是 AI / PyTorch / 強化學習。<br/>
          它們是統計分析（MC + 信賴區間）和傳統機器學習（sklearn）。<br/>
          RL 強化學習需要「動作空間」（部隊可以做什麼決策），<br/>
          屬於未來的 Phase 4C，與本頁分析互補但不相同。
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
