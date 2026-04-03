/**
 * DesertStormMap — Desert Storm 1991 戰場地圖
 * 地理範圍：沙烏地阿拉伯、科威特、伊拉克、波斯灣
 * Icon 表示各兵種，非純圓形
 */
import React, { useState } from 'react';

// 地圖邊界 [minLng, minLat, maxLng, maxLat]
const DS_BOUNDS = [37.0, 21.0, 52.0, 38.0];
const W = 680, H = 520, PAD = 32;

function proj(lng, lat) {
  return [
    PAD + ((lng - DS_BOUNDS[0]) / (DS_BOUNDS[2] - DS_BOUNDS[0])) * (W - 2 * PAD),
    PAD + ((DS_BOUNDS[3] - lat) / (DS_BOUNDS[3] - DS_BOUNDS[1])) * (H - 2 * PAD),
  ];
}

// ── 地區多邊形（簡化輪廓）────────────────────────────────────────────────────
const REGIONS = [
  {
    id: 'IRAQ', name: '伊拉克', side: 'IRAQ',
    poly: [[38.8,33.4],[39.1,32.9],[40.0,32.5],[40.7,31.8],[42.3,31.4],[44.8,29.5],[47.4,29.1],[48.5,30.0],[48.5,33.0],[46.5,34.5],[45.5,35.5],[44.0,37.1],[42.5,37.4],[41.0,36.5],[39.5,34.5],[38.8,33.4]],
  },
  {
    id: 'KUWAIT', name: '科威特', side: 'IRAQ_OCC',
    poly: [[46.5,30.1],[47.4,29.1],[48.4,29.5],[48.4,30.1],[47.5,30.1],[46.5,30.1]],
  },
  {
    id: 'SAUDI_ARABIA', name: '沙烏地阿拉伯', side: 'COALITION',
    poly: [[36.8,28.9],[37.5,24.1],[38.5,22.5],[40.5,21.5],[43.5,21.0],[46.5,24.2],[47.5,24.5],[50.5,25.0],[51.5,24.5],[51.6,26.0],[50.5,27.0],[48.5,28.5],[48.5,29.5],[47.4,29.1],[44.8,29.5],[42.3,31.4],[40.7,31.8],[40.0,32.5],[39.1,32.9],[38.8,33.4],[37.5,31.5],[36.8,28.9]],
  },
  {
    id: 'JORDAN', name: '約旦', side: 'NEUTRAL',
    poly: [[35.0,32.5],[37.0,32.3],[38.8,33.4],[37.5,31.5],[36.8,28.9],[35.0,29.5],[35.0,32.5]],
  },
  {
    id: 'SYRIA', name: '敘利亞', side: 'NEUTRAL',
    poly: [[35.0,32.5],[35.7,35.5],[36.5,37.0],[37.5,37.0],[39.5,36.5],[40.5,37.1],[42.5,37.4],[41.0,36.5],[39.5,34.5],[38.8,33.4],[37.0,32.3],[35.0,32.5]],
  },
  {
    id: 'PERSIAN_GULF', name: '波斯灣', side: 'SEA',
    poly: [[48.5,29.5],[48.4,29.5],[51.5,24.5],[52.0,26.0],[51.0,27.5],[50.5,28.5],[48.5,29.5]],
  },
];

const SIDE_COLORS = {
  IRAQ:      { fill: '#7f1d1d', stroke: '#ef4444', label: '#fca5a5' },
  IRAQ_OCC:  { fill: '#92400e', stroke: '#f97316', label: '#fed7aa' },
  COALITION: { fill: '#1e3a5f', stroke: '#3b82f6', label: '#93c5fd' },
  NEUTRAL:   { fill: '#1c2333', stroke: '#475569', label: '#94a3b8' },
  SEA:       { fill: '#0c1a2e', stroke: '#1e40af', label: '#60a5fa' },
};

