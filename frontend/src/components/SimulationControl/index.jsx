import React, { useState, useEffect } from 'react';
import { useScenarios } from '../../hooks/useScenarios';
import api from '../../utils/api';

const OUTCOME_LABELS = {
  ROC_WIN: { text: 'ROC 勝利', color: '#3b82f6' },
  PLA_WIN: { text: 'PLA 勝利', color: '#ef4444' },
  STALEMATE: { text: '僵持', color: '#d97706' },
};

export default function SimulationControl() {
  const { scenarios, loading: loadingScenarios } = useScenarios();
  const [selectedId, setSelectedId] = useState('');
  const [seed, setSeed] = useState('');
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [showLog, setShowLog] = useState(false);

  useEffect(() => {
    if (scenarios.length > 0 && !selectedId) setSelectedId(scenarios[0].scenario_id);
  }, [scenarios]);

  const runSim = async () => {
    if (!selectedId) return;
    setRunning(true); setResult(null); setError(null);
    try {
      const res = await api.post('/simulations/run', { scenario_id: selectedId, random_seed: seed ? parseInt(seed) : null });
      setResult(res.data);
    } catch (e) { setError(e.response?.data?.detail || '模擬執行失敗'); }
    finally { setRunning(false); }
  };

  const oc = result ? OUTCOME_LABELS[result.outcome] || { text: result.outcome, color: '#888' } : null;

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
        <h3 className="text-sm font-medium text-[var(--color-text-muted)] mb-3">模擬控制</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">選擇情境</label>
            <select value={selectedId} onChange={e => setSelectedId(e.target.value)}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
              {loadingScenarios && <option>載入中...</option>}
              {scenarios.map(s => <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">隨機種子 (選填)</label>
            <input type="number" value={seed} onChange={e => setSeed(e.target.value)} placeholder="自動"
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm" />
          </div>
          <div className="flex items-end">
            <button onClick={runSim} disabled={running || !selectedId}
              className="w-full px-4 py-2 rounded font-medium text-sm transition-colors disabled:opacity-50 text-white"
              style={{ backgroundColor: running ? '#374151' : '#059669' }}>
              {running ? '模擬執行中...' : '▶ 開始模擬'}
            </button>
          </div>
        </div>
        {error && <div className="mt-2 text-red-400 text-sm">{error}</div>}
      </div>

      {/* Result */}
      {result && (
        <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-[var(--color-text-muted)]">模擬結果</h3>
            <span className="px-3 py-1 rounded-full text-sm font-bold" style={{ backgroundColor: oc.color + '20', color: oc.color }}>{oc.text}</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
            <Stat label="存活天數" value={result.survival_days} unit="天" />
            <Stat label="總回合數" value={result.total_turns} unit="回合" />
            <Stat label="戰鬥次數" value={result.combat_engagements} unit="次" />
            <Stat label="結束原因" value={result.end_reason} small />
          </div>
          <div className="grid grid-cols-2 gap-3 mb-4">
            <ForceBar label="ROC" units={result.roc_units_remaining} str={result.roc_total_strength} total={8} color="#3b82f6" />
            <ForceBar label="PLA" units={result.pla_units_remaining} str={result.pla_total_strength} total={7} color="#ef4444" />
          </div>
          <div className="mb-3">
            <h4 className="text-xs font-medium text-[var(--color-text-muted)] mb-2">關鍵事件</h4>
            <div className="space-y-1 max-h-48 overflow-y-auto pr-2 custom-scrollbar">
              {(result.events || []).map((e, i) => (
                <div key={i} className="flex items-start gap-2 text-xs">
                  <span className="text-[var(--color-text-muted)] font-mono w-10 shrink-0">T{e.turn}</span>
                  <Badge type={e.type} />
                  <span className="text-gray-300">{e.message}</span>
                </div>
              ))}
            </div>
          </div>
          <button onClick={() => setShowLog(!showLog)} className="text-xs text-emerald-400 hover:text-emerald-300">
            {showLog ? '▼ 隱藏戰鬥日誌' : '▶ 展開戰鬥日誌'} ({result.combat_engagements} 筆)
          </button>
          {showLog && (
            <div className="mt-2 space-y-1 max-h-64 overflow-y-auto pr-2 custom-scrollbar">
              {(result.combat_log || []).map((l, i) => (
                <div key={i} className="text-xs py-1 border-b border-[var(--color-border)] text-gray-400">
                  <span className="font-mono text-[var(--color-text-muted)] mr-2">T{l.turn}</span>
                  <span className="text-emerald-400 mr-1">[{l.combat_type}]</span>{l.summary}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Unit details */}
      {result && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <UnitList title="ROC 部隊狀態" units={result.roc_units} color="#3b82f6" />
          <UnitList title="PLA 部隊狀態" units={result.pla_units} color="#ef4444" />
        </div>
      )}

      {/* Legend */}
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
        <div className="grid grid-cols-4 gap-4 text-xs">
          <div>
            <div className="font-medium text-[var(--color-text-muted)] mb-2 border-l-2 border-emerald-500 pl-2">識別 (IFF)</div>
            <div className="space-y-1">
              <div className="flex items-center gap-2"><span className="w-4 h-4 border-2 border-blue-500 bg-blue-900/50 rounded-sm" /> 我方部隊</div>
              <div className="flex items-center gap-2"><span className="w-4 h-4 border-2 border-red-500 bg-red-900/50 rounded-sm" /> 敵方部隊</div>
            </div>
          </div>
          <div>
            <div className="font-medium text-[var(--color-text-muted)] mb-2 border-l-2 border-emerald-500 pl-2">兵種符號</div>
            <div className="space-y-1">
              {[['╳','步兵'],['○','裝甲'],['●','砲兵'],['△','火箭軍'],['⚓','海軍'],['✦','空軍']].map(([s,n])=>(
                <div key={n} className="flex items-center gap-2"><span className="text-blue-400 font-bold">{s}</span> {n}</div>
              ))}
            </div>
          </div>
          <div>
            <div className="font-medium text-[var(--color-text-muted)] mb-2 border-l-2 border-emerald-500 pl-2">編制階層</div>
            <div className="space-y-1">
              {[['XX','師級'],['X','旅級'],['III','團級'],['II','營級'],['I','連級']].map(([s,n])=>(
                <div key={n} className="flex items-center gap-2"><span className="text-red-400 font-bold text-xs">{s}</span> {n}</div>
              ))}
            </div>
          </div>
          <div>
            <div className="font-medium text-[var(--color-text-muted)] mb-2 border-l-2 border-emerald-500 pl-2">部隊狀態</div>
            <div className="space-y-1">
              {[['⚔','戰力'],['🎯','士氣'],['📦','彈藥']].map(([s,n])=>(
                <div key={n} className="flex items-center gap-2"><span className="text-emerald-400">{s}</span> {n}</div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, unit, small }) {
  return (
    <div className="bg-[var(--color-bg)] rounded-lg p-3">
      <div className="text-xs text-[var(--color-text-muted)]">{label}</div>
      {small ? <div className="text-sm font-medium mt-1 text-gray-300">{value}</div>
        : <div className="text-xl font-bold text-emerald-400 mt-1">{value} <span className="text-xs font-normal text-[var(--color-text-muted)]">{unit}</span></div>}
    </div>
  );
}

function ForceBar({ label, units, str, total, color }) {
  return (
    <div className="p-3 rounded-lg" style={{ backgroundColor: color + '15', borderLeft: `3px solid ${color}` }}>
      <div className="text-xs mb-1" style={{ color }}>{label} 部隊</div>
      <div className="text-lg font-bold" style={{ color }}>{units} 存活</div>
      <div className="text-xs text-[var(--color-text-muted)]">總戰力: {(str * 100).toFixed(0)}%</div>
      <div className="w-full bg-gray-700 rounded-full h-2 mt-1">
        <div className="h-2 rounded-full" style={{ width: `${Math.max(2, str / total * 100)}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}

function Badge({ type }) {
  const s = { INIT:'bg-blue-900 text-blue-300', END:'bg-amber-900 text-amber-300', MINE:'bg-red-900 text-red-300', DESTROYED:'bg-red-900 text-red-300', INTERVENTION:'bg-purple-900 text-purple-300', PHASE_CHANGE:'bg-cyan-900 text-cyan-300', WEATHER:'bg-gray-700 text-gray-300' };
  return <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono shrink-0 ${s[type]||'bg-gray-800 text-gray-400'}`}>{type}</span>;
}

function UnitList({ title, units, color }) {
  return (
    <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
      <h4 className="text-sm font-medium mb-2" style={{ color }}>{title}</h4>
      <div className="space-y-2">
        {(units || []).map((u, i) => (
          <div key={i} className={`flex items-center justify-between text-xs py-1.5 px-2 rounded ${u.is_active ? 'bg-[var(--color-bg)]' : 'bg-red-900/20 line-through opacity-50'}`}>
            <div className="flex items-center gap-2">
              <span className="font-medium">{u.name}</span>
              <span className="text-[var(--color-text-muted)]">{u.echelon}</span>
            </div>
            <div className="flex items-center gap-3 text-[var(--color-text-muted)]">
              <span>⚔{(u.strength*100).toFixed(0)}%</span>
              <span>🎯{(u.morale*100).toFixed(0)}%</span>
              <span>📦{(u.ammo*100).toFixed(0)}%</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
