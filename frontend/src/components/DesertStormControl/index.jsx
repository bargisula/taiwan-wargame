/**
 * DesertStormControl — 沙漠風暴模擬控制面板
 * 情景選擇、決策點設定、結果顯示
 */
import React, { useState } from 'react';
import DSGeoMap from '../DesertStorm/DSGeoMap';

const API = '/api/ds-combat';

const SCENARIOS = [
  { id: 'DS_HISTORICAL',       name: '歷史重演',         desc: '1991標準參數，預期標準聯軍勝利' },
  { id: 'DS_SCHWARZKOPF_IDEAL',name: '史瓦茲柯夫理想',   desc: '加速推進、拒絕停火，嘗試完美合圍' },
  { id: 'DS_SCUD_CRISIS',      name: 'Scud危機',         desc: '忽略Scud陣地，測試以色列是否被迫參戰' },
  { id: 'DS_IRAQ_BEST',        name: '伊拉克最佳抵抗',   desc: '伊軍防空增強、無海岸佯攻' },
  { id: 'DS_RUSH',             name: '極速閃電戰',        desc: '最大火力、全速推進' },
];

const OUTCOME_STYLE = {
  COALITION_PERFECT_WIN:   { bg: 'bg-emerald-900/40', border: 'border-emerald-500', text: 'text-emerald-300', icon: '🏆' },
  COALITION_FULL_WIN:      { bg: 'bg-blue-900/40',    border: 'border-blue-500',    text: 'text-blue-300',    icon: '✅' },
  COALITION_LIMITED_WIN:   { bg: 'bg-yellow-900/40',  border: 'border-yellow-500',  text: 'text-yellow-300',  icon: '⚠️' },
  COALITION_POLITICAL_WIN: { bg: 'bg-cyan-900/40',    border: 'border-cyan-500',    text: 'text-cyan-300',    icon: '🤝' },
  IRAQ_POLITICAL_WIN:      { bg: 'bg-red-900/40',     border: 'border-red-500',     text: 'text-red-300',     icon: '☪️' },
  IRAQ_ATTRIT_WIN:         { bg: 'bg-red-900/40',     border: 'border-red-500',     text: 'text-red-300',     icon: '💀' },
  IRAQ_TIME_WIN:           { bg: 'bg-orange-900/40',  border: 'border-orange-500',  text: 'text-orange-300',  icon: '⏰' },
  STALEMATE:               { bg: 'bg-slate-800/60',   border: 'border-slate-500',   text: 'text-slate-300',   icon: '⚖️' },
};

function StatBadge({ label, value, sub }) {
  return (
    <div className="flex flex-col items-center bg-slate-800/60 rounded px-3 py-2 min-w-[80px]">
      <span className="text-xs text-slate-400 mb-1">{label}</span>
      <span className="text-base font-bold text-white">{value}</span>
      {sub && <span className="text-xs text-slate-500 mt-0.5">{sub}</span>}
    </div>
  );
}

function PhaseBar({ turn, totalAir = 20, totalTurns = 32 }) {
  const pct = Math.min(1, turn / totalTurns);
  const inGround = turn > totalAir;
  return (
    <div className="w-full">
      <div className="flex justify-between text-xs text-slate-500 mb-1">
        <span>空戰 T1–T20</span>
        <span>地面戰 T21–T32</span>
        <span>T{turn}/{totalTurns}</span>
      </div>
      <div className="relative h-3 bg-slate-700 rounded overflow-hidden">
        <div className="absolute left-0 top-0 h-full bg-sky-600 transition-all"
          style={{ width: `${Math.min(1, turn / totalAir) * (20 / totalTurns) * 100}%` }} />
        {turn > totalAir && (
          <div className="absolute top-0 h-full bg-amber-600 transition-all"
            style={{
              left: `${(20 / totalTurns) * 100}%`,
              width: `${((turn - totalAir) / (totalTurns - totalAir)) * (12 / totalTurns) * 100}%`
            }} />
        )}
        <div className="absolute top-0 h-full border-l border-slate-400"
          style={{ left: `${(20 / totalTurns) * 100}%` }} />
      </div>
    </div>
  );
}

