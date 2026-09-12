import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';

// ── Colors ────────────────────────────────────────────────────────────────
const REGION_COLORS = {
  NORTH: '#2563eb', CENTRAL: '#16a34a', SOUTH: '#dc2626',
  EAST: '#9333ea', ISLANDS: '#d97706',
};
const LABELS = { NORTH: '北部', CENTRAL: '中部', SOUTH: '南部', EAST: '東部', ISLANDS: '離島' };
const LOC_COLORS = { COMMAND: '#fbbf24', AIRFIELD: '#38bdf8', NAVAL: '#a78bfa', RADAR: '#34d399', MISSILE: '#f87171' };

// ── Key locations: tier 1 = 預設顯示，tier 2 = 縮放後才顯示 ──────────────
// tier 1：約 12 個核心戰略設施
const KEY_LOCATIONS_T1 = [
  { name: '衡山指揮所', lat: 25.0295, lng: 121.5380, type: 'COMMAND',  dir: 'E' },
  { name: '桃園機場',   lat: 25.0797, lng: 121.2342, type: 'AIRFIELD', dir: 'NW' },
  { name: '清泉崗基地', lat: 24.2647, lng: 120.6208, type: 'AIRFIELD', dir: 'W' },
  { name: '佳山基地',   lat: 24.0230, lng: 121.6130, type: 'AIRFIELD', dir: 'E' },
  { name: '左營軍港',   lat: 22.7002, lng: 120.2820, type: 'NAVAL',    dir: 'W' },
  { name: '基隆港',     lat: 25.1330, lng: 121.7400, type: 'NAVAL',    dir: 'NE' },
  { name: '蘇澳軍港',   lat: 24.5946, lng: 121.8570, type: 'NAVAL',    dir: 'E' },
  { name: '樂山雷達',   lat: 24.6890, lng: 121.2360, type: 'RADAR',    dir: 'SE' },
  { name: '九鵬基地',   lat: 22.0730, lng: 120.8590, type: 'MISSILE',  dir: 'SE' },
  { name: '台南基地',   lat: 22.9504, lng: 120.2056, type: 'AIRFIELD', dir: 'SW' },
  { name: '新竹基地',   lat: 24.8180, lng: 120.9390, type: 'AIRFIELD', dir: 'W' },
  { name: '嘉義機場',   lat: 23.4618, lng: 120.3928, type: 'AIRFIELD', dir: 'W' },
];
// tier 2：縮放後顯示的次要設施
const KEY_LOCATIONS_T2 = [
  { name: '總統府',     lat: 25.0400, lng: 121.5119, type: 'COMMAND',  dir: 'NE' },
  { name: '國防部',     lat: 25.0340, lng: 121.5200, type: 'COMMAND',  dir: 'SE' },
  { name: '松山機場',   lat: 25.0694, lng: 121.5525, type: 'AIRFIELD', dir: 'NE' },
  { name: '核二廠',     lat: 25.2880, lng: 121.5860, type: 'POWER',    dir: 'NE' },
  { name: '大潭電廠',   lat: 25.0490, lng: 121.0380, type: 'POWER',    dir: 'NW' },
  { name: '台中發電廠', lat: 24.2110, lng: 120.4810, type: 'POWER',    dir: 'W' },
  { name: '興達電廠',   lat: 22.8600, lng: 120.1980, type: 'POWER',    dir: 'SW' },
  { name: '淡水海纜站', lat: 25.1800, lng: 121.4400, type: 'CYBER',    dir: 'NW' },
  { name: '頭城海纜站', lat: 24.8600, lng: 121.8300, type: 'CYBER',    dir: 'E' },
  { name: '枋山海纜站', lat: 22.2600, lng: 120.6500, type: 'CYBER',    dir: 'S' },
  { name: '高雄煉油廠', lat: 22.7200, lng: 120.3000, type: 'FUEL',     dir: 'W' },
  { name: '龍潭超高壓', lat: 24.8650, lng: 121.2160, type: 'POWER_GRID', dir: 'NW' },
  { name: '中寮超高壓', lat: 23.8800, lng: 120.7700, type: 'POWER_GRID', dir: 'W' },
];

