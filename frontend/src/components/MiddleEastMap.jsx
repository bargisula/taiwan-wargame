import React, { useState, useEffect, useRef, useCallback, useReducer } from 'react';

const ME_BOUNDS = [20.0, 5.0, 80.0, 48.0];

const SIDE_COLORS = {
  IRAN:        { fill: '#7f1d1d', stroke: '#ef4444' },
  IRAN_ALLIED: { fill: '#4c1d24', stroke: '#f87171' },
  IRAN_PROXY:  { fill: '#5b2333', stroke: '#fca5a5' },
  US_ALLIED:   { fill: '#1e3a5f', stroke: '#60a5fa' },
  NATO:        { fill: '#1e3558', stroke: '#93c5fd' },
  NEUTRAL:     { fill: '#1c2333', stroke: '#475569' },
};

const FACILITY_COLORS = {
  NUCLEAR_ENRICHMENT: '#fbbf24',
  NUCLEAR_RESEARCH:   '#f59e0b',
  NUCLEAR_POWER:      '#d97706',
  AIR_BASE:           '#38bdf8',
  NAVAL_BASE:         '#a78bfa',
  CARRIER_GROUP:      '#818cf8',
  MISSILE_BASE:       '#f87171',
  COMMAND_CENTER:     '#fbbf24',
  OIL_TERMINAL:       '#fb923c',
  CHOKE_POINT:        '#facc15',
};

// ── 國家資訊（名稱、首都、主要打擊目標）──────────────────────────────
const COUNTRY_INFO = [
  { id: 'IRAN',         name: '伊朗',     capital: '德黑蘭',   clat: 35.70, clng: 51.42,  nlat: 32.0,  nlng: 54.0,  side: 'IRAN' },
  { id: 'IRAQ',         name: '伊拉克',   capital: '巴格達',   clat: 33.34, clng: 44.40,  nlat: 33.5,  nlng: 43.5,  side: 'IRAN_ALLIED' },
  { id: 'SAUDI_ARABIA', name: '沙烏地',   capital: '利雅德',   clat: 24.69, clng: 46.72,  nlat: 24.0,  nlng: 45.0,  side: 'US_ALLIED' },
  { id: 'KUWAIT',       name: '科威特',   capital: '科威特市', clat: 29.37, clng: 47.97,  nlat: 29.5,  nlng: 47.8,  side: 'US_ALLIED' },
  { id: 'QATAR',        name: '卡達',     capital: '多哈',     clat: 25.29, clng: 51.53,  nlat: 25.5,  nlng: 51.2,  side: 'US_ALLIED' },
  { id: 'UAE',          name: 'UAE',      capital: '阿布達比', clat: 24.47, clng: 54.37,  nlat: 24.8,  nlng: 54.0,  side: 'US_ALLIED' },
  { id: 'BAHRAIN',      name: '巴林',     capital: '麥納瑪',   clat: 26.22, clng: 50.59,  nlat: 26.4,  nlng: 50.4,  side: 'US_ALLIED' },
  { id: 'OMAN',         name: '阿曼',     capital: '馬斯喀特', clat: 23.61, clng: 58.59,  nlat: 22.5,  nlng: 58.0,  side: 'NEUTRAL' },
  { id: 'YEMEN',        name: '葉門',     capital: '薩那',     clat: 15.35, clng: 44.19,  nlat: 16.0,  nlng: 46.0,  side: 'IRAN_PROXY' },
  { id: 'JORDAN',       name: '約旦',     capital: '安曼',     clat: 31.95, clng: 35.93,  nlat: 31.5,  nlng: 36.8,  side: 'US_ALLIED' },
  { id: 'SYRIA',        name: '敘利亞',   capital: '大馬士革', clat: 33.51, clng: 36.29,  nlat: 35.0,  nlng: 38.5,  side: 'IRAN_ALLIED' },
  { id: 'LEBANON',      name: '黎巴嫩',   capital: '貝魯特',   clat: 33.89, clng: 35.50,  nlat: 34.1,  nlng: 35.3,  side: 'IRAN_ALLIED' },
  { id: 'ISRAEL',       name: '以色列',   capital: '特拉維夫', clat: 32.07, clng: 34.78,  nlat: 31.8,  nlng: 34.9,  side: 'US_ALLIED' },
  { id: 'TURKEY',       name: '土耳其',   capital: '安卡拉',   clat: 39.93, clng: 32.87,  nlat: 39.5,  nlng: 35.0,  side: 'NATO' },
  { id: 'AFGHANISTAN',  name: '阿富汗',   capital: '喀布爾',   clat: 34.52, clng: 69.17,  nlat: 34.0,  nlng: 66.0,  side: 'NEUTRAL' },
  { id: 'PAKISTAN',     name: '巴基斯坦', capital: '伊斯蘭堡', clat: 33.72, clng: 73.09,  nlat: 30.0,  nlng: 69.5,  side: 'NEUTRAL' },
];