function EventLog({ events }) {
  const iconMap = {
    airstrike:       '💥',
    intercept:       '🛡️',
    scud_hit:        '🚀',
    scud_miss:       '❌',
    israel_intervenes:'⚠️',
    ground_assault:  '⚔️',
    major_battle:    '🔥',
    logistics_risk:  '⛽',
    ceasefire:       '🕊️',
    coastal_feint:   '🚢',
  };

  const important = (events ?? []).filter(e =>
    ['major_battle', 'israel_intervenes', 'ceasefire', 'scud_hit'].includes(e.type)
  );

  return (
    <div className="space-y-1 max-h-52 overflow-y-auto pr-1">
      {important.length === 0 && (
        <p className="text-xs text-slate-500 italic">尚無重大事件</p>
      )}
      {important.map((e, i) => (
        <div key={i} className="flex gap-2 items-start bg-slate-800/40 rounded px-2 py-1.5">
          <span className="text-sm mt-0.5">{iconMap[e.type] ?? '•'}</span>
          <span className="text-xs text-slate-300 leading-relaxed">{e.text}</span>
        </div>
      ))}
    </div>
  );
}

function FacilityTable({ facilities }) {
  if (!facilities) return null;
  const priority = { T1: 0, T2: 1, T3: 2 };
  const sorted = Object.entries(facilities).sort(
    ([, a], [, b]) => priority[a.priority] - priority[b.priority]
  );

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="text-slate-400 border-b border-slate-700">
            <th className="text-left py-1 pr-2">目標</th>
            <th className="text-center py-1 px-2">優先</th>
            <th className="text-right py-1 pl-2">HP</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map(([id, f]) => {
            const hp = f.hp ?? 1;
            const barColor = hp > 0.6 ? 'bg-red-500' : hp > 0.3 ? 'bg-orange-500' : 'bg-slate-600';
            return (
              <tr key={id} className="border-b border-slate-800/50">
                <td className="py-1 pr-2 text-slate-300 truncate max-w-[120px]">{f.name}</td>
                <td className="py-1 px-2 text-center">
                  <span className={`px-1 rounded text-xs font-mono ${
                    f.priority === 'T1' ? 'bg-red-900/60 text-red-300' :
                    f.priority === 'T2' ? 'bg-orange-900/60 text-orange-300' :
                    'bg-slate-700 text-slate-400'}`}>
                    {f.priority}
                  </span>
                </td>
                <td className="py-1 pl-2 text-right">
                  <div className="flex items-center gap-1 justify-end">
                    <div className="w-16 h-2 bg-slate-700 rounded overflow-hidden">
                      <div className={`h-full ${barColor} transition-all`}
                        style={{ width: `${hp * 100}%` }} />
                    </div>
                    <span className="text-slate-400 font-mono w-8 text-right">
                      {Math.round(hp * 100)}%
                    </span>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function UnitTable({ units, side }) {
  if (!units) return null;
  const typeIcon = {
    ARMOR: '🛡️', AIR: '✈️', NAVAL: '⚓', AIRBORNE: '🪂',
    MISSILE: '🚀', AIR_DEFENSE: '📡', INFANTRY: '👤',
  };
  return (
    <div className="space-y-1">
      {Object.entries(units).map(([id, u]) => {
        const str = u.strength ?? 1;
        const barColor = side === 'COALITION'
          ? (str > 0.6 ? 'bg-blue-500' : str > 0.3 ? 'bg-blue-700' : 'bg-slate-600')
          : (str > 0.6 ? 'bg-red-500' : str > 0.3 ? 'bg-red-700' : 'bg-slate-600');
        return (
          <div key={id} className="flex items-center gap-2">
            <span className="text-sm w-5 shrink-0">{typeIcon[u.type] ?? '•'}</span>
            <span className="text-xs text-slate-300 flex-1 truncate min-w-0">{u.name}</span>
            <div className="w-20 h-2 bg-slate-700 rounded overflow-hidden shrink-0">
              <div className={`h-full ${barColor} transition-all`}
                style={{ width: `${str * 100}%` }} />
            </div>
            <span className="text-xs text-slate-500 font-mono w-8 text-right shrink-0">
              {Math.round(str * 100)}%
            </span>
          </div>
        );
      })}
    </div>
  );
}

// ── 自定情景面板 ────────────────────────────────────────────────────────────
const DEFAULT_OVERRIDES = {
  strikes_per_turn_air: 7,
  strikes_per_turn_ground: 4,
  iraq_ad_mult: 1.0,
  coastal_feint: true,
  dp_scud_priority: 'balanced',
  dp_flanking_speed: 'steady',
  dp_ceasefire: 'accept',
};

const SCENARIO_BASE_PARAMS = {
  DS_HISTORICAL:        { strikes_per_turn_air:7, strikes_per_turn_ground:4, iraq_ad_mult:1.0, coastal_feint:true,  dp_scud_priority:'balanced',   dp_flanking_speed:'steady', dp_ceasefire:'accept' },
  DS_SCHWARZKOPF_IDEAL:{ strikes_per_turn_air:8, strikes_per_turn_ground:4, iraq_ad_mult:1.0, coastal_feint:true,  dp_scud_priority:'balanced',   dp_flanking_speed:'fast',   dp_ceasefire:'reject' },
  DS_SCUD_CRISIS:      { strikes_per_turn_air:7, strikes_per_turn_ground:4, iraq_ad_mult:1.0, coastal_feint:true,  dp_scud_priority:'ignore_scud',dp_flanking_speed:'steady', dp_ceasefire:'accept' },
  DS_IRAQ_BEST:        { strikes_per_turn_air:6, strikes_per_turn_ground:3, iraq_ad_mult:1.3, coastal_feint:false, dp_scud_priority:'balanced',   dp_flanking_speed:'steady', dp_ceasefire:'accept' },
  DS_RUSH:             { strikes_per_turn_air:9, strikes_per_turn_ground:5, iraq_ad_mult:0.8, coastal_feint:true,  dp_scud_priority:'scud_first', dp_flanking_speed:'fast',   dp_ceasefire:'reject' },
};

function SliderRow({ label, param, min, max, step=0.1, overrides, setOverrides, fmt }) {
  const v = overrides[param];
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs text-slate-400 w-28 shrink-0">{label}</span>
      <input type="range" min={min} max={max} step={step} value={v}
        onChange={e => setOverrides(p => ({ ...p, [param]: parseFloat(e.target.value) }))}
        className="flex-1 h-1.5 accent-amber-500" />
      <span className="text-xs font-mono text-amber-300 w-12 text-right">{fmt ? fmt(v) : v}</span>
    </div>
  );
}

function RadioRow({ label, param, options, overrides, setOverrides }) {
  return (
    <div className="flex items-start gap-3">
      <span className="text-xs text-slate-400 w-28 shrink-0 pt-0.5">{label}</span>
      <div className="flex flex-wrap gap-1">
        {options.map(({ value, label: optLabel }) => (
          <button key={value}
            onClick={() => setOverrides(p => ({ ...p, [param]: value }))}
            className={`px-2 py-0.5 text-xs rounded border transition-colors ${
              overrides[param] === value
                ? 'border-amber-500 bg-amber-900/30 text-amber-200'
                : 'border-slate-700 text-slate-500 hover:text-slate-300'
            }`}>{optLabel}</button>
        ))}
      </div>
    </div>
  );
}

// ── 主元件 ────────────────────────────────────────────────────────────────────
export default function DesertStormControl() {
  const [scenarioId, setScenarioId] = useState('DS_HISTORICAL');
  const [seed, setSeed] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [tab, setTab] = useState('facilities');
  const [showCustom, setShowCustom] = useState(false);
  const [overrides, setOverrides] = useState({ ...DEFAULT_OVERRIDES });

  // 切換情景時重置 overrides 為該情景基準值
  function selectScenario(id) {
    setScenarioId(id);
    setOverrides({ ...(SCENARIO_BASE_PARAMS[id] ?? DEFAULT_OVERRIDES) });
    setShowCustom(false);
  }

  // 判斷 overrides 是否與基準不同
  const base = SCENARIO_BASE_PARAMS[scenarioId] ?? DEFAULT_OVERRIDES;
  const hasChanges = Object.entries(overrides).some(([k, v]) => base[k] !== v);

  async function runSim() {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const body = { scenario_id: scenarioId };
      if (seed.trim()) body.seed = parseInt(seed, 10);
      if (hasChanges) body.overrides = overrides;
      const res = await fetch(`${API}/auto-run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => '');
        throw new Error(`HTTP ${res.status}${txt ? ': ' + txt.slice(0, 60) : ''}`);
      }
      setResult(await res.json());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const outcomeStyle = result
    ? (OUTCOME_STYLE[result.outcome] ?? OUTCOME_STYLE.STALEMATE)
    : null;

  const groundProgress = result
    ? Math.min(1, (result.kuwait_liberation ?? 0) * 1.2)
    : 0;

  return (
    <div className="space-y-4">

      {/* ── 情景選擇 ── */}
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-slate-300">🏜️ 情景選擇</h2>
          <button
            onClick={() => setShowCustom(v => !v)}
            className={`text-xs px-3 py-1 rounded border transition-colors ${
              showCustom
                ? 'border-amber-500 text-amber-300 bg-amber-900/20'
                : 'border-slate-700 text-slate-500 hover:text-slate-300'
            }`}
          >
            ⚙ 自定參數 {hasChanges && <span className="ml-1 text-amber-400">●</span>}
          </button>
        </div>

        {/* 情景卡片 */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 mb-3">
          {SCENARIOS.map(s => (
            <button
              key={s.id}
              onClick={() => selectScenario(s.id)}
              className={`text-left p-3 rounded-lg border transition-all ${
                scenarioId === s.id
                  ? 'border-amber-500 bg-amber-900/20 text-amber-200'
                  : 'border-slate-700 bg-slate-800/40 text-slate-400 hover:border-slate-500 hover:text-slate-200'
              }`}
            >
              <div className="text-sm font-semibold mb-1">{s.name}</div>
              <div className="text-xs opacity-70 leading-relaxed">{s.desc}</div>
            </button>
          ))}
        </div>

        {/* 自定參數面板 */}
        {showCustom && (
          <div className="border border-slate-700 rounded-lg p-3 mb-3 bg-slate-900/40 space-y-2.5">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-semibold text-slate-400">自定情景參數</span>
              <button
                onClick={() => setOverrides({ ...(SCENARIO_BASE_PARAMS[scenarioId] ?? DEFAULT_OVERRIDES) })}
                className="text-xs text-slate-600 hover:text-slate-400"
              >重置</button>
            </div>
            <SliderRow label="空戰出擊/回合" param="strikes_per_turn_air"
              min={3} max={12} step={1} overrides={overrides} setOverrides={setOverrides} />
            <SliderRow label="地面支援/回合" param="strikes_per_turn_ground"
              min={1} max={8} step={1} overrides={overrides} setOverrides={setOverrides} />
            <SliderRow label="伊拉克防空倍率" param="iraq_ad_mult"
              min={0.3} max={2.5} step={0.1} overrides={overrides} setOverrides={setOverrides}
              fmt={v => `×${v.toFixed(1)}`} />
            <RadioRow label="Scud 處置" param="dp_scud_priority" overrides={overrides} setOverrides={setOverrides}
              options={[
                { value: 'scud_first', label: '優先壓制' },
                { value: 'balanced',   label: '均衡' },
                { value: 'ignore_scud',label: '忽略' },
              ]} />
            <RadioRow label="地面推進速度" param="dp_flanking_speed" overrides={overrides} setOverrides={setOverrides}
              options={[
                { value: 'slow',  label: '謹慎' },
                { value: 'steady',label: '穩健' },
                { value: 'fast',  label: '急攻' },
              ]} />
            <RadioRow label="停火決策" param="dp_ceasefire" overrides={overrides} setOverrides={setOverrides}
              options={[
                { value: 'accept', label: '接受' },
                { value: 'reject', label: '拒絕' },
              ]} />
            <div className="flex items-center gap-2 pt-1">
              <span className="text-xs text-slate-500">海岸佯攻</span>
              <button
                onClick={() => setOverrides(p => ({ ...p, coastal_feint: !p.coastal_feint }))}
                className={`px-3 py-0.5 text-xs rounded border transition-colors ${
                  overrides.coastal_feint
                    ? 'border-amber-500 bg-amber-900/30 text-amber-200'
                    : 'border-slate-700 text-slate-500'
                }`}
              >
                {overrides.coastal_feint ? '啟用' : '停用'}
              </button>
            </div>
          </div>
        )}

        <div className="flex items-center gap-3 flex-wrap">
          <input
            type="number"
            placeholder="隨機種子（選填）"
            value={seed}
            onChange={e => setSeed(e.target.value)}
            className="w-36 px-3 py-1.5 text-sm bg-slate-800 border border-slate-600 rounded text-slate-200 placeholder-slate-500 focus:outline-none focus:border-amber-500"
          />
          <button
            onClick={runSim}
            disabled={loading}
            className="px-5 py-1.5 bg-amber-600 hover:bg-amber-500 disabled:bg-slate-700 text-white text-sm font-semibold rounded transition-colors"
          >
            {loading ? '模擬中…' : hasChanges ? '▶ 執行自定模擬' : '▶ 執行模擬'}
          </button>
          {error && <span className="text-xs text-red-400">⚠ {error}</span>}
        </div>
      </div>

      {/* ── 結果區 ── */}
      {result && (
        <>
          {/* 勝利等級橫幅 */}
          <div className={`border rounded-lg p-4 ${outcomeStyle.bg} ${outcomeStyle.border}`}>
            <div className="flex items-center gap-3 mb-2">
              <span className="text-2xl">{outcomeStyle.icon}</span>
              <div>
                <div className={`text-lg font-bold ${outcomeStyle.text}`}>
                  {result.victory_grade}
                </div>
                <div className="text-xs text-slate-400">{result.scenario_name}</div>
              </div>
            </div>
            <PhaseBar turn={result.total_turns} />
          </div>

          {/* 關鍵數據列 */}
          <div className="flex flex-wrap gap-2">
            <StatBadge label="科威特解放" value={`${Math.round((result.kuwait_liberation ?? 0) * 100)}%`} />
            <StatBadge label="共衛逃脫率" value={`${Math.round((result.rgfc_escaped ?? 0) * 100)}%`} sub="越低越好" />
            <StatBadge label="Scud壓力" value={`${result.scud_pressure ?? 0}/100`}
              sub={result.israel_intervened ? '⚠️ 以色列介入' : '穩定'} />
            <StatBadge label="聯軍傷亡" value={result.coalition_casualties?.toLocaleString() ?? 0} sub="人" />
            <StatBadge label="阿拉伯聯盟" value={result.arab_coalition_intact ? '完整' : '瓦解'} />
            <StatBadge label="結束回合" value={`T${result.total_turns}`}
              sub={result.phase_ended === 'GROUND' ? '地面戰' : '空戰'} />
          </div>

          {/* 地圖 + 側欄 */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2">
              <DSGeoMap result={result} groundProgress={groundProgress} />
            </div>

            <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3 space-y-3">
              {/* 頁籤 */}
              <div className="flex gap-1 text-xs">
                {[['facilities', '目標設施'], ['units', '兵力狀態'], ['log', '關鍵事件']].map(([key, label]) => (
                  <button key={key} onClick={() => setTab(key)}
                    className={`px-2 py-1 rounded transition-colors ${
                      tab === key
                        ? 'bg-amber-700/40 text-amber-300'
                        : 'text-slate-500 hover:text-slate-300'
                    }`}>
                    {label}
                  </button>
                ))}
              </div>

              {tab === 'facilities' && <FacilityTable facilities={result.facilities} />}

              {tab === 'units' && (
                <div className="space-y-3">
                  <div>
                    <div className="text-xs text-blue-400 font-semibold mb-1">🟦 聯軍</div>
                    <UnitTable units={result.coalition_units} side="COALITION" />
                  </div>
                  <div className="border-t border-slate-700 pt-2">
                    <div className="text-xs text-red-400 font-semibold mb-1">🟥 伊拉克</div>
                    <UnitTable units={result.iraq_units} side="IRAQ" />
                  </div>
                </div>
              )}

              {tab === 'log' && <EventLog events={result.events} />}
            </div>
          </div>

          {/* 歷史對照 */}
          <div className="bg-slate-900/40 border border-slate-700 rounded-lg p-3">
            <h3 className="text-xs font-semibold text-slate-400 mb-2">📖 與歷史結果對照</h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              {[
                { label: '科威特解放', hist: '100%', sim: `${Math.round((result.kuwait_liberation ?? 0) * 100)}%` },
                { label: '共衛逃脫率', hist: '~60%', sim: `${Math.round((result.rgfc_escaped ?? 0) * 100)}%` },
                { label: '聯軍傷亡',   hist: '~292人', sim: `${result.coalition_casualties?.toLocaleString()}人` },
                { label: '作戰時間',   hist: '100小時', sim: `T${result.total_turns}回合` },
              ].map(({ label, hist, sim }) => (
                <div key={label} className="bg-slate-800/50 rounded p-2">
                  <div className="text-slate-500 mb-1">{label}</div>
                  <div className="flex gap-2 items-baseline">
                    <span className="text-slate-400">歷史：{hist}</span>
                  </div>
                  <div className="text-amber-300 font-semibold">本次：{sim}</div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