// Direction to offset vector (longer lines for clarity)
const DIR_OFFSETS = {
  N:  { ox: 0,   oy: -16 }, NE: { ox: 14, oy: -12 }, E:  { ox: 18, oy: 0 },
  SE: { ox: 14, oy: 12 },   S:  { ox: 0,   oy: 16 },  SW: { ox: -14, oy: 12 },
  W:  { ox: -18, oy: 0 },   NW: { ox: -14, oy: -12 },
};

// ── Unit type symbols + labels ────────────────────────────────────────────
const TYPE_SYMBOLS = {
  GROUND:'╳', ARMORED:'○', ARTILLERY:'●', ROCKET_ARTILLERY:'△',
  AIR:'✈', NAVAL:'⚓', SUBMARINE:'≋', NAVAL_MINELAYER:'✱',
  AIR_DEFENSE:'⊕', ENGINEER:'E',
  AMPHIBIOUS:'⛵', MISSILE:'↑',
};
const BRANCH_LABELS = {
  GROUND:'步兵', ARMORED:'裝甲', ARTILLERY:'砲兵', ROCKET_ARTILLERY:'火箭',
  AIR:'空軍', NAVAL:'海軍', SUBMARINE:'潛艦', NAVAL_MINELAYER:'佈雷',
  AIR_DEFENSE:'防空', ENGINEER:'工兵',
  AMPHIBIOUS:'兩棲', MISSILE:'飛彈',
};

// ── Projection / Geo helpers ──────────────────────────────────────────────
function proj(lng, lat, b, w, h, p = 30) {
  return [p + ((lng - b[0]) / (b[2] - b[0])) * (w - 2*p), p + ((b[3] - lat) / (b[3] - b[1])) * (h - 2*p)];
}
function getBounds(gj) {
  let mn = [Infinity, Infinity], mx = [-Infinity, -Infinity];
  for (const f of gj.features) {
    const cs = f.geometry.type === 'Polygon' ? f.geometry.coordinates.flat() : f.geometry.coordinates.flat(2);
    for (const [x, y] of cs) { mn = [Math.min(mn[0],x), Math.min(mn[1],y)]; mx = [Math.max(mx[0],x), Math.max(mx[1],y)]; }
  }
  return [mn[0], mn[1], mx[0], mx[1]];
}
function toPath(geo, b, w, h) {
  const ring = r => r.map(([lng, lat], i) => { const [x,y] = proj(lng, lat, b, w, h); return `${i?'L':'M'}${x.toFixed(1)},${y.toFixed(1)}`; }).join(' ') + ' Z';
  if (geo.type === 'Polygon') return geo.coordinates.map(ring).join(' ');
  if (geo.type === 'MultiPolygon') return geo.coordinates.flat().map(ring).join(' ');
  return '';
}

// ── Auto-spread overlapping points ────────────────────────────────────────
function spreadPoints(points, minDist = 14) {
  const out = [];
  for (const p of points) {
    let x = p.x, y = p.y;
    for (let attempt = 0; attempt < 12; attempt++) {
      const collision = out.some(o => Math.hypot(o.x - x, o.y - y) < minDist);
      if (!collision) break;
      const ang = (attempt / 12) * Math.PI * 2;
      x = p.x + Math.cos(ang) * minDist * (1 + attempt * 0.15);
      y = p.y + Math.sin(ang) * minDist * (1 + attempt * 0.15);
    }
    out.push({ ...p, x, y });
  }
  return out;
}