// ── 主要打擊目標 ─────────────────────────────────────────────────────────
const STRIKE_TARGETS = [
  { id: 'IR_NATANZ_NUCLEAR',   name: '納坦茲 T1',   priority: 1 },
  { id: 'IR_FORDOW_NUCLEAR',   name: '福爾多 T2',   priority: 1 },
  { id: 'IR_ISFAHAN_NUCLEAR',  name: '伊斯法罕 T3', priority: 2 },
  { id: 'IR_BUSHEHR_NUCLEAR',  name: '布什爾 T4',   priority: 2 },
  { id: 'IR_BANDAR_ABBAS_NB',  name: '班達爾阿巴斯 T5', priority: 3 },
  { id: 'IR_KHARK_ISLAND',     name: '哈爾克島 T6', priority: 3 },
  { id: 'IR_TEHRAN_CMD',       name: '德黑蘭 T7',   priority: 2 },
  { id: 'IR_MISSILE_PARCHIN',  name: '帕爾欽 T8',   priority: 2 },
];
const STRIKE_TARGET_IDS = new Set(STRIKE_TARGETS.map(t => t.id));

const W = 640, H = 480, PAD = 28;

function proj(lng, lat) {
  return [
    PAD + ((lng - ME_BOUNDS[0]) / (ME_BOUNDS[2] - ME_BOUNDS[0])) * (W - 2 * PAD),
    PAD + ((ME_BOUNDS[3] - lat) / (ME_BOUNDS[3] - ME_BOUNDS[1])) * (H - 2 * PAD),
  ];
}

