import React, { useState, useEffect } from 'react';
import { useScenarios } from '../../hooks/useScenarios';
import api from '../../utils/api';

const OUTCOME_LABELS = {
  ROC_WIN:              { text: 'ROC 勝利',   color: '#3b82f6' },
  PLA_WIN:              { text: 'PLA 勝利',   color: '#ef4444' },
  STALEMATE:            { text: '僵持',       color: '#d97706' },
  POLITICAL_COLLAPSE:   { text: '政治瓦解',   color: '#ef4444' },
  ECONOMIC_SURRENDER:   { text: '經濟投降',   color: '#f97316' },
  NUCLEAR_COERCION:     { text: '核威懾停火', color: '#a855f7' },
  NEGOTIATED_CEASEFIRE: { text: '外交停火',   color: '#14b8a6' },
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
                  <span className="flex flex-col">
                    <span className="text-gray-300">{e.message}</span>
                    {e.type === 'EVENT' && e.effects && Object.keys(e.effects).length > 0 && (
                      <span className="text-[10px] text-yellow-500/70 mt-0.5">{formatEffects(e.effects)}</span>
                    )}
                  </span>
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

      {/* Map Replay */}
      {result && result.turn_snapshots && result.turn_snapshots.length > 0 && (
        <MapReplay snapshots={result.turn_snapshots} events={result.events} />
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

const EFFECT_LABELS = {
  roc_hit_rate_mult:            (v) => `ROC命中×${v}`,
  roc_concentration_mult:       (v) => `ROC集中×${v}`,
  roc_morale_mult:              (v) => `ROC士氣×${v}`,
  roc_intel_quality_delta:      (v) => `ROC情報${v > 0 ? '+' : ''}${v}`,
  roc_air_sortie_mult:          (v) => `ROC出擊×${v}`,
  roc_air_defense_strength_mult:(v) => `ROC防空×${v}`,
  roc_ammo_supply_mult:         (v) => `ROC彈藥×${v}`,
  pla_supply_mult:              (v) => `PLA補給×${v}`,
  pla_ammo_supply_mult:         (v) => `PLA彈藥×${v}`,
  pla_ammo_supply_today:        (v) => v === 0 ? 'PLA補給清零' : `PLA補給=${v}`,
  pla_concentration_mult:       (v) => `PLA集中×${v}`,
  pla_radar_efficiency:         (v) => `PLA雷達${v > 0 ? '+' : ''}${v}`,
  pla_radar_efficiency_delta:   (v) => `PLA雷達${v > 0 ? '+' : ''}${v}`,
  roc_hit_rate_delta:           (v) => `ROC命中${v > 0 ? '+' : ''}${v}`,
  pla_missile_skip_prob:        (v) => `PLA飛彈跳過機率+${v}`,
};

function formatEffects(effects) {
  return Object.entries(effects)
    .map(([k, v]) => EFFECT_LABELS[k] ? EFFECT_LABELS[k](v) : `${k}=${v}`)
    .join(' · ');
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
  const s = {
    INIT:         'bg-blue-900 text-blue-300',
    END:          'bg-amber-900 text-amber-300',
    MINE:         'bg-red-900 text-red-300',
    DESTROYED:    'bg-red-900 text-red-300',
    INTERVENTION: 'bg-purple-900 text-purple-300',
    PHASE_CHANGE: 'bg-cyan-900 text-cyan-300',
    WEATHER:      'bg-gray-700 text-gray-300',
    RETREAT:      'bg-orange-900 text-orange-300',
    NUCLEAR:      'bg-purple-950 text-purple-200',
    DECAPITATION: 'bg-red-950 text-red-200',
    BLOCKADE:     'bg-yellow-900 text-yellow-300',
    STALEMATE:    'bg-amber-800 text-amber-200',
  };
  return <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono shrink-0 ${s[type]||'bg-gray-800 text-gray-400'}`}>{type}</span>;
}

// ── 台灣地圖回放 ─────────────────────────────────────────────────────────

// 宏觀 region 在 SVG 內的中心點與散佈範圍
const REGION_ZONE = {
  NORTH:   { cx: 88,  cy: 58,  rx: 36, ry: 40 },
  CENTRAL: { cx: 78,  cy: 148, rx: 30, ry: 38 },
  SOUTH:   { cx: 88,  cy: 232, rx: 34, ry: 40 },
  EAST:    { cx: 148, cy: 155, rx: 16, ry: 90 },
};

const BEACH_REGION = {
  BEACH_JINSHAN:'NORTH', BEACH_BALI_TAMSUI:'NORTH', BEACH_ZHUWEI:'NORTH',
  BEACH_TAOYUAN:'NORTH', BEACH_HSINCHU:'NORTH',
  BEACH_TAICHUNG:'CENTRAL', BEACH_BUDAI:'CENTRAL',
  BEACH_TAINAN:'SOUTH', BEACH_SIZIHWAN:'SOUTH', BEACH_KAOHSIUNG_ZUOYING:'SOUTH',
  BEACH_JIALUTANG:'SOUTH', BEACH_JIA_DONG:'SOUTH', BEACH_HENGCHUN:'SOUTH',
  BEACH_YILAN_ZHUANGWEI:'EAST', BEACH_QIXINGTAN:'EAST',
  BEACH_ZHIBEN:'EAST',
};

// 用 unit id hash 產生 region 內固定位移，避免每次跳動
function hashJitter(id, rx, ry) {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) & 0xffff;
  const angle = (h % 360) * Math.PI / 180;
  const r = ((h >> 4) % 100) / 100;
  return { dx: Math.cos(angle) * rx * r * 0.8, dy: Math.sin(angle) * ry * r * 0.8 };
}

function getUnitXY(unit) {
  const sub = unit.sub_region;
  const macroKey = (sub && BEACH_REGION[sub]) || unit.region || 'NORTH';
  const zone = REGION_ZONE[macroKey] || REGION_ZONE['NORTH'];
  // AT_SEA = 運輸艦在海上；PLA NONE/null = 海軍/潛艦/火箭軍（尚未登陸），也放海峽側
  const lp = unit.landing_phase;
  const atSea = lp === 'AT_SEA'
    || (unit.side === 'PLA' && (!lp || lp === 'NONE'));
  const { dx, dy } = hashJitter(unit.id, zone.rx, zone.ry);
  const baseX = atSea ? zone.cx - zone.rx - 22 : zone.cx;
  return { x: baseX + dx, y: zone.cy + dy };
}

const WEATHER_ICON = { CLEAR:'☀', CLOUDY:'☁', RAIN:'🌧', STORM:'⛈', TYPHOON:'🌀' };

function MapReplay({ snapshots, events }) {
  const [turn, setTurn] = useState(1);
  const snap = snapshots[Math.min(turn - 1, snapshots.length - 1)];
  const eventsThisTurn = events.filter(e => e.turn === snap.turn && e.type !== 'INIT');

  const activeUnits = snap.units.filter(u => u.is_active && !u.is_destroyed);

  return (
    <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-[var(--color-text-muted)]">戰況地圖回放</h3>
        <span className="text-xs text-[var(--color-text-muted)]">
          {WEATHER_ICON[snap.weather] || ''} T{snap.turn} / 第 {snap.day} 天
        </span>
      </div>

      <div className="flex gap-4">
        {/* SVG 台灣地圖 */}
        <svg viewBox="0 0 200 300" className="w-40 shrink-0" style={{ background: '#0a1628', borderRadius: 8 }}>
          {/* 海洋背景已是 svg bg，這裡畫台灣本島輪廓 */}
          <polygon
            points="100,8 148,26 162,72 165,140 158,216 130,278 95,288 58,268 42,216 38,146 44,76 65,36"
            fill="#1e3a2f" stroke="#2d5c48" strokeWidth="1.5"
          />
          {/* 區域標籤 */}
          {Object.entries(REGION_ZONE).map(([name, z]) => (
            <text key={name} x={z.cx} y={z.cy} textAnchor="middle" dominantBaseline="middle"
              fontSize="8" fill="#4ade8055" fontWeight="bold">{name}</text>
          ))}
          {/* 單位圓點 */}
          {activeUnits.map(u => {
            const { x, y } = getUnitXY(u);
            const color = u.side === 'ROC' ? '#3b82f6' : '#ef4444';
            const r = 3 + u.strength * 2.5;
            const opacity = 0.4 + u.strength * 0.6;
            return (
              <circle key={u.id} cx={x} cy={y} r={r}
                fill={color} opacity={opacity} stroke={color} strokeWidth="0.5">
                <title>{u.name} ({u.side}) str:{(u.strength*100).toFixed(0)}%</title>
              </circle>
            );
          })}
        </svg>

        {/* 右側資訊欄 */}
        <div className="flex-1 flex flex-col justify-between text-xs">
          {/* 兵力統計 */}
          <div className="space-y-2">
            {['ROC','PLA'].map(side => {
              const color = side === 'ROC' ? '#3b82f6' : '#ef4444';
              const alive = activeUnits.filter(u => u.side === side);
              const avgStr = alive.length
                ? alive.reduce((s,u) => s + u.strength, 0) / alive.length
                : 0;
              return (
                <div key={side}>
                  <div className="flex justify-between mb-0.5" style={{ color }}>
                    <span>{side} 存活 {alive.length} 單位</span>
                    <span>均戰力 {(avgStr*100).toFixed(0)}%</span>
                  </div>
                  <div className="w-full bg-gray-700 rounded-full h-1.5">
                    <div className="h-1.5 rounded-full transition-all duration-300"
                      style={{ width: `${avgStr*100}%`, backgroundColor: color }} />
                  </div>
                </div>
              );
            })}
          </div>

          {/* 本回合事件 */}
          <div className="mt-2">
            <div className="text-[var(--color-text-muted)] mb-1">本回合事件</div>
            <div className="space-y-0.5 max-h-20 overflow-y-auto">
              {eventsThisTurn.length === 0
                ? <span className="text-gray-600">無</span>
                : eventsThisTurn.map((e, i) => (
                  <div key={i} className="text-gray-400 truncate">{e.message}</div>
                ))
              }
            </div>
          </div>

          {/* 圖例 */}
          <div className="flex gap-3 mt-2 text-[10px] text-[var(--color-text-muted)]">
            <span><span className="inline-block w-2 h-2 rounded-full bg-blue-500 mr-1" />ROC</span>
            <span><span className="inline-block w-2 h-2 rounded-full bg-red-500 mr-1" />PLA</span>
            <span>圓圈大小 = 戰力</span>
          </div>
        </div>
      </div>

      {/* 回合滑桿 */}
      <div className="mt-3">
        <input type="range" min={1} max={snapshots.length} value={turn}
          onChange={e => setTurn(Number(e.target.value))}
          className="w-full accent-emerald-500" />
        <div className="flex justify-between text-[10px] text-[var(--color-text-muted)] mt-0.5">
          <span>T1</span>
          <span className="text-emerald-400 font-mono">T{snap.turn} 第{snap.day}天</span>
          <span>T{snapshots.length}</span>
        </div>
      </div>
    </div>
  );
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