// ── Military Symbol (3-layer: echelon / symbol / designation) ─────────────
function MilSymbol({ x, y, unit, hovered, onHover, onLeave }) {
  const roc = unit.side === 'ROC';
  const c = roc ? '#93c5fd' : '#fca5a5';
  const cBright = roc ? '#60a5fa' : '#f87171';
  const bg = roc ? 'rgba(20,50,90,0.95)' : 'rgba(90,20,20,0.95)';
  const S = 7;  // 縮小：原本 10
  const ECH = { DIVISION:'XX', BRIGADE:'X', REGIMENT:'III', BATTALION:'II', COMPANY:'I' };
  const designation = (unit.name || '').replace(/^(ROC|PLA)\s*/, '');

  return (
    <g transform={`translate(${x},${y})`}
      onMouseEnter={onHover} onMouseLeave={onLeave}
      style={{ cursor: 'pointer' }}>
      {/* Echelon — 只在 hover 時顯示 */}
      {hovered && (
        <text x="0" y={-S/2-2} fill={cBright} fontSize="3.5" textAnchor="middle" fontWeight="bold">
          {ECH[unit.echelon]||''}
        </text>
      )}
      {/* Box + symbol */}
      <rect x={-S/2} y={-S/2} width={S} height={S}
        fill={bg} stroke={cBright} strokeWidth={hovered ? 1.5 : 0.8} rx="1" />
      <text x="0" y="0.5" fill={c} fontSize="4.5" textAnchor="middle" dominantBaseline="middle" fontWeight="bold">
        {TYPE_SYMBOLS[unit.unit_type]||'?'}
      </text>
      {/* Designation — 只在 hover 時顯示 */}
      {hovered && (
        <text x="0" y={S/2+4.5} fill="rgba(255,255,255,0.8)" fontSize="3" textAnchor="middle">
          {designation}
        </text>
      )}
    </g>
  );
}

// ── Location with leader line ─────────────────────────────────────────────
function LocMarker({ x, y, loc }) {
  const c = LOC_COLORS[loc.type] || '#fff';
  const off = DIR_OFFSETS[loc.dir] || DIR_OFFSETS.E;
  const lx = x + off.ox, ly = y + off.oy;
  return (
    <g>
      <circle cx={x} cy={y} r="1.2" fill={c} fillOpacity="0.85" />
      <line x1={x} y1={y} x2={lx} y2={ly} stroke={c} strokeWidth="0.3" strokeOpacity="0.4" />
      <text x={lx + (off.ox >= 0 ? 2 : -2)} y={ly + 1}
        fill={c} fontSize="3" fillOpacity="0.8"
        textAnchor={off.ox >= 0 ? 'start' : 'end'}>
        {loc.name}
      </text>
    </g>
  );
}

// ── Layer Toggle Button ───────────────────────────────────────────────────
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

