import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';

// ── Bounding Box (from config.json) ──────────────────────────────────────
// SW: (110.0°E, 18.0°N)  NE: (132.0°E, 34.0°N)
const CHAIN_BOUNDS = [110.0, 18.0, 132.0, 34.0];

// ── Territory Colors ──────────────────────────────────────────────────────
const SIDE_COLORS = {
  PLA:         '#dc2626', // 紅
  US_JAPAN:    '#2563eb', // 藍
  JAPAN:       '#3b82f6', // 淺藍
  PHILIPPINES: '#16a34a', // 綠
  ROC:         '#d97706', // 橙
};

const TERRITORY_LABELS = {
  CN_FUJIAN:    '福建省',
  CN_ZHEJIANG:  '浙江省',
  CN_GUANGDONG: '廣東省',
  JP_OKINAWA:   '沖繩縣',
  JP_KAGOSHIMA: '鹿兒島縣',
  PH_NORTH_LUZON: '呂宋北部',
};

// ── Facility sub-category colors ──────────────────────────────────────────
const FACILITY_COLORS = {
  AIR_BASE:       '#38bdf8',
  NAVAL_BASE:     '#a78bfa',
  MISSILE_BASE:   '#f87171',
  RADAR:          '#34d399',
  COMMAND_CENTER: '#fbbf24',
};

// ── Projection (same logic as TaiwanMap) ─────────────────────────────────
const W = 600, H = 520;
const PAD = 30;