function toPolyPath(poly) {
  return poly.map(([lng, lat], i) => {
    const [x, y] = proj(lng, lat);
    return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ') + ' Z';
}

// ── SVG Icons（各兵種）───────────────────────────────────────────────────────

// 戰車（矩形車體＋砲管）
function TankIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 車體 */}
      <rect x={-s * 0.7} y={-s * 0.4} width={s * 1.4} height={s * 0.8}
        rx={s * 0.15} fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 砲塔 */}
      <ellipse cx={0} cy={0} rx={s * 0.4} ry={s * 0.35}
        fill={color} stroke="#fff" strokeWidth={1} />
      {/* 砲管 */}
      <line x1={s * 0.4} y1={-s * 0.08} x2={s * 1.1} y2={-s * 0.22}
        stroke="#fff" strokeWidth={2} strokeLinecap="round" />
      {/* 履帶 */}
      <rect x={-s * 0.7} y={s * 0.3} width={s * 1.4} height={s * 0.22}
        rx={s * 0.08} fill="none" stroke="#fff" strokeWidth={1} opacity={0.6} />
      {hp !== undefined && (
        <rect x={-s * 0.7} y={s * 0.62} width={s * 1.4 * hp} height={s * 0.18}
          rx={2} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#ef4444'} />
      )}
      {label && <text x={0} y={s + 10} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// 戰機（三角翼）
function JetIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 機身 */}
      <ellipse cx={0} cy={0} rx={s * 1.1} ry={s * 0.22}
        fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 主翼 */}
      <polygon points={`0,0 ${-s * 0.5},${s * 0.8} ${-s * 0.9},${s * 0.55} ${-s * 0.3},0`}
        fill={color} stroke="#fff" strokeWidth={1} />
      <polygon points={`0,0 ${-s * 0.5},${-s * 0.8} ${-s * 0.9},${-s * 0.55} ${-s * 0.3},0`}
        fill={color} stroke="#fff" strokeWidth={1} />
      {/* 尾翼 */}
      <polygon points={`${-s * 0.9},0 ${-s * 0.9},${-s * 0.4} ${-s * 1.1},${-s * 0.25}`}
        fill={color} stroke="#fff" strokeWidth={0.8} />
      {/* 機頭 */}
      <polygon points={`${s * 1.1},0 ${s * 0.6},${s * 0.15} ${s * 0.6},${-s * 0.15}`}
        fill="#fff" opacity={0.8} />
      {hp !== undefined && (
        <rect x={-s * 0.7} y={s * 1.0} width={s * 1.4 * hp} height={s * 0.18}
          rx={2} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#ef4444'} />
      )}
      {label && <text x={0} y={s + 16} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// 艦艇（梯形船身）
function ShipIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 船身 */}
      <polygon points={`${-s},${s * 0.5} ${s},${s * 0.5} ${s * 0.7},${-s * 0.4} ${-s * 0.7},${-s * 0.4}`}
        fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 上層建築 */}
      <rect x={-s * 0.4} y={-s * 1.0} width={s * 0.8} height={s * 0.65}
        fill={color} stroke="#fff" strokeWidth={1} />
      {/* 桅桿 */}
      <line x1={0} y1={-s * 1.0} x2={0} y2={-s * 1.5}
        stroke="#fff" strokeWidth={1.5} />
      {/* 艦砲 */}
      <line x1={s * 0.4} y1={-s * 0.7} x2={s * 0.9} y2={-s * 0.9}
        stroke="#fff" strokeWidth={1.5} strokeLinecap="round" />
      {hp !== undefined && (
        <rect x={-s * 0.7} y={s * 0.7} width={s * 1.4 * hp} height={s * 0.18}
          rx={2} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#ef4444'} />
      )}
      {label && <text x={0} y={s + 14} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// 空降兵（傘形）
function AirborneIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 傘蓋 */}
      <path d={`M ${-s},0 A ${s},${s} 0 0,1 ${s},0 Z`}
        fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 傘繩 */}
      {[-s * 0.6, -s * 0.2, s * 0.2, s * 0.6].map((dx, i) => (
        <line key={i} x1={dx} y1={0} x2={0} y2={s * 1.0}
          stroke="#fff" strokeWidth={0.8} opacity={0.8} />
      ))}
      {/* 人形 */}
      <circle cx={0} cy={s * 1.15} r={s * 0.22} fill="#fff" opacity={0.9} />
      <line x1={0} y1={s * 1.37} x2={0} y2={s * 1.75}
        stroke="#fff" strokeWidth={1.5} />
      {hp !== undefined && (
        <rect x={-s * 0.7} y={s * 1.9} width={s * 1.4 * hp} height={s * 0.18}
          rx={2} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#ef4444'} />
      )}
      {label && <text x={0} y={s + 24} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// 飛彈（Scud）
function MissileIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 彈體 */}
      <rect x={-s * 0.22} y={-s * 1.1} width={s * 0.44} height={s * 1.8}
        rx={s * 0.1} fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 彈頭 */}
      <polygon points={`0,${-s * 1.5} ${-s * 0.22},${-s * 1.1} ${s * 0.22},${-s * 1.1}`}
        fill="#ef4444" stroke="#fff" strokeWidth={1} />
      {/* 尾翼 */}
      {[-1, 1].map((dir, i) => (
        <polygon key={i}
          points={`${dir * s * 0.22},${s * 0.6} ${dir * s * 0.7},${s * 0.8} ${dir * s * 0.22},${s * 0.3}`}
          fill={color} stroke="#fff" strokeWidth={0.8} />
      ))}
      {/* 噴焰 */}
      <polygon points={`0,${s * 0.8} ${-s * 0.15},${s * 1.2} ${s * 0.15},${s * 1.2}`}
        fill="#f97316" opacity={0.8} />
      {label && <text x={0} y={s + 16} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// 雷達（防空系統）
function RadarIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 雷達盤 */}
      <path d={`M 0,0 L ${-s},${-s * 0.6} A ${s * 1.1},${s * 0.7} 0 0,1 ${s},${-s * 0.6} Z`}
        fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 中心桅 */}
      <line x1={0} y1={0} x2={0} y2={s * 0.7}
        stroke="#fff" strokeWidth={2} />
      {/* 基座 */}
      <rect x={-s * 0.5} y={s * 0.7} width={s} height={s * 0.25}
        rx={s * 0.1} fill={color} stroke="#fff" strokeWidth={1} />
      {/* 掃描波束 */}
      <path d={`M 0,${-s * 0.3} L ${s * 0.9},${-s * 1.1}`}
        stroke="#38bdf8" strokeWidth={1.5} opacity={0.7} strokeDasharray="3,2" />
      {hp !== undefined && (
        <rect x={-s * 0.7} y={s * 1.1} width={s * 1.4 * hp} height={s * 0.18}
          rx={2} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#ef4444'} />
      )}
      {label && <text x={0} y={s + 18} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// 步兵（士兵輪廓）
function InfantryIcon({ x, y, color, size = 14, label, hp }) {
  const s = size;
  return (
    <g transform={`translate(${x},${y})`} style={{ cursor: 'pointer' }}>
      {/* 頭盔 */}
      <path d={`M ${-s * 0.5},${-s * 0.8} Q 0,${-s * 1.3} ${s * 0.5},${-s * 0.8}
               L ${s * 0.55},${-s * 0.5} L ${-s * 0.55},${-s * 0.5} Z`}
        fill={color} stroke="#fff" strokeWidth={1.2} />
      {/* 頭 */}
      <circle cx={0} cy={-s * 0.28} r={s * 0.28}
        fill={color} stroke="#fff" strokeWidth={1} />
      {/* 身體 */}
      <rect x={-s * 0.35} y={0} width={s * 0.7} height={s * 0.7}
        rx={s * 0.1} fill={color} stroke="#fff" strokeWidth={1} />
      {/* 步槍 */}
      <line x1={s * 0.35} y1={s * 0.1} x2={s * 0.85} y2={-s * 0.35}
        stroke="#fff" strokeWidth={1.5} strokeLinecap="round" />
      {/* 腿 */}
      <line x1={-s * 0.18} y1={s * 0.7} x2={-s * 0.22} y2={s * 1.1}
        stroke="#fff" strokeWidth={1.5} />
      <line x1={s * 0.18} y1={s * 0.7} x2={s * 0.22} y2={s * 1.1}
        stroke="#fff" strokeWidth={1.5} />
      {hp !== undefined && (
        <rect x={-s * 0.7} y={s * 1.2} width={s * 1.4 * hp} height={s * 0.18}
          rx={2} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#ef4444'} />
      )}
      {label && <text x={0} y={s + 20} textAnchor="middle"
        fill="#e2e8f0" fontSize={9} fontWeight="600">{label}</text>}
    </g>
  );
}

// ── 單位位置（地圖座標）──────────────────────────────────────────────────────
const UNIT_POSITIONS = {
  // 聯軍
  US_VII_CORPS:   { lng: 46.2, lat: 28.4, side: 'COALITION', type: 'ARMOR',    label: '第7軍' },
  US_XVIII_CORPS: { lng: 44.5, lat: 28.8, side: 'COALITION', type: 'AIRBORNE', label: '第18空降' },
  US_MARINES:     { lng: 48.0, lat: 28.0, side: 'COALITION', type: 'INFANTRY', label: '海陸隊' },
  UK_1ST_ARMOR:   { lng: 47.5, lat: 28.3, side: 'COALITION', type: 'ARMOR',    label: '英第1裝' },
  FR_6TH_ARMOR:   { lng: 43.2, lat: 28.5, side: 'COALITION', type: 'ARMOR',    label: '法第6裝' },
  EG_2ND_CORPS:   { lng: 46.8, lat: 28.0, side: 'COALITION', type: 'INFANTRY', label: '埃及第2軍' },
  SA_JFC:         { lng: 48.2, lat: 27.5, side: 'COALITION', type: 'INFANTRY', label: '沙烏地部隊' },
  KW_EXILE:       { lng: 47.2, lat: 27.8, side: 'COALITION', type: 'INFANTRY', label: '科威特流亡' },
  US_GULF_FLEET:  { lng: 50.2, lat: 27.0, side: 'COALITION', type: 'NAVAL',    label: '波灣艦隊' },
  US_USAF_SAUDI:  { lng: 49.8, lat: 26.5, side: 'COALITION', type: 'AIR',      label: 'USAF' },
  US_F117:        { lng: 48.5, lat: 26.2, side: 'COALITION', type: 'AIR',      label: 'F-117' },
  US_B52:         { lng: 51.5, lat: 26.0, side: 'COALITION', type: 'AIR',      label: 'B-52' },
  // 伊拉克
  IQ_RGFC_NORTH:  { lng: 47.5, lat: 29.8, side: 'IRAQ', type: 'ARMOR',      label: '共和衛隊' },
  IQ_KUWAIT_OCC:  { lng: 47.9, lat: 29.3, side: 'IRAQ', type: 'INFANTRY',   label: '占領軍' },
  IQ_BASRA_DEF:   { lng: 47.8, lat: 30.5, side: 'IRAQ', type: 'INFANTRY',   label: '巴士拉防衛' },
  IQ_AD_NETWORK:  { lng: 44.4, lat: 33.3, side: 'IRAQ', type: 'AIR_DEFENSE',label: '防空網' },
  IQ_SCUD_WEST:   { lng: 41.5, lat: 32.5, side: 'IRAQ', type: 'MISSILE',    label: 'Scud部隊' },
  IQ_COASTAL:     { lng: 48.4, lat: 28.8, side: 'IRAQ', type: 'INFANTRY',   label: '海岸防衛' },
};

// 目標設施位置
const FACILITY_POSITIONS = {
  IQ_BAGHDAD_C2:     { lng: 44.4, lat: 33.3, label: '巴格達指揮' },
  IQ_AD_NETWORK:     { lng: 43.5, lat: 32.0, label: '防空網' },
  IQ_SCUD_WEST:      { lng: 40.5, lat: 32.0, label: 'Scud陣地' },
  IQ_LOGISTICS:      { lng: 47.3, lat: 30.8, label: '後勤樞紐' },
  IQ_RGFC_POSITIONS: { lng: 47.5, lat: 29.7, label: '共衛陣地' },
  IQ_KUWAIT_OCC:     { lng: 47.9, lat: 29.3, label: '占領軍' },
  IQ_BASRA_BRIDGES:  { lng: 47.7, lat: 30.6, label: '巴士拉橋' },
  IQ_AIRBASE_NET:    { lng: 44.5, lat: 32.5, label: '空軍基地' },
};

const UNIT_COLORS = {
  COALITION: '#1d4ed8',
  IRAQ:      '#b91c1c',
};

function renderUnitIcon(type, x, y, color, label, hp) {
  const props = { x, y, color, size: 13, label, hp };
  switch (type) {
    case 'ARMOR':       return <TankIcon key={label} {...props} />;
    case 'AIR':         return <JetIcon key={label} {...props} />;
    case 'NAVAL':       return <ShipIcon key={label} {...props} />;
    case 'AIRBORNE':    return <AirborneIcon key={label} {...props} />;
    case 'MISSILE':     return <MissileIcon key={label} {...props} />;
    case 'AIR_DEFENSE': return <RadarIcon key={label} {...props} />;
    default:            return <InfantryIcon key={label} {...props} />;
  }
}

// ── 左勾拳箭頭路線 ────────────────────────────────────────────────────────────
function LeftHookArrow({ progress = 0 }) {
  // 路線：沙烏地西北 → 伊拉克西部 → 折向東北 → 巴士拉
  const waypoints = [
    [44.5, 28.8], [43.0, 29.5], [41.5, 30.5],
    [42.0, 31.5], [44.0, 31.0], [46.5, 30.8],
  ];
  const pts = waypoints.map(([lng, lat]) => proj(lng, lat));
  const d = pts.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x},${y}`).join(' ');

  // 根據 progress 計算已走路段長度（簡化）
  const totalLen = pts.reduce((acc, pt, i) => {
    if (i === 0) return 0;
    const [px, py] = pts[i - 1];
    return acc + Math.hypot(pt[0] - px, pt[1] - py);
  }, 0);

  const dashed = `${totalLen * progress} ${totalLen * (1 - progress) + 1}`;

  return (
    <g>
      {/* 底線虛線（全路徑規劃） */}
      <path d={d} fill="none" stroke="#fbbf24" strokeWidth={2}
        strokeDasharray="6,4" opacity={0.4} />
      {/* 已推進部分（實線） */}
      <path d={d} fill="none" stroke="#fbbf24" strokeWidth={2.5}
        strokeDasharray={dashed} strokeDashoffset={0} opacity={0.9} />
      {/* 箭頭終點 */}
      {progress > 0.05 && (() => {
        const idx = Math.min(Math.floor(progress * (pts.length - 1)), pts.length - 2);
        const [x, y] = pts[Math.min(idx + 1, pts.length - 1)];
        return <circle cx={x} cy={y} r={5} fill="#fbbf24" opacity={0.9} />;
      })()}
      {/* 路線標籤 */}
      <text x={proj(43.0, 30.5)[0]} y={proj(43.0, 30.5)[1] - 8}
        fill="#fbbf24" fontSize={9} fontWeight="700" textAnchor="middle">
        ← 左勾拳
      </text>
    </g>
  );
}

// ── 設施HP顯示 ────────────────────────────────────────────────────────────────
function FacilityMarker({ id, lng, lat, label, hp }) {
  const [x, y] = proj(lng, lat);
  const r = 7;
  const color = hp > 0.6 ? '#ef4444' : hp > 0.3 ? '#f97316' : '#6b7280';
  return (
    <g transform={`translate(${x},${y})`}>
      <circle r={r} fill={color} stroke="#fff" strokeWidth={1} opacity={0.85} />
      <text x={0} y={r + 9} textAnchor="middle"
        fill="#e2e8f0" fontSize={8} fontWeight="600">{label}</text>
      {/* HP 條 */}
      <rect x={-r} y={r + 10} width={r * 2 * hp} height={3}
        rx={1} fill={hp > 0.5 ? '#22c55e' : hp > 0.25 ? '#f59e0b' : '#6b7280'} />
      <rect x={-r} y={r + 10} width={r * 2} height={3}
        rx={1} fill="none" stroke="#475569" strokeWidth={0.5} />
    </g>
  );
}

// ── 主地圖元件 ────────────────────────────────────────────────────────────────
export default function DesertStormMap({ result, groundProgress = 0 }) {
  const [hover, setHover] = useState(null);

  const units = result?.coalition_units ?? {};
  const iraqUnits = result?.iraq_units ?? {};
  const facilities = result?.facilities ?? {};

  return (
    <div className="relative">
      <svg width={W} height={H}
        style={{ background: 'linear-gradient(135deg, #0f172a 0%, #1a2235 100%)', borderRadius: 8 }}>

        {/* ── 地區填色 ── */}
        {REGIONS.map(r => (
          <path key={r.id} d={toPolyPath(r.poly)}
            fill={SIDE_COLORS[r.side].fill}
            stroke={SIDE_COLORS[r.side].stroke}
            strokeWidth={1.5}
            opacity={0.85}
          />
        ))}

        {/* ── 地名標籤 ── */}
        {[
          { label: '伊拉克', lng: 44.5, lat: 32.0 },
          { label: '巴格達', lng: 44.4, lat: 33.5 },
          { label: '巴士拉', lng: 47.7, lat: 30.5 },
          { label: '科威特', lng: 47.9, lat: 29.4 },
          { label: '沙烏地阿拉伯', lng: 46.5, lat: 25.5 },
          { label: '達蘭', lng: 50.1, lat: 26.4 },
          { label: '波斯灣', lng: 50.5, lat: 27.5 },
          { label: '約旦', lng: 36.5, lat: 31.0 },
        ].map(({ label, lng, lat }) => {
          const [x, y] = proj(lng, lat);
          return (
            <text key={label} x={x} y={y} textAnchor="middle"
              fill="#94a3b8" fontSize={10} fontFamily="sans-serif" opacity={0.7}>
              {label}
            </text>
          );
        })}

        {/* ── 左勾拳路線 ── */}
        <LeftHookArrow progress={groundProgress} />

        {/* ── 設施標記 ── */}
        {Object.entries(FACILITY_POSITIONS).map(([id, { lng, lat, label }]) => {
          const hp = facilities[id]?.hp ?? 1.0;
          return <FacilityMarker key={id} id={id} lng={lng} lat={lat} label={label} hp={hp} />;
        })}

        {/* ── 聯軍單位 ── */}
        {Object.entries(UNIT_POSITIONS)
          .filter(([id]) => id in { US_VII_CORPS: 1, US_XVIII_CORPS: 1, US_MARINES: 1,
            UK_1ST_ARMOR: 1, FR_6TH_ARMOR: 1, EG_2ND_CORPS: 1, SA_JFC: 1,
            KW_EXILE: 1, US_GULF_FLEET: 1, US_USAF_SAUDI: 1, US_F117: 1, US_B52: 1 })
          .map(([id, pos]) => {
            const [x, y] = proj(pos.lng, pos.lat);
            const strength = (units[id]?.strength ?? 0.9);
            const hp = strength;
            return renderUnitIcon(pos.type, x, y, UNIT_COLORS.COALITION, pos.label, hp);
          })}

        {/* ── 伊拉克單位 ── */}
        {Object.entries(UNIT_POSITIONS)
          .filter(([id]) => id in { IQ_RGFC_NORTH: 1, IQ_KUWAIT_OCC: 1, IQ_BASRA_DEF: 1,
            IQ_AD_NETWORK: 1, IQ_SCUD_WEST: 1, IQ_COASTAL: 1 })
          .map(([id, pos]) => {
            const [x, y] = proj(pos.lng, pos.lat);
            const strength = (iraqUnits[id]?.strength ?? 0.8);
            return renderUnitIcon(pos.type, x, y, UNIT_COLORS.IRAQ, pos.label, strength);
          })}

        {/* ── 以色列壓力指示 ── */}
        {result && (
          <g transform={`translate(${W - 90}, 20)`}>
            <rect x={0} y={0} width={80} height={38} rx={4}
              fill="#1e293b" stroke="#475569" strokeWidth={1} />
            <text x={40} y={13} textAnchor="middle"
              fill="#94a3b8" fontSize={8}>以色列壓力</text>
            <rect x={6} y={18} width={68} height={8} rx={2}
              fill="#1f2937" stroke="#374151" strokeWidth={0.5} />
            <rect x={6} y={18}
              width={68 * Math.min(1, (result.scud_pressure ?? 0) / 100)} height={8}
              rx={2}
              fill={(result.scud_pressure ?? 0) >= 75 ? '#ef4444' :
                    (result.scud_pressure ?? 0) >= 50 ? '#f97316' : '#3b82f6'} />
            <text x={40} y={33} textAnchor="middle"
              fill="#e2e8f0" fontSize={8} fontWeight="700">
              {result.scud_pressure ?? 0}/100
              {result.israel_intervened ? ' ⚠️介入' : ''}
            </text>
          </g>
        )}

        {/* ── 科威特解放進度 ── */}
        {result && (
          <g transform={`translate(${W - 90}, 68)`}>
            <rect x={0} y={0} width={80} height={38} rx={4}
              fill="#1e293b" stroke="#475569" strokeWidth={1} />
            <text x={40} y={13} textAnchor="middle"
              fill="#94a3b8" fontSize={8}>科威特解放</text>
            <rect x={6} y={18} width={68} height={8} rx={2}
              fill="#1f2937" stroke="#374151" strokeWidth={0.5} />
            <rect x={6} y={18}
              width={68 * (result.kuwait_liberation ?? 0)} height={8}
              rx={2}
              fill={(result.kuwait_liberation ?? 0) >= 0.9 ? '#22c55e' :
                    (result.kuwait_liberation ?? 0) >= 0.5 ? '#f59e0b' : '#ef4444'} />
            <text x={40} y={33} textAnchor="middle"
              fill="#e2e8f0" fontSize={8} fontWeight="700">
              {Math.round((result.kuwait_liberation ?? 0) * 100)}%
            </text>
          </g>
        )}

        {/* ── 圖例 ── */}
        <g transform={`translate(10, ${H - 100})`}>
          <rect x={0} y={0} width={140} height={92} rx={4}
            fill="#0f172a" stroke="#334155" strokeWidth={1} opacity={0.9} />
          <text x={70} y={13} textAnchor="middle"
            fill="#94a3b8" fontSize={8} fontWeight="600">圖例</text>
          {[
            { type: 'ARMOR',       color: '#1d4ed8', label: '裝甲部隊' },
            { type: 'AIR',         color: '#1d4ed8', label: '空軍' },
            { type: 'AIRBORNE',    color: '#1d4ed8', label: '空降部隊' },
            { type: 'MISSILE',     color: '#b91c1c', label: 'Scud飛彈' },
            { type: 'AIR_DEFENSE', color: '#b91c1c', label: '防空系統' },
          ].map(({ type, color, label }, i) => (
            <g key={type} transform={`translate(12, ${18 + i * 14})`}>
              {renderUnitIcon(type, 8, 6, color, null, null)}
              <text x={22} y={10} fill="#cbd5e1" fontSize={8}>{label}</text>
            </g>
          ))}
        </g>

        {/* ── 回合/階段標示 ── */}
        {result && (
          <text x={10} y={16} fill="#64748b" fontSize={9} fontFamily="monospace">
            T{result.total_turns ?? 0} · {result.phase_ended === 'GROUND' ? '地面戰' : '空戰'}
          </text>
        )}
      </svg>
    </div>
  );
}