// ── Main Map ──────────────────────────────────────────────────────────────
export default function TaiwanMap({
  interactive = false, onRegionClick, units = [],
  showKeyLocations = true, className = '',
}) {
  const [gj, setGj] = useState(null);
  const [hov, setHov] = useState(null);       // hovered county
  const [hovUnit, setHovUnit] = useState(null); // hovered unit
  const [tip, setTip] = useState(null);
  const [unitTip, setUnitTip] = useState(null);
  const cRef = useRef(null);
  const sRef = useRef(null);

  // Layers
  const [layerBase, setLayerBase] = useState(true);   // 戰略層
  const [layerUnits, setLayerUnits] = useState(true);  // 部隊層
  const [layerCombat, setLayerCombat] = useState(false); // 戰鬥層 (future)

  // Legend
  const [legendOpen, setLegendOpen] = useState(false);

  // Zoom/Pan
  const [vb, setVb] = useState({ x: 0, y: 0, w: 500, h: 650 });
  const [pan, setPan] = useState(false);
  const [ps, setPs] = useState({ x:0, y:0, vx:0, vy:0 });
  const W = 500, H = 650;

  useEffect(() => { fetch('/api/geojson/taiwan').then(r=>r.ok?r.json():null).then(d=>d&&setGj(d)).catch(()=>{}); }, []);
  const bounds = useMemo(() => gj ? getBounds(gj) : null, [gj]);

  // 縮放層級：vb.w 越小 = 放大越多（預設 W=500）
  const zoomLevel = vb.w < 200 ? 'close' : vb.w < 350 ? 'mid' : 'far';
  // far: 只顯示 tier1；mid/close: 也顯示 tier2
  const visibleLocations = useMemo(() => {
    if (zoomLevel === 'far') return KEY_LOCATIONS_T1;
    return [...KEY_LOCATIONS_T1, ...KEY_LOCATIONS_T2];
  }, [zoomLevel]);

  // Spread unit positions to avoid overlap
  const spreadUnits = useMemo(() => {
    if (!bounds) return [];
    const raw = units.filter(u => u.latitude && u.longitude).map(u => {
      const [x, y] = proj(u.longitude, u.latitude, bounds, W, H);
      return { ...u, x, y };
    });
    return spreadPoints(raw, 10);
  }, [units, bounds]);

  // Zoom
  const onWheel = useCallback(e => {
    e.preventDefault();
    const svg = sRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    const mx = e.clientX - rc.left, my = e.clientY - rc.top;
    const px = vb.x + (mx/rc.width)*vb.w, py = vb.y + (my/rc.height)*vb.h;
    const f = e.deltaY > 0 ? 1.15 : 0.87;
    const nw = Math.max(60, Math.min(W*3, vb.w*f)), nh = Math.max(78, Math.min(H*3, vb.h*f));
    setVb({ x: px-(mx/rc.width)*nw, y: py-(my/rc.height)*nh, w: nw, h: nh });
  }, [vb]);

  const zoomIn = () => setVb(v => { const cx=v.x+v.w/2,cy=v.y+v.h/2,nw=v.w*0.75,nh=v.h*0.75; return {x:cx-nw/2,y:cy-nh/2,w:nw,h:nh}; });
  const zoomOut = () => setVb(v => { const cx=v.x+v.w/2,cy=v.y+v.h/2,nw=Math.min(W*3,v.w*1.33),nh=Math.min(H*3,v.h*1.33); return {x:cx-nw/2,y:cy-nh/2,w:nw,h:nh}; });
  const reset = () => setVb({x:0,y:0,w:W,h:H});

  const onMD = useCallback(e => { if(e.button!==0)return; setPan(true); setPs({x:e.clientX,y:e.clientY,vx:vb.x,vy:vb.y}); }, [vb]);
  const onMM = useCallback(e => { if(!pan)return; const svg=sRef.current; if(!svg)return; const rc=svg.getBoundingClientRect(); setVb(v=>({...v,x:ps.vx-(e.clientX-ps.x)/rc.width*vb.w,y:ps.vy-(e.clientY-ps.y)/rc.height*vb.h})); }, [pan,ps,vb.w,vb.h]);
  const onMU = useCallback(() => setPan(false), []);

  // Unit hover handler
  const handleUnitHover = (u, e) => {
    setHovUnit(u.unit_id);
    const rc = cRef.current?.getBoundingClientRect();
    setUnitTip({
      x: e.clientX - (rc?.left||0) + 12,
      y: e.clientY - (rc?.top||0) - 10,
      unit: u,
    });
  };

  if (!gj||!bounds) return <div className={`${className} flex items-center justify-center h-64 border border-[var(--color-border)] rounded-lg bg-[#0c1520]`}><span className="text-[var(--color-text-muted)] text-sm">載入地圖中...</span></div>;

  return (
    <div ref={cRef} className={`taiwan-map-container relative ${className}`}>
      {/* ── Right controls ─────────────────────────────────────────── */}
      <div className="absolute top-2 right-2 z-20 flex flex-col gap-1">
        <LayerBtn icon="🗺" label="戰略層" active={layerBase} onClick={() => setLayerBase(!layerBase)} />
        <LayerBtn icon="⚑" label="部隊層" active={layerUnits} onClick={() => setLayerUnits(!layerUnits)} />
        <LayerBtn icon="⚔" label="戰鬥層" active={layerCombat} onClick={() => setLayerCombat(!layerCombat)} />
        <div className="h-px bg-[var(--color-border)] my-0.5" />
        <button onClick={zoomIn} className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-sm text-emerald-400 hover:bg-[var(--color-border)]">+</button>
        <button onClick={zoomOut} className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-sm text-emerald-400 hover:bg-[var(--color-border)]">−</button>
        <button onClick={reset} className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-[10px] text-emerald-400 hover:bg-[var(--color-border)]">⟲</button>
      </div>

      {/* ── SVG Map ────────────────────────────────────────────────── */}
      <svg ref={sRef} viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
        className="w-full h-auto max-h-[650px] select-none"
        style={{ filter:'drop-shadow(0 4px 12px rgba(0,0,0,0.3))', cursor: pan?'grabbing':'grab' }}
        onWheel={onWheel} onMouseDown={onMD} onMouseMove={onMM} onMouseUp={onMU} onMouseLeave={onMU}>
        <rect x={vb.x-300} y={vb.y-300} width={vb.w+600} height={vb.h+600} fill="#080e0b" />

        {/* Grid */}
        {Array.from({length:20}).map((_,i)=>(
          <React.Fragment key={`g${i}`}>
            <line x1="0" y1={i*40} x2={W} y2={i*40} stroke="#131f17" strokeWidth="0.3" strokeDasharray="2,8"/>
            <line x1={i*40} y1="0" x2={i*40} y2={H} stroke="#131f17" strokeWidth="0.3" strokeDasharray="2,8"/>
          </React.Fragment>
        ))}

        {/* ── Layer 1: Strategic (regions + locations) ──────────────── */}
        {/* County polygons – low saturation */}
        {gj.features.map((f,i) => {
          const r=f.properties.region, c=REGION_COLORS[r]||'#666';
          const ho=hov===f.properties.name;
          return <path key={i} d={toPath(f.geometry,bounds,W,H)} fill={c}
            fillOpacity={ho ? 0.35 : 0.18}
            stroke="rgba(255,255,255,0.08)" strokeWidth={ho?0.6:0.25}
            className={interactive?'cursor-pointer':''}
            onMouseEnter={e=>{setHov(f.properties.name);if(interactive){const rc=cRef.current?.getBoundingClientRect();setTip({x:e.clientX-(rc?.left||0)+10,y:e.clientY-(rc?.top||0)-10,f});}}}
            onMouseLeave={()=>{setHov(null);setTip(null);}}
            onClick={()=>interactive&&onRegionClick?.(r)}
            style={{transition:'fill-opacity 0.2s'}}/>;
        })}

        {/* Locations with leader lines — tier 1 always, tier 2 when zoomed */}
        {layerBase && showKeyLocations && visibleLocations.map((loc,i) => {
          const [x,y] = proj(loc.lng, loc.lat, bounds, W, H);
          return <LocMarker key={`l${i}`} x={x} y={y} loc={loc}/>;
        })}

        {/* ── Layer 2: Units ───────────────────────────────────────── */}
        {layerUnits && spreadUnits.map((u,i) => (
          <MilSymbol key={u.unit_id||i} x={u.x} y={u.y} unit={u}
            hovered={hovUnit === u.unit_id}
            onHover={(e) => handleUnitHover(u, e)}
            onLeave={() => { setHovUnit(null); setUnitTip(null); }}
          />
        ))}

        {/* ── Layer 3: Combat (placeholder) ─────────────────────────── */}
        {layerCombat && (
          <text x={W/2} y={H/2} fill="rgba(255,255,255,0.15)" fontSize="12" textAnchor="middle">
            戰鬥層 — 模擬執行後顯示
          </text>
        )}

        {/* Compass */}
        <g transform={`translate(${W-30},30)`}>
          <circle r="10" fill="none" stroke="#1a2d20" strokeWidth="0.4"/>
          <text y="-13" fill="#4a6a52" fontSize="5" textAnchor="middle">N</text>
          <polygon points="0,-8 -1.8,-3 1.8,-3" fill="#2d7a4a"/>
        </g>
      </svg>

      {/* ── County tooltip ─────────────────────────────────────────── */}
      {tip&&interactive&&(
        <div className="absolute bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg px-3 py-2 shadow-xl pointer-events-none z-10"
          style={{left:tip.x,top:tip.y}}>
          <div className="font-bold text-sm" style={{color:REGION_COLORS[tip.f.properties.region]}}>{tip.f.properties.name}</div>
          <div className="text-xs text-[var(--color-text-muted)]">{LABELS[tip.f.properties.region]} · {tip.f.properties.defense_priority}</div>
        </div>
      )}

      {/* ── Unit tooltip (hover detail) ────────────────────────────── */}
      {unitTip && (
        <div className="absolute bg-gray-900/95 border border-gray-600 rounded-lg px-3 py-2 shadow-xl pointer-events-none z-20"
          style={{ left: unitTip.x, top: unitTip.y, minWidth: 140 }}>
          <div className="font-bold text-sm" style={{ color: unitTip.unit.side === 'ROC' ? '#93c5fd' : '#fca5a5' }}>
            {unitTip.unit.name}
          </div>
          <div className="text-xs text-gray-400 mt-0.5">
            {BRANCH_LABELS[unitTip.unit.unit_type] || unitTip.unit.unit_type} · {unitTip.unit.echelon}
          </div>
          {unitTip.unit.strength !== undefined && (
            <div className="mt-1.5 space-y-0.5 text-xs">
              <div className="flex justify-between">
                <span className="text-gray-500">戰力</span>
                <span style={{ color: unitTip.unit.strength > 0.7 ? '#4ade80' : unitTip.unit.strength > 0.4 ? '#fbbf24' : '#f87171' }}>
                  {(unitTip.unit.strength * 100).toFixed(0)}%
                </span>
              </div>
              {unitTip.unit.morale !== undefined && (
                <div className="flex justify-between">
                  <span className="text-gray-500">士氣</span>
                  <span className="text-gray-300">{(unitTip.unit.morale * 100).toFixed(0)}%</span>
                </div>
              )}
              {unitTip.unit.ammo !== undefined && (
                <div className="flex justify-between">
                  <span className="text-gray-500">彈藥</span>
                  <span className="text-gray-300">{(unitTip.unit.ammo * 100).toFixed(0)}%</span>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ── Collapsible Legend ──────────────────────────────────────── */}
      <div className="mt-2">
        <button onClick={() => setLegendOpen(!legendOpen)}
          className="mx-auto block text-xs text-[var(--color-text-muted)] hover:text-emerald-400 transition-colors">
          圖例 {legendOpen ? '▴' : '▾'}
        </button>
        {legendOpen && (
          <div className="mt-2 space-y-1.5 px-2 text-xs text-[var(--color-text-muted)]">
            {/* Regions */}
            <div className="flex flex-wrap gap-3 justify-center">
              {Object.entries(REGION_COLORS).map(([r,c])=>(
                <div key={r} className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded-full" style={{backgroundColor:c, opacity:0.5}}/>{LABELS[r]}
                </div>
              ))}
            </div>
            {/* Location types */}
            <div className="flex flex-wrap gap-3 justify-center">
              {Object.entries(LOC_COLORS).map(([t,c])=>{
                const n={COMMAND:'指揮中心',AIRFIELD:'機場/基地',NAVAL:'軍港',RADAR:'雷達站',MISSILE:'飛彈基地'};
                return <div key={t} className="flex items-center gap-1"><span className="w-2 h-2 rounded-full" style={{backgroundColor:c}}/>{n[t]}</div>;
              })}
            </div>
            {/* Unit symbols - 2 rows */}
            <div className="flex flex-wrap gap-x-3 gap-y-0.5 justify-center">
              {Object.entries(TYPE_SYMBOLS).slice(0,5).map(([k,v])=>(
                <div key={k} className="flex items-center gap-1"><span className="text-blue-300 font-bold">{v}</span>{BRANCH_LABELS[k]}</div>
              ))}
            </div>
            <div className="flex flex-wrap gap-x-3 gap-y-0.5 justify-center">
              {Object.entries(TYPE_SYMBOLS).slice(5).map(([k,v])=>(
                <div key={k} className="flex items-center gap-1"><span className="text-blue-300 font-bold">{v}</span>{BRANCH_LABELS[k]}</div>
              ))}
            </div>
            {/* Echelon + IFF */}
            <div className="flex flex-wrap gap-x-3 justify-center">
              {[['XX','師'],['X','旅'],['III','團'],['II','營'],['I','連']].map(([s,n])=>(
                <div key={s} className="flex items-center gap-1"><span className="text-blue-300 font-bold">{s}</span>{n}</div>
              ))}
              <span className="mx-1 text-gray-600">|</span>
              <div className="flex items-center gap-1"><span className="w-3 h-3 border border-blue-400 rounded-sm" style={{background:'rgba(20,50,90,0.9)'}}/>我方</div>
              <div className="flex items-center gap-1"><span className="w-3 h-3 border border-red-400 rounded-sm" style={{background:'rgba(90,20,20,0.9)'}}/>敵方</div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