function proj(lng, lat, b = CHAIN_BOUNDS) {
  return [
    PAD + ((lng - b[0]) / (b[2] - b[0])) * (W - 2 * PAD),
    PAD + ((b[3] - lat) / (b[3] - b[1])) * (H - 2 * PAD),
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

// ── Direction offsets for leader lines ───────────────────────────────────
const DIR_OFFSETS = {
  N:  { ox:  0,  oy: -22 }, NE: { ox:  18, oy: -16 }, E:  { ox:  24, oy:  0 },
  SE: { ox:  18, oy:  16 }, S:  { ox:  0,  oy:  22 }, SW: { ox: -18, oy:  16 },
  W:  { ox: -24, oy:  0 }, NW: { ox: -18, oy: -16 },
};

// ── Key facilities to label ───────────────────────────────────────────────
const LABELED_FACILITIES = {
  // PLA
  PLA_ZHOUSHAN_NB:    { dir: 'N',  label: '舟山海軍基地 / 驅逐艦隊' },
  PLA_LUQIAO_AFB:     { dir: 'E',  label: '路橋空軍基地' },
  PLA_SANDUAO_NB:     { dir: 'W',  label: '三都澳海軍基地' },
  PLA_FUZHOU_MISSILE: { dir: 'W',  label: '福州導彈旅 / DF-16' },
  PLA_HUIAN_AFB:      { dir: 'SW', label: '惠安空軍基地 / 殲-16' },
  PLA_XIAMEN_NB:      { dir: 'W',  label: '廈門海軍基地' },
  PLA_WAISHA_AFB:     { dir: 'SW', label: '外砂空軍基地 / 殲-11' },
  // Japan / US
  JP_YONAGUNI_RADAR:  { dir: 'S',  label: '與那國島 / 監偵雷達' },
  JP_ISHIGAKI_CAMP:   { dir: 'SE', label: '石垣島駐屯地 / 反艦飛彈' },
  JP_MIYAKO_MISSILE:  { dir: 'N',  label: '宮古島 / 反艦飛彈、雷達' },
  US_KADENA_AB:       { dir: 'E',  label: '嘉手納 / F-15C、KC-135' },
  JP_AMAMI_MISSILE:   { dir: 'NE', label: '奄美大島 / 反艦飛彈' },
  JP_KANOYA_AB:       { dir: 'NE', label: '鹿屋航空基地 / P-1哨戒機' },
  // Philippines
  PH_MAVULIS_POST:    { dir: 'E',  label: '雅米島前哨 / 監視站' },
  PH_ITBAYAT_RADAR:   { dir: 'W',  label: '伊特巴亞特 / 雷達' },
};

// ── Leader line marker ────────────────────────────────────────────────────
function FacLabel({ x, y, fac }) {
  const cfg = LABELED_FACILITIES[fac.properties.id];
  if (!cfg) return null;
  const off = DIR_OFFSETS[cfg.dir];
  const lx = x + off.ox, ly = y + off.oy;
  const side = fac.properties.side;
  const c = side === 'PLA' ? '#fca5a5' : side === 'PHILIPPINES' ? '#86efac' : '#93c5fd';
  const anchor = off.ox > 0 ? 'start' : off.ox < 0 ? 'end' : 'middle';
  return (
    <g style={{ pointerEvents: 'none' }}>
      <line x1={x} y1={y} x2={lx} y2={ly} stroke={c} strokeWidth="0.4" strokeOpacity="0.6" />
      <text x={lx + (off.ox > 0 ? 2 : off.ox < 0 ? -2 : 0)} y={ly + 1.5}
        fill={c} fontSize="3.5" fillOpacity="0.9" textAnchor={anchor}
        style={{ userSelect: 'none' }}>
        {cfg.label}
      </text>
    </g>
  );
}

// ── Strategic points (海峽、海峽標注) ───────────────────────────────────
const STRATEGIC_LABELS = [
  { name: '台灣海峽', lat: 24.50, lng: 119.50, type: 'SEA' },
  { name: '巴士海峽', lat: 21.00, lng: 121.50, type: 'SEA' },
  { name: '宮古海峽', lat: 25.70, lng: 126.50, type: 'SEA' },
  { name: '台灣', lat: 23.80, lng: 120.90, type: 'ROC' },
  { name: '宮古島', lat: 24.79, lng: 125.28, type: 'ISLAND' },
  { name: '與那國島', lat: 24.47, lng: 123.01, type: 'ISLAND' },
  { name: '巴丹群島', lat: 20.45, lng: 121.97, type: 'ISLAND' },
];

// ── Layer Toggle Button ───────────────────────────────────────────────────
function LayerBtn({ icon, label, active, onClick }) {
  return (
    <button
      onClick={onClick}
      title={label}
      className={`w-8 h-8 rounded flex items-center justify-center text-sm transition-all border ${
        active
          ? 'bg-emerald-900/60 border-emerald-500/50 text-emerald-400'
          : 'bg-[var(--color-surface)] border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-white'
      }`}
    >
      {icon}
    </button>
  );
}

// ── Main Component ────────────────────────────────────────────────────────
export default function IslandChainMap({ className = '' }) {
  const [geoGj, setGeoGj] = useState(null);
  const [facGj, setFacGj] = useState(null);
  const [hovTerr, setHovTerr] = useState(null);
  const [hovFac, setHovFac] = useState(null);
  const [tip, setTip] = useState(null);
  const [facTip, setFacTip] = useState(null);
  const cRef = useRef(null);
  const sRef = useRef(null);

  // Layers
  const [layerTerr, setLayerTerr] = useState(true);
  const [layerFac, setLayerFac] = useState(true);
  const [layerLabels, setLayerLabels] = useState(true);
  const [legendOpen, setLegendOpen] = useState(false);

  // Zoom/Pan
  const [vb, setVb] = useState({ x: 0, y: 0, w: W, h: H });
  const [pan, setPan] = useState(false);
  const [ps, setPs] = useState({ x: 0, y: 0, vx: 0, vy: 0 });

  useEffect(() => {
    fetch('/api/geojson/island-chain')
      .then(r => r.ok ? r.json() : null)
      .then(d => d && setGeoGj(d))
      .catch(() => {});
    fetch('/api/geojson/island-chain/facilities')
      .then(r => r.ok ? r.json() : null)
      .then(d => d && setFacGj(d))
      .catch(() => {});
  }, []);

  // Zoom handlers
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

  const zoomIn  = () => setVb(v => { const cx = v.x + v.w / 2, cy = v.y + v.h / 2, nw = v.w * 0.75, nh = v.h * 0.75; return { x: cx - nw / 2, y: cy - nh / 2, w: nw, h: nh }; });
  const zoomOut = () => setVb(v => { const cx = v.x + v.w / 2, cy = v.y + v.h / 2, nw = Math.min(W * 3, v.w * 1.33), nh = Math.min(H * 3, v.h * 1.33); return { x: cx - nw / 2, y: cy - nh / 2, w: nw, h: nh }; });
  const reset   = () => setVb({ x: 0, y: 0, w: W, h: H });

  const onMD = useCallback(e => { if (e.button !== 0) return; setPan(true); setPs({ x: e.clientX, y: e.clientY, vx: vb.x, vy: vb.y }); }, [vb]);
  const onMM = useCallback(e => {
    if (!pan) return;
    const svg = sRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    setVb(v => ({ ...v, x: ps.vx - (e.clientX - ps.x) / rc.width * vb.w, y: ps.vy - (e.clientY - ps.y) / rc.height * vb.h }));
  }, [pan, ps, vb.w, vb.h]);
  const onMU = useCallback(() => setPan(false), []);

  const handleFacHover = (f, e) => {
    setHovFac(f.properties.id);
    const rc = cRef.current?.getBoundingClientRect();
    setFacTip({ x: e.clientX - (rc?.left || 0) + 12, y: e.clientY - (rc?.top || 0) - 10, fac: f.properties });
  };

  if (!geoGj) return (
    <div className={`${className} flex items-center justify-center h-64 border border-[var(--color-border)] rounded-lg bg-[#0c1520]`}>
      <span className="text-[var(--color-text-muted)] text-sm">載入第一島鏈地圖...</span>
    </div>
  );

  return (
    <div ref={cRef} className={`island-chain-map-container relative ${className}`}>
      {/* Controls */}
      <div className="absolute top-2 right-2 z-20 flex flex-col gap-1">
        <LayerBtn icon="🗺" label="領土層" active={layerTerr} onClick={() => setLayerTerr(!layerTerr)} />
        <LayerBtn icon="⚑" label="基地層" active={layerFac} onClick={() => setLayerFac(!layerFac)} />
        <LayerBtn icon="🔤" label="地名層" active={layerLabels} onClick={() => setLayerLabels(!layerLabels)} />
        <div className="h-px bg-[var(--color-border)] my-0.5" />
        <button onClick={zoomIn}  className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-sm text-emerald-400 hover:bg-[var(--color-border)]">+</button>
        <button onClick={zoomOut} className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-sm text-emerald-400 hover:bg-[var(--color-border)]">−</button>
        <button onClick={reset}   className="w-8 h-8 bg-[var(--color-surface)] border border-[var(--color-border)] rounded text-[10px] text-emerald-400 hover:bg-[var(--color-border)]">⟲</button>
      </div>

      {/* SVG */}
      <svg
        ref={sRef}
        viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
        className="w-full h-auto max-h-[600px] select-none"
        style={{ filter: 'drop-shadow(0 4px 12px rgba(0,0,0,0.3))', cursor: pan ? 'grabbing' : 'grab' }}
        onWheel={onWheel} onMouseDown={onMD} onMouseMove={onMM} onMouseUp={onMU} onMouseLeave={onMU}
      >
        {/* Background */}
        <rect x={vb.x - 300} y={vb.y - 300} width={vb.w + 600} height={vb.h + 600} fill="#060d10" />

        {/* Grid */}
        {Array.from({ length: 24 }).map((_, i) => (
          <React.Fragment key={`g${i}`}>
            <line x1="0" y1={i * 40} x2={W} y2={i * 40} stroke="#0d1f28" strokeWidth="0.3" strokeDasharray="2,8" />
            <line x1={i * 40} y1="0" x2={i * 40} y2={H} stroke="#0d1f28" strokeWidth="0.3" strokeDasharray="2,8" />
          </React.Fragment>
        ))}

        {/* Territory polygons */}
        {layerTerr && geoGj && geoGj.features.map((f, i) => {
          const side = f.properties.side;
          const c = SIDE_COLORS[side] || '#666';
          const ho = hovTerr === f.properties.territory_id;
          return (
            <path
              key={i}
              d={toPath(f.geometry)}
              fill={c}
              fillOpacity={ho ? 0.40 : 0.20}
              stroke={c}
              strokeWidth={ho ? 0.8 : 0.35}
              strokeOpacity={0.5}
              className="cursor-pointer"
              style={{ transition: 'fill-opacity 0.2s' }}
              onMouseEnter={e => {
                setHovTerr(f.properties.territory_id);
                const rc = cRef.current?.getBoundingClientRect();
                setTip({ x: e.clientX - (rc?.left || 0) + 10, y: e.clientY - (rc?.top || 0) - 10, f });
              }}
              onMouseLeave={() => { setHovTerr(null); setTip(null); }}
            />
          );
        })}

        {/* Taiwan placeholder (not in GeoJSON) */}
        {layerTerr && (() => {
          const [tx, ty] = proj(120.90, 23.80);
          return (
            <g>
              {/* 台灣略圖 - 用橢圓代替 */}
              <ellipse cx={tx} cy={ty} rx="9" ry="18"
                fill={SIDE_COLORS.ROC} fillOpacity="0.25"
                stroke={SIDE_COLORS.ROC} strokeWidth="0.6" strokeOpacity="0.6"
                strokeDasharray="2,2" />
            </g>
          );
        })()}

        {/* Facility markers */}
        {layerFac && facGj && facGj.features.map((f, i) => {
          const [lng, lat] = f.geometry.coordinates;
          const [x, y] = proj(lng, lat);
          const side = f.properties.side;
          const subcat = f.properties.sub_category || '';
          const c = FACILITY_COLORS[subcat] || (side === 'PLA' ? '#f87171' : side === 'PHILIPPINES' ? '#86efac' : '#93c5fd');
          const ho = hovFac === f.properties.id;
          return (
            <g key={`fac${i}`}
              onMouseEnter={e => handleFacHover(f, e)}
              onMouseLeave={() => { setHovFac(null); setFacTip(null); }}
              style={{ cursor: 'pointer' }}>
              <circle cx={x} cy={y} r={ho ? 3.5 : 2.2}
                fill={c} fillOpacity={ho ? 0.95 : 0.80}
                stroke={c} strokeWidth={ho ? 1 : 0.4} />
              {ho && <circle cx={x} cy={y} r="6" fill="none" stroke={c} strokeWidth="0.6" strokeOpacity="0.4" />}
            </g>
          );
        })}

        {/* Facility leader line labels */}
        {layerFac && facGj && facGj.features.map((f, i) => {
          const [lng, lat] = f.geometry.coordinates;
          const [x, y] = proj(lng, lat);
          return <FacLabel key={`lbl${i}`} x={x} y={y} fac={f} />;
        })}

        {/* Strategic labels */}
        {layerLabels && STRATEGIC_LABELS.map((sl, i) => {
          const [x, y] = proj(sl.lng, sl.lat);
          const isSea = sl.type === 'SEA';
          const isROC = sl.type === 'ROC';
          return (
            <text key={`sl${i}`} x={x} y={y}
              fill={isSea ? 'rgba(100,160,200,0.5)' : isROC ? 'rgba(217,119,6,0.7)' : 'rgba(180,180,180,0.55)'}
              fontSize={isSea ? '5' : isROC ? '6' : '4'}
              fontStyle={isSea ? 'italic' : 'normal'}
              fontWeight={isROC ? 'bold' : 'normal'}
              textAnchor="middle"
              style={{ pointerEvents: 'none', userSelect: 'none' }}>
              {sl.name}
            </text>
          );
        })}

        {/* Compass */}
        <g transform={`translate(${W - 30}, 30)`}>
          <circle r="10" fill="none" stroke="#1a2d20" strokeWidth="0.4" />
          <text y="-13" fill="#4a6a52" fontSize="5" textAnchor="middle">N</text>
          <polygon points="0,-8 -1.8,-3 1.8,-3" fill="#2d7a4a" />
        </g>

        {/* Scale indicator */}
        <g transform={`translate(20, ${H - 20})`}>
          <line x1="0" y1="0" x2="40" y2="0" stroke="#2d4a36" strokeWidth="1" />
          <line x1="0" y1="-2" x2="0" y2="2" stroke="#2d4a36" strokeWidth="0.8" />
          <line x1="40" y1="-2" x2="40" y2="2" stroke="#2d4a36" strokeWidth="0.8" />
          <text x="20" y="-4" fill="#4a6a52" fontSize="4" textAnchor="middle">~500km</text>
        </g>
      </svg>

      {/* Territory tooltip */}
      {tip && (
        <div className="absolute bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg px-3 py-2 shadow-xl pointer-events-none z-10"
          style={{ left: tip.x, top: tip.y }}>
          <div className="font-bold text-sm" style={{ color: SIDE_COLORS[tip.f.properties.side] }}>
            {TERRITORY_LABELS[tip.f.properties.territory_id] || tip.f.properties.name}
          </div>
          <div className="text-xs text-[var(--color-text-muted)]">
            {tip.f.properties.country} · {tip.f.properties.side}
          </div>
        </div>
      )}

      {/* Facility tooltip */}
      {facTip && (
        <div className="absolute bg-gray-900/95 border border-gray-600 rounded-lg px-3 py-2 shadow-xl pointer-events-none z-20"
          style={{ left: facTip.x, top: facTip.y, minWidth: 150 }}>
          <div className="font-bold text-sm text-white">{facTip.fac.name}</div>
          <div className="text-xs text-gray-400 mt-0.5">{facTip.fac.sub_category} · {facTip.fac.side}</div>
          {facTip.fac.strategic_value && (
            <div className="text-xs text-amber-400 mt-0.5">戰略價值 {facTip.fac.strategic_value}</div>
          )}
        </div>
      )}

      {/* Legend */}
      <div className="mt-2">
        <button onClick={() => setLegendOpen(!legendOpen)}
          className="mx-auto block text-xs text-[var(--color-text-muted)] hover:text-emerald-400 transition-colors">
          圖例 {legendOpen ? '▴' : '▾'}
        </button>
        {legendOpen && (
          <div className="mt-2 space-y-1.5 px-2 text-xs text-[var(--color-text-muted)]">
            {/* Sides */}
            <div className="flex flex-wrap gap-3 justify-center">
              {Object.entries(SIDE_COLORS).map(([s, c]) => (
                <div key={s} className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded-full" style={{ backgroundColor: c, opacity: 0.6 }} />
                  {s}
                </div>
              ))}
            </div>
            {/* Facility types */}
            <div className="flex flex-wrap gap-3 justify-center">
              {Object.entries(FACILITY_COLORS).map(([t, c]) => {
                const n = { AIR_BASE: '空軍基地', NAVAL_BASE: '海軍基地', MISSILE_BASE: '飛彈基地', RADAR: '雷達站', COMMAND_CENTER: '指揮中心' };
                return (
                  <div key={t} className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: c }} />{n[t]}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