function toPath(geo) {
  const ring = r =>
    r.map(([lng, lat], i) => {
      const [x, y] = proj(lng, lat);
      return `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ') + ' Z';
  if (geo.type === 'Polygon') return geo.coordinates.map(ring).join(' ');
  if (geo.type === 'MultiPolygon') return geo.coordinates.flat().map(ring).join(' ');
  return '';
}

const LABELED_FACILITIES = {
  IR_NATANZ_NUCLEAR:         { dir: 'NE', label: '納坦茲 / 鈾濃縮' },
  IR_FORDOW_NUCLEAR:         { dir: 'N',  label: '福爾多 / 地下設施' },
  IR_TEHRAN_CMD:             { dir: 'N',  label: '德黑蘭 / IRGC指揮' },
  IR_BANDAR_ABBAS_NB:        { dir: 'S',  label: '班達爾阿巴斯 / IRGC海軍' },
  IR_KHARK_ISLAND:           { dir: 'W',  label: '哈爾克島 / 石油' },
  IR_HORMUZ_STRAIT:          { dir: 'SE', label: '霍爾木茲海峽' },
  US_AL_UDEID_AB:            { dir: 'S',  label: '烏代德 / CENTCOM' },
  US_AL_DHAFRA_AB:           { dir: 'SE', label: '阿爾達夫拉 / F-22' },
  US_FIFTH_FLEET_BAHRAIN:    { dir: 'W',  label: '第五艦隊 / 巴林' },
  USS_GERALD_FORD_CVN78:     { dir: 'N',  label: 'CVN-78 福特號' },
  USS_ABRAHAM_LINCOLN_CVN72: { dir: 'E',  label: 'CVN-72 林肯號' },
  IL_NEVATIM_AB:             { dir: 'W',  label: '內瓦提姆 / F-35I' },
};

const DIR_OFFSETS = {
  N:  { ox:  0,  oy: -22 }, NE: { ox:  20, oy: -16 }, E:  { ox:  28, oy:  0 },
  SE: { ox:  20, oy:  16 }, S:  { ox:  0,  oy:  24 }, SW: { ox: -20, oy:  16 },
  W:  { ox: -28, oy:  0 }, NW: { ox: -20, oy: -16 },
};

function FacLabel({ x, y, fac }) {
  const cfg = LABELED_FACILITIES[fac.properties.id];
  if (!cfg) return null;
  const off = DIR_OFFSETS[cfg.dir];
  const lx = x + off.ox, ly = y + off.oy;
  const side = fac.properties.side;
  const c = side === 'IRAN' ? '#fca5a5' : side === 'US' ? '#93c5fd' : '#86efac';
  const anchor = off.ox > 0 ? 'start' : off.ox < 0 ? 'end' : 'middle';
  return (
    <g style={{ pointerEvents: 'none' }}>
      <line x1={x} y1={y} x2={lx} y2={ly} stroke={c} strokeWidth="0.4" strokeOpacity="0.6"
        vectorEffect="non-scaling-stroke" />
      <text x={lx + (off.ox > 0 ? 2 : off.ox < 0 ? -2 : 0)} y={ly + 1.5}
        fill={c} fontSize="3.8" fillOpacity="0.9" textAnchor={anchor}
        style={{ userSelect: 'none' }}>
        {cfg.label}
      </text>
    </g>
  );
}

const STRATEGIC_LABELS = [
  { name: '波斯灣',   lat: 27.00, lng: 51.50, type: 'SEA' },
  { name: '阿拉伯海', lat: 17.00, lng: 62.00, type: 'SEA' },
  { name: '紅海',     lat: 22.00, lng: 38.50, type: 'SEA' },
  { name: '裏海',     lat: 41.00, lng: 51.00, type: 'SEA' },
];

const TERRITORY_LEGEND = [
  { color: '#ef4444', label: '伊朗' },
  { color: '#f87171', label: '伊朗同盟 (伊拉克/敘利亞/黎巴嫩)' },
  { color: '#fca5a5', label: '伊朗代理 (葉門胡塞)' },
  { color: '#60a5fa', label: '美國同盟 (沙烏地/卡達/UAE等)' },
  { color: '#93c5fd', label: 'NATO (土耳其)' },
  { color: '#475569', label: '中立 (阿富汗/巴基斯坦)' },
];

const FACILITY_LEGEND = [
  { color: '#fbbf24', label: '核設施' },
  { color: '#f87171', label: '飛彈基地' },
  { color: '#38bdf8', label: '空軍基地' },
  { color: '#a78bfa', label: '海軍基地' },
  { color: '#818cf8', label: '航母打擊群' },
  { color: '#fb923c', label: '石油設施' },
  { color: '#facc15', label: '戰略要點' },
];

function LayerBtn({ icon, label, active, onClick }) {
  return (
    <button onClick={onClick} title={label}
      className={`w-8 h-8 rounded flex items-center justify-center text-sm transition-all border ${
        active
          ? 'bg-emerald-900/60 border-emerald-500/50 text-emerald-400'
          : 'bg-[var(--color-surface)] border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-white'
      }`}>
      {icon}
    </button>
  );
}

// ── HP 進度條 ─────────────────────────────────────────────────────────────
function HpBar({ hp, color = '#22c55e' }) {
  const pct = Math.max(0, Math.min(1, hp));
  const c = pct > 0.6 ? color : pct > 0.3 ? '#f59e0b' : '#ef4444';
  return (
    <div className="w-full h-1.5 rounded-full bg-slate-700 overflow-hidden">
      <div style={{ width: `${pct * 100}%`, background: c, height: '100%', transition: 'width 0.4s' }} />
    </div>
  );
}

// ── 打擊結果 Toast ────────────────────────────────────────────────────────
function ResultToast({ result, onClose }) {
  useEffect(() => {
    const t = setTimeout(onClose, 4000);
    return () => clearTimeout(t);
  }, [onClose]);
  if (!result) return null;
  const hit = !result.intercepted && result.damage_dealt > 0;
  return (
    <div className="fixed bottom-4 right-4 z-50 px-4 py-3 rounded-xl text-sm max-w-xs shadow-2xl"
      style={{ background: 'rgba(10,16,28,0.97)', border: `1px solid ${hit ? '#ef4444' : '#475569'}` }}>
      <div className={`font-bold mb-1 ${hit ? 'text-red-400' : 'text-slate-400'}`}>
        {result.intercepted ? '❌ 遭防空攔截' : `💥 打擊成功 傷害 ${(result.damage_dealt * 100).toFixed(0)}%`}
      </div>
      <div className="text-slate-400 text-[11px]">{result.attacker} → {result.target_name}</div>
      {result.target_hp_after !== undefined && (
        <div className="text-slate-500 text-[11px]">目標剩餘 HP：{(result.target_hp_after * 100).toFixed(0)}%</div>
      )}
    </div>
  );
}

// ── 戰鬥模擬面板 ─────────────────────────────────────────────────────────
function CombatPanel() {
  const [open, setOpen]           = useState(false);
  const [state, setState]         = useState(null);
  const [loading, setLoading]     = useState(false);
  const [selectedAttacker, setSelectedAttacker] = useState('');
  const [selectedTarget,   setSelectedTarget]   = useState('');
  const [toast, setToast]         = useState(null);
  const logRef = useRef(null);

  const fetchState = useCallback(async () => {
    try {
      const r = await fetch('/api/me-combat/state');
      if (r.ok) setState(await r.json());
    } catch (_) {}
  }, []);

  useEffect(() => { if (open && !state) fetchState(); }, [open, state, fetchState]);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [state?.log?.length]);

  const post = async (url, body = {}) => {
    setLoading(true);
    try {
      const r = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (data.state) setState(data.state);
      else if (data.turn !== undefined) setState(data);
      return data;
    } catch (_) {
    } finally {
      setLoading(false);
    }
  };

  const doStrike = async () => {
    if (!selectedAttacker || !selectedTarget) return;
    const res = await post('/api/me-combat/us-strike', {
      attacker_id: selectedAttacker, target_id: selectedTarget,
    });
    if (res && !res.error) setToast(res);
  };

  const doEndTurn  = () => post('/api/me-combat/end-turn');
  const doReset    = async () => { await post('/api/me-combat/reset'); setToast(null); };

  // 顏色 helpers
  const phaseColor = (p) =>
    p === 'US_STRIKE' ? 'text-blue-400' : p === 'IRAN_RETALIATE' ? 'text-red-400' : 'text-yellow-400';
  const outcomeColor = (o) =>
    o === 'US_WIN' ? 'text-blue-300' : o === 'IRAN_WIN' ? 'text-red-400' : 'text-yellow-300';
  const logTypeColor = (t) => ({
    strike_hit: 'text-orange-300', intercepted: 'text-slate-400',
    iran_strike: 'text-red-400', event: 'text-yellow-300',
    outcome: 'text-emerald-300', info: 'text-slate-300',
  }[t] || 'text-slate-400');

  // 美軍可打擊單位（AIR / CARRIER_GROUP / MISSILE）
  const usStrikers = state
    ? Object.values(state.us_units).filter(u =>
        ['AIR', 'CARRIER_GROUP', 'MISSILE'].includes(u.unit_type) && u.strength > 0.05)
    : [];

  // 伊朗目標（未摧毀）
  const iranTargets = state
    ? Object.entries(state.iran_facilities).filter(([, f]) => f.hp > 0)
    : [];

  const panelBg = { background: 'rgba(8,14,24,0.97)', border: '1px solid rgba(100,116,139,0.3)' };

  return (
    <div className="mt-2">
      {toast && <ResultToast result={toast} onClose={() => setToast(null)} />}

      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-1.5 px-3 py-1.5 text-[11px] rounded-lg font-medium transition-all
          bg-red-950/50 border border-red-800/50 text-red-300 hover:bg-red-900/60 hover:text-red-200"
      >
        ⚔ 打擊模擬 {open ? '▲' : '▼'}
      </button>

      {open && (
        <div className="mt-1.5 rounded-xl p-3 text-[11px]" style={panelBg}>

          {!state ? (
            <div className="text-slate-500 text-center py-4">載入中...</div>
          ) : (
            <div className="flex flex-col gap-3">

              {/* ── 狀態列 ── */}
              <div className="flex items-center gap-3 flex-wrap">
                <span className="text-slate-400">回合 <span className="text-white font-bold">{state.turn + 1}</span>/{state.max_turns}</span>
                <span className={`font-bold ${phaseColor(state.phase)}`}>
                  {state.phase === 'US_STRIKE'       ? '🇺🇸 美軍打擊' :
                   state.phase === 'IRAN_RETALIATE'  ? '🇮🇷 伊朗反擊' : '⏸ 結束'}
                </span>
                {state.phase === 'US_STRIKE' && !state.outcome && (
                  <span className="text-slate-400">剩餘打擊次數 <span className="text-emerald-400 font-bold">{state.us_strikes_remaining}</span></span>
                )}
                <span className={`ml-auto ${state.hormuz_open ? 'text-emerald-400' : 'text-red-400 font-bold'}`}>
                  {state.hormuz_open ? '🚢 霍爾木茲：開放' : '🔴 霍爾木茲：封鎖！'}
                </span>
              </div>

              {/* ── 結果橫幅 ── */}
              {state.outcome && (
                <div className={`rounded-lg px-3 py-2 text-center font-bold text-sm ${outcomeColor(state.outcome)}`}
                  style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid currentColor', opacity: 0.9 }}>
                  {state.outcome === 'US_WIN'    ? '🇺🇸 美軍勝利' :
                   state.outcome === 'IRAN_WIN'  ? '🇮🇷 伊朗勝利' : '🤝 停火'}
                  <div className="font-normal text-[10px] mt-0.5 opacity-80">{state.outcome_reason}</div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">

                {/* ── 左：打擊操作 ── */}
                <div className="flex flex-col gap-2">
                  <div className="text-slate-300 font-medium">🇺🇸 打擊操作</div>

                  {/* 攻擊單位選擇 */}
                  <div>
                    <div className="text-slate-500 mb-1">選擇攻擊部隊</div>
                    <select
                      value={selectedAttacker}
                      onChange={e => setSelectedAttacker(e.target.value)}
                      disabled={state.phase !== 'US_STRIKE' || !!state.outcome}
                      className="w-full rounded px-1.5 py-1 text-[11px] text-white outline-none disabled:opacity-40"
                      style={{ background: 'rgba(30,40,60,0.9)', border: '1px solid rgba(100,116,139,0.4)' }}
                    >
                      <option value="">— 選擇部隊 —</option>
                      {usStrikers.map(u => (
                        <option key={u.id} value={u.id}>
                          {u.name.length > 20 ? u.name.slice(0, 20) + '…' : u.name}
                          {' '}({(u.strength * 100).toFixed(0)}%)
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* 目標選擇 */}
                  <div>
                    <div className="text-slate-500 mb-1">選擇打擊目標</div>
                    <select
                      value={selectedTarget}
                      onChange={e => setSelectedTarget(e.target.value)}
                      disabled={state.phase !== 'US_STRIKE' || !!state.outcome}
                      className="w-full rounded px-1.5 py-1 text-[11px] text-white outline-none disabled:opacity-40"
                      style={{ background: 'rgba(30,40,60,0.9)', border: '1px solid rgba(100,116,139,0.4)' }}
                    >
                      <option value="">— 選擇目標 —</option>
                      {iranTargets.map(([id, f]) => (
                        <option key={id} value={id}>
                          {f.name} HP:{(f.hp * 100).toFixed(0)}% 硬化:{(f.hardness * 100).toFixed(0)}%
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* 按鈕列 */}
                  <div className="flex gap-1.5 flex-wrap">
                    <button
                      onClick={doStrike}
                      disabled={loading || !selectedAttacker || !selectedTarget || state.phase !== 'US_STRIKE' || !!state.outcome || state.us_strikes_remaining <= 0}
                      className="px-3 py-1.5 rounded font-medium text-white transition-all disabled:opacity-30
                        bg-red-900/70 border border-red-700/60 hover:bg-red-800/80"
                    >
                      ✈ 發動打擊
                    </button>
                    <button
                      onClick={doEndTurn}
                      disabled={loading || state.phase !== 'US_STRIKE' || !!state.outcome}
                      className="px-3 py-1.5 rounded font-medium transition-all disabled:opacity-30
                        bg-slate-800 border border-slate-600 text-slate-300 hover:bg-slate-700"
                    >
                      ⏭ 結束回合
                    </button>
                    <button
                      onClick={doReset}
                      disabled={loading}
                      className="px-2 py-1.5 rounded text-slate-500 hover:text-red-400 transition-colors border border-slate-700 hover:border-red-800"
                      title="重置模擬"
                    >
                      ⟲
                    </button>
                  </div>

                  {/* 美軍基地 HP */}
                  <div>
                    <div className="text-slate-400 font-medium mb-1">🇺🇸 基地/航母狀態</div>
                    {Object.values(state.us_bases).map(b => (
                      <div key={b.name} className="mb-1.5">
                        <div className="flex justify-between text-[10px] mb-0.5">
                          <span className="text-blue-300">{b.name}</span>
                          <span className={b.hp > 0.6 ? 'text-emerald-400' : b.hp > 0.3 ? 'text-yellow-400' : 'text-red-400'}>
                            {(b.hp * 100).toFixed(0)}%
                          </span>
                        </div>
                        <HpBar hp={b.hp} color="#60a5fa" />
                      </div>
                    ))}
                  </div>
                </div>

                {/* ── 右：目標 HP + 戰鬥日誌 ── */}
                <div className="flex flex-col gap-2">
                  <div className="text-slate-300 font-medium">🎯 伊朗目標狀態</div>
                  {Object.entries(state.iran_facilities).map(([id, f]) => (
                    <div key={id} className="mb-1">
                      <div className="flex justify-between text-[10px] mb-0.5">
                        <span className={f.hp <= 0 ? 'text-slate-600 line-through' : 'text-red-300'}>{f.name}</span>
                        <span className={f.hp <= 0 ? 'text-slate-600' : f.hp > 0.5 ? 'text-emerald-400' : f.hp > 0.2 ? 'text-yellow-400' : 'text-red-400'}>
                          {f.hp <= 0 ? '摧毀' : `${(f.hp * 100).toFixed(0)}%`}
                        </span>
                      </div>
                      {f.hp > 0 && <HpBar hp={f.hp} color="#f87171" />}
                    </div>
                  ))}

                  <div className="text-slate-400 font-medium mt-1">📋 戰鬥日誌</div>
                  <div ref={logRef}
                    className="overflow-y-auto flex flex-col gap-0.5"
                    style={{ maxHeight: 140, scrollbarWidth: 'thin' }}>
                    {[...state.log].reverse().map((entry, i) => (
                      <div key={i} className={`text-[10px] leading-relaxed ${logTypeColor(entry.type)}`}>
                        {entry.turn > 0 && <span className="text-slate-600 mr-1">T{entry.turn}</span>}
                        {entry.msg}
                      </div>
                    ))}
                  </div>
                </div>

              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function MiddleEastMap({ className = '' }) {
  const [geoGj, setGeoGj]     = useState(null);
  const [facGj, setFacGj]     = useState(null);
  const [hovTerr, setHovTerr] = useState(null);
  const [hovFac, setHovFac]   = useState(null);
  const [facTip, setFacTip]   = useState(null);
  const [legendOpen, setLegendOpen] = useState(false);
  const cRef = useRef(null);
  const sRef = useRef(null);

  const [layerTerr,   setLayerTerr]   = useState(true);
  const [layerFac,    setLayerFac]    = useState(true);
  const [layerLabels, setLayerLabels] = useState(true);
  const [layerInfo,   setLayerInfo]   = useState(false); // 國名+首都+打擊目標

  const [vb, setVb] = useState({ x: 0, y: 0, w: W, h: H });
  const [pan, setPan] = useState(false);
  const [ps, setPs]   = useState({ x: 0, y: 0, vx: 0, vy: 0 });

  useEffect(() => {
    fetch('/api/geojson/middle-east')
      .then(r => r.ok ? r.json() : null)
      .then(d => d && setGeoGj(d))
      .catch(() => {});
    fetch('/api/geojson/middle-east/facilities')
      .then(r => r.ok ? r.json() : null)
      .then(d => d && setFacGj(d))
      .catch(() => {});
  }, []);

  const onWheel = useCallback(e => {
    e.preventDefault();
    const svg = sRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    const mx = e.clientX - rc.left, my = e.clientY - rc.top;
    const px = vb.x + (mx / rc.width) * vb.w;
    const py = vb.y + (my / rc.height) * vb.h;
    const f = e.deltaY > 0 ? 1.15 : 0.87;
    const nw = Math.max(60, Math.min(W * 3, vb.w * f));
    const nh = Math.max(52, Math.min(H * 3, vb.h * f));
    setVb({ x: px - (mx / rc.width) * nw, y: py - (my / rc.height) * nh, w: nw, h: nh });
  }, [vb]);

  const zoomIn  = () => setVb(v => { const cx=v.x+v.w/2, cy=v.y+v.h/2, nw=v.w*0.75, nh=v.h*0.75; return {x:cx-nw/2,y:cy-nh/2,w:nw,h:nh}; });
  const zoomOut = () => setVb(v => { const cx=v.x+v.w/2, cy=v.y+v.h/2, nw=Math.min(W*3,v.w*1.33), nh=Math.min(H*3,v.h*1.33); return {x:cx-nw/2,y:cy-nh/2,w:nw,h:nh}; });
  const reset   = () => setVb({ x: 0, y: 0, w: W, h: H });

  const onMD = useCallback(e => { if (e.button!==0) return; setPan(true); setPs({x:e.clientX,y:e.clientY,vx:vb.x,vy:vb.y}); }, [vb]);
  const onMM = useCallback(e => {
    if (!pan) return;
    const svg = sRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    setVb(v => ({...v, x:ps.vx-(e.clientX-ps.x)/rc.width*vb.w, y:ps.vy-(e.clientY-ps.y)/rc.height*vb.h}));
  }, [pan, ps, vb.w, vb.h]);
  const onMU = useCallback(() => setPan(false), []);

  const handleFacHover = (f, e) => {
    setHovFac(f.properties.id);
    const rc = cRef.current?.getBoundingClientRect();
    setFacTip({ x:e.clientX-(rc?.left||0)+12, y:e.clientY-(rc?.top||0)-10, fac:f.properties });
  };

  // 打擊目標 priority → 顏色
  const strikeColor = (id) => {
    const t = STRIKE_TARGETS.find(s => s.id === id);
    if (!t) return null;
    return t.priority === 1 ? '#ef4444' : t.priority === 2 ? '#f97316' : '#facc15';
  };

  if (!geoGj) return (
    <div className={`${className} flex items-center justify-center h-64 border border-[var(--color-border)] rounded-lg bg-[#0c1520]`}>
      <span className="text-[var(--color-text-muted)] text-sm">載入中東地圖...</span>
    </div>
  );

  return (
    <div ref={cRef} className={`middle-east-map-container ${className}`}>

      {/* ── 地圖區（overflow:hidden 防止 SVG overflow 溢出容器）── */}
      <div className="relative" style={{ overflow: 'hidden', borderRadius: '0.5rem' }}>

        {/* Controls */}
        <div className="absolute top-2 right-2 z-20 flex flex-col gap-1">
          <LayerBtn icon="🗺" label="領土層"   active={layerTerr}   onClick={() => setLayerTerr(!layerTerr)} />
          <LayerBtn icon="⚑" label="基地層"   active={layerFac}    onClick={() => setLayerFac(!layerFac)} />
          <LayerBtn icon="🔤" label="標籤層"   active={layerLabels} onClick={() => setLayerLabels(!layerLabels)} />
          <LayerBtn icon="🌍" label="地名資訊" active={layerInfo}   onClick={() => setLayerInfo(!layerInfo)} />
          <div className="h-px bg-[var(--color-border)] my-0.5" />
          <button onClick={zoomIn}  className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-sm text-emerald-400 hover:bg-[var(--color-border)]">+</button>
          <button onClick={zoomOut} className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-sm text-emerald-400 hover:bg-[var(--color-border)]">−</button>
          <button onClick={reset}   className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-[10px] text-emerald-400 hover:bg-[var(--color-border)]">⟲</button>
        </div>

        {/* SVG — overflow:visible 讓邊界國家邊框不被截斷 */}
        <svg
          ref={sRef}
          viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
          className="w-full h-auto max-h-[600px] select-none"
          style={{ overflow: 'visible', filter: 'drop-shadow(0 4px 12px rgba(0,0,0,0.3))', cursor: pan ? 'grabbing' : 'grab' }}
          onWheel={onWheel}
          onMouseDown={onMD}
          onMouseMove={onMM}
          onMouseUp={onMU}
          onMouseLeave={onMU}
        >
          {/* Ocean background — 跟著 viewBox 走 */}
          <rect x={vb.x - 50} y={vb.y - 50} width={vb.w + 100} height={vb.h + 100} fill="#0c1a2e" />

          {/* Territory */}
          {layerTerr && geoGj?.features?.map(f => {
            const side = f.properties.side || 'NEUTRAL';
            const cfg  = SIDE_COLORS[side] || SIDE_COLORS.NEUTRAL;
            const isHov = hovTerr === f.properties.territory_id;
            const d = toPath(f.geometry);
            if (!d) return null;
            return (
              <path
                key={f.properties.territory_id}
                d={d}
                fill={isHov ? cfg.stroke + '44' : cfg.fill}
                stroke={cfg.stroke}
                strokeOpacity={0.85}
                fillOpacity={0.88}
                vectorEffect="non-scaling-stroke"
                strokeWidth={isHov ? 1.5 : 0.8}
                onMouseEnter={() => setHovTerr(f.properties.territory_id)}
                onMouseLeave={() => setHovTerr(null)}
                style={{ cursor: 'default', transition: 'fill 0.15s' }}
              />
            );
          })}

          {/* Strategic sea labels */}
          {layerLabels && STRATEGIC_LABELS.map(lbl => {
            const [x, y] = proj(lbl.lng, lbl.lat);
            return (
              <text key={lbl.name} x={x} y={y}
                fill="#60a5fa" fontSize={4} fillOpacity={0.40}
                textAnchor="middle"
                style={{ userSelect: 'none', pointerEvents: 'none' }}>
                {lbl.name}
              </text>
            );
          })}

          {/* 地名資訊層：國名 + 首都 + 打擊目標順序 */}
          {layerInfo && COUNTRY_INFO.map(c => {
            const [nx, ny] = proj(c.nlng, c.nlat); // 國名位置
            const [cx, cy] = proj(c.clng, c.clat); // 首都位置
            const sideColor = SIDE_COLORS[c.side]?.stroke || '#94a3b8';
            return (
              <g key={c.id} style={{ pointerEvents: 'none' }}>
                {/* 國名 */}
                <text x={nx} y={ny} fill={sideColor} fontSize={5} fillOpacity={0.85}
                  textAnchor="middle" fontWeight="600"
                  style={{ userSelect: 'none' }}>
                  {c.name}
                </text>
                {/* 首都點 */}
                <circle cx={cx} cy={cy} r={1.8} fill="#fde68a" fillOpacity={0.9} />
                {/* 首都標籤 */}
                <text x={cx + 3} y={cy + 1.5} fill="#fde68a" fontSize={3.5} fillOpacity={0.85}
                  style={{ userSelect: 'none' }}>
                  ★ {c.capital}
                </text>
              </g>
            );
          })}

          {/* Facility markers */}
          {layerFac && facGj?.features?.map(f => {
            const [lng, lat] = f.geometry.coordinates;
            if (lng < ME_BOUNDS[0] - 5 || lng > ME_BOUNDS[2] + 5) return null;
            if (lat < ME_BOUNDS[1] - 5 || lat > ME_BOUNDS[3] + 5) return null;
            const [x, y] = proj(lng, lat);
            const sub   = f.properties.sub_category;
            const col   = FACILITY_COLORS[sub] || '#94a3b8';
            const isHov  = hovFac === f.properties.id;
            const isStrike = STRIKE_TARGET_IDS.has(f.properties.id);
            const sc    = strikeColor(f.properties.id);
            const r     = isHov ? 4.5 : 3.2;
            return (
              <g key={f.properties.id}>
                {/* 打擊目標標示環 */}
                {layerInfo && isStrike && (
                  <circle cx={x} cy={y} r={r + 4} fill="none"
                    stroke={sc} strokeWidth={0.6} strokeOpacity={0.7}
                    strokeDasharray="2 2" vectorEffect="non-scaling-stroke" />
                )}
                <circle cx={x} cy={y} r={r + 2.5} fill={col} fillOpacity={isHov ? 0.20 : 0.07} />
                <circle cx={x} cy={y} r={r}
                  fill={col} fillOpacity={isHov ? 0.95 : 0.78}
                  stroke="#0c1a2e" strokeWidth={0.5}
                  vectorEffect="non-scaling-stroke"
                  style={{ cursor: 'pointer' }}
                  onMouseEnter={e => handleFacHover(f, e)}
                  onMouseLeave={() => { setHovFac(null); setFacTip(null); }}
                />
                {/* 打擊優先順序標籤 */}
                {layerInfo && isStrike && (() => {
                  const t = STRIKE_TARGETS.find(s => s.id === f.properties.id);
                  return t ? (
                    <text x={x} y={y - r - 2} fill={sc} fontSize={3.5}
                      textAnchor="middle" fontWeight="bold"
                      style={{ userSelect: 'none', pointerEvents: 'none' }}>
                      {t.name.split(' ').pop()}
                    </text>
                  ) : null;
                })()}
                {layerLabels && <FacLabel x={x} y={y} fac={f} />}
              </g>
            );
          })}
        </svg>

        {/* Tooltip */}
        {facTip && (
          <div className="absolute z-30 pointer-events-none px-2.5 py-2 rounded-lg text-xs"
            style={{ left: facTip.x, top: facTip.y, background: 'rgba(13,20,35,0.96)',
              border: '1px solid rgba(100,116,139,0.4)', maxWidth: 250 }}>
            <div className="font-bold text-white mb-0.5">{facTip.fac.name}</div>
            <div className="text-slate-400 mb-1 text-[11px]">{facTip.fac.name_en}</div>
            <div className="flex gap-2 text-[11px] mb-1">
              <span className={`px-1 rounded ${
                facTip.fac.side === 'IRAN' ? 'bg-red-900/60 text-red-300' :
                facTip.fac.side === 'US'   ? 'bg-blue-900/60 text-blue-300' :
                'bg-slate-700 text-slate-300'}`}>
                {facTip.fac.side}
              </span>
              <span className="text-slate-400">{facTip.fac.sub_category?.replace(/_/g,' ')}</span>
            </div>
            {facTip.fac.notes && <div className="text-slate-300 text-[11px] leading-relaxed">{facTip.fac.notes}</div>}
            {STRIKE_TARGET_IDS.has(facTip.fac.id) && (
              <div className="mt-1.5 text-[11px] flex items-center gap-1.5">
                <span className="text-red-400 font-bold">⚠ 美軍打擊目標</span>
                <span className="text-slate-400">優先度 {STRIKE_TARGETS.find(s=>s.id===facTip.fac.id)?.priority}</span>
              </div>
            )}
            <div className="flex gap-3 mt-1.5 text-[11px]">
              <span className="text-amber-400">戰略值 {facTip.fac.strategic_value}</span>
              <span className="text-slate-500">硬化度 {facTip.fac.hardness}</span>
            </div>
          </div>
        )}
      </div>

      {/* ── 戰鬥模擬面板 ────────────────────────────────────────────── */}
      <CombatPanel />

      {/* ── 圖例區（地圖下方，不遮地圖）──────────────────────────────*/}
      <div className="mt-1">
        <button
          onClick={() => setLegendOpen(!legendOpen)}
          className="flex items-center gap-1 px-2 py-1 text-[11px] rounded
            bg-[var(--color-surface)] border border-[var(--color-border)]
            text-[var(--color-text-muted)] hover:text-white transition-colors"
        >
          圖例 {legendOpen ? '▲' : '▼'}
        </button>

        {legendOpen && (
          <div className="mt-1 p-2.5 rounded-lg text-[11px] grid grid-cols-2 gap-x-6 gap-y-1"
            style={{ background: 'rgba(13,20,35,0.94)', border: '1px solid rgba(100,116,139,0.35)' }}>

            <div>
              <div className="text-slate-400 font-medium mb-1.5">陣營</div>
              {TERRITORY_LEGEND.map(({ color, label }) => (
                <div key={label} className="flex items-center gap-2 mb-1">
                  <div className="w-3 h-3 rounded-sm flex-shrink-0" style={{ background: color, opacity: 0.85 }} />
                  <span className="text-slate-300">{label}</span>
                </div>
              ))}
            </div>

            <div>
              <div className="text-slate-400 font-medium mb-1.5">設施</div>
              {FACILITY_LEGEND.map(({ color, label }) => (
                <div key={label} className="flex items-center gap-2 mb-1">
                  <div className="w-3 h-3 rounded-full flex-shrink-0" style={{ background: color, opacity: 0.85 }} />
                  <span className="text-slate-300">{label}</span>
                </div>
              ))}
              <div className="h-px bg-slate-700 my-1.5" />
              <div className="text-slate-400 font-medium mb-1">打擊目標（🌍 模式）</div>
              <div className="flex items-center gap-2 mb-1">
                <div className="w-3 h-3 rounded-full flex-shrink-0 bg-red-500 opacity-85" />
                <span className="text-slate-300">T1 最高優先（核設施）</span>
              </div>
              <div className="flex items-center gap-2 mb-1">
                <div className="w-3 h-3 rounded-full flex-shrink-0 bg-orange-500 opacity-85" />
                <span className="text-slate-300">T2 次優先（指揮/飛彈）</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full flex-shrink-0 bg-yellow-400 opacity-85" />
                <span className="text-slate-300">T3 後續（港口/基礎設施）</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
