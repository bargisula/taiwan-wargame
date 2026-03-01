import React, { useState, useEffect, useMemo, useCallback, useRef } from 'react';

/* ── Geo helpers ──────────────────────────────────────────────── */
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

/* ── Constants ────────────────────────────────────────────────── */
const W = 500, H = 650;

const REGION_CENTROIDS = {
  NORTH:   { lat: 25.05, lng: 121.45 },
  CENTRAL: { lat: 24.15, lng: 120.65 },
  SOUTH:   { lat: 22.75, lng: 120.35 },
  EAST:    { lat: 23.60, lng: 121.40 },
};

const BEACH_ZONES = {
  NORTH:   { lat: 25.15, lng: 121.10, label: '北部灘頭' },
  CENTRAL: { lat: 24.30, lng: 120.30, label: '中部灘頭' },
  SOUTH:   { lat: 22.50, lng: 120.20, label: '南部灘頭' },
};

/* ── Layer toggle ─────────────────────────────────────────────── */
function LayerBtn({ active, onClick, color, children }) {
  return (
    <button onClick={onClick} className={`px-2 py-1 text-xs rounded border transition-colors ${
      active ? 'border-emerald-500/60 text-emerald-400 bg-emerald-900/30'
             : 'border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-white'
    }`}>
      <span className="inline-block w-2 h-2 rounded-sm mr-1" style={{ background: active ? color : '#555' }} />
      {children}
    </button>
  );
}

/* ── Main component ───────────────────────────────────────────── */
export default function MonteCarloMap({ stats }) {
  const [gj, setGj] = useState(null);
  const [hovUnit, setHovUnit] = useState(null);
  const svgRef = useRef(null);

  // Layers
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [showBeach, setShowBeach] = useState(true);
  const [showShadows, setShowShadows] = useState(true);

  // Zoom / Pan state
  const [vb, setVb] = useState({ x: 0, y: 0, w: W, h: H });
  const [isPanning, setIsPanning] = useState(false);
  const panStart = useRef({ x: 0, y: 0, vx: 0, vy: 0 });

  useEffect(() => {
    fetch('/api/geojson/taiwan').then(r => r.ok ? r.json() : null).then(d => d && setGj(d)).catch(() => {});
  }, []);

  const bounds = useMemo(() => gj ? getBounds(gj) : null, [gj]);

  // ── Zoom with scroll wheel ──────────────────
  const onWheel = useCallback(e => {
    e.preventDefault();
    const svg = svgRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    const mx = e.clientX - rc.left, my = e.clientY - rc.top;
    const px = vb.x + (mx / rc.width) * vb.w;
    const py = vb.y + (my / rc.height) * vb.h;
    const f = e.deltaY > 0 ? 1.15 : 0.87;
    const nw = Math.max(60, Math.min(W * 3, vb.w * f));
    const nh = Math.max(78, Math.min(H * 3, vb.h * f));
    setVb({ x: px - (mx / rc.width) * nw, y: py - (my / rc.height) * nh, w: nw, h: nh });
  }, [vb]);

  // ── Pan with mouse drag ─────────────────────
  const onMouseDown = useCallback(e => {
    if (e.button !== 0) return;
    setIsPanning(true);
    panStart.current = { x: e.clientX, y: e.clientY, vx: vb.x, vy: vb.y };
  }, [vb]);

  const onMouseMove = useCallback(e => {
    if (!isPanning) return;
    const svg = svgRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    const dx = (e.clientX - panStart.current.x) / rc.width * vb.w;
    const dy = (e.clientY - panStart.current.y) / rc.height * vb.h;
    setVb(v => ({ ...v, x: panStart.current.vx - dx, y: panStart.current.vy - dy }));
  }, [isPanning, vb.w, vb.h]);

  const onMouseUp = useCallback(() => setIsPanning(false), []);

  // Zoom buttons
  const zoomIn = () => setVb(v => {
    const cx = v.x + v.w / 2, cy = v.y + v.h / 2;
    const nw = v.w * 0.7, nh = v.h * 0.7;
    return { x: cx - nw / 2, y: cy - nh / 2, w: nw, h: nh };
  });
  const zoomOut = () => setVb(v => {
    const cx = v.x + v.w / 2, cy = v.y + v.h / 2;
    const nw = Math.min(W * 3, v.w * 1.4), nh = Math.min(H * 3, v.h * 1.4);
    return { x: cx - nw / 2, y: cy - nh / 2, w: nw, h: nh };
  });
  const resetZoom = () => setVb({ x: 0, y: 0, w: W, h: H });

  if (!gj || !bounds || !stats) return null;
  const { region_heatmap, beach_threat, unit_shadows } = stats;
  if (!region_heatmap || !beach_threat || !unit_shadows) return null;

  return (
    <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
      {/* Header */}
      <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
        <div className="text-sm font-bold">空間分析地圖</div>
        <div className="flex gap-2 flex-wrap">
          <LayerBtn active={showHeatmap} onClick={() => setShowHeatmap(!showHeatmap)} color="#f97316">交戰熱區</LayerBtn>
          <LayerBtn active={showBeach} onClick={() => setShowBeach(!showBeach)} color="#ef4444">登陸威脅</LayerBtn>
          <LayerBtn active={showShadows} onClick={() => setShowShadows(!showShadows)} color="#3b82f6">單位殘留</LayerBtn>
        </div>
      </div>

      {/* Map container - tall */}
      <div className="relative" style={{ height: '70vh', minHeight: 500 }}>
        {/* Zoom controls */}
        <div className="absolute top-2 left-2 z-10 flex flex-col gap-1">
          <button onClick={zoomIn} className="w-7 h-7 bg-[var(--color-bg)] border border-[var(--color-border)] rounded text-sm hover:text-white">+</button>
          <button onClick={zoomOut} className="w-7 h-7 bg-[var(--color-bg)] border border-[var(--color-border)] rounded text-sm hover:text-white">−</button>
          <button onClick={resetZoom} className="w-7 h-7 bg-[var(--color-bg)] border border-[var(--color-border)] rounded text-xs hover:text-white">⟲</button>
        </div>

        <svg
          ref={svgRef}
          viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
          width="100%" height="100%"
          className="rounded overflow-hidden bg-[#0a1628]"
          style={{ cursor: isPanning ? 'grabbing' : 'grab' }}
          onWheel={onWheel}
          onMouseDown={onMouseDown}
          onMouseMove={onMouseMove}
          onMouseUp={onMouseUp}
          onMouseLeave={onMouseUp}
        >
          <defs>
            <radialGradient id="mcHeatGlow">
              <stop offset="0%" stopColor="#f97316" stopOpacity="0.7" />
              <stop offset="100%" stopColor="#f97316" stopOpacity="0" />
            </radialGradient>
            <radialGradient id="mcBeachGlow">
              <stop offset="0%" stopColor="#ef4444" stopOpacity="0.7" />
              <stop offset="100%" stopColor="#ef4444" stopOpacity="0" />
            </radialGradient>
          </defs>

          {/* Base map polygons */}
          {gj.features.map((f, i) => (
            <path key={i} d={toPath(f.geometry, bounds, W, H)}
                  fill="#1a2744" stroke="#2d4a6f" strokeWidth="0.5" />
          ))}

          {/* Layer 1: Region combat heatmap */}
          {showHeatmap && Object.entries(region_heatmap).map(([region, data]) => {
            const c = REGION_CENTROIDS[region];
            if (!c) return null;
            const [x, y] = proj(c.lng, c.lat, bounds, W, H);
            const r = 30 + data.intensity * 70;
            return (
              <g key={`heat-${region}`}>
                <circle cx={x} cy={y} r={r}
                        fill="url(#mcHeatGlow)" opacity={0.3 + data.intensity * 0.5} />
                <text x={x} y={y - 3} fill="#f97316" fontSize="11" fontWeight="bold"
                      textAnchor="middle" opacity="0.95">
                  {data.avg_combats}
                </text>
                <text x={x} y={y + 9} fill="#fdba74" fontSize="7"
                      textAnchor="middle" opacity="0.7">
                  次交戰/場
                </text>
              </g>
            );
          })}

          {/* Layer 2: Beach threat zones */}
          {showBeach && Object.entries(BEACH_ZONES).map(([region, pos]) => {
            const threat = beach_threat[region];
            if (!threat) return null;
            const [x, y] = proj(pos.lng, pos.lat, bounds, W, H);
            const rate = threat.breach_rate / 100;
            if (rate === 0) return (
              <g key={`beach-${region}`}>
                <circle cx={x} cy={y} r={16} fill="none" stroke="#22c55e" strokeWidth="1.5" strokeDasharray="3,2" opacity="0.6" />
                <text x={x} y={y + 1} fill="#22c55e" fontSize="8" textAnchor="middle" dominantBaseline="middle" fontWeight="bold">安全</text>
                <text x={x} y={y + 12} fill="#4ade80" fontSize="6" textAnchor="middle">{pos.label}</text>
              </g>
            );
            return (
              <g key={`beach-${region}`}>
                <circle cx={x} cy={y} r={14 + rate * 30} fill="url(#mcBeachGlow)" opacity={rate * 0.8} />
                <circle cx={x} cy={y} r={16} fill={`rgba(239,68,68,${rate * 0.4})`}
                        stroke="#ef4444" strokeWidth="1.5" opacity="0.9" />
                <text x={x} y={y - 1} fill="#fff" fontSize="10" fontWeight="bold"
                      textAnchor="middle" dominantBaseline="middle">
                  {threat.breach_rate}%
                </text>
                <text x={x} y={y + 12} fill="#fca5a5" fontSize="6" textAnchor="middle">{pos.label}</text>
              </g>
            );
          })}

          {/* Layer 3: Unit survival shadows */}
          {showShadows && unit_shadows.map((u, i) => {
            if (!u.lat || !u.lon) return null;
            const [x, y] = proj(u.lon, u.lat, bounds, W, H);
            const isROC = u.side === 'ROC';
            const baseColor = isROC ? '#3b82f6' : '#ef4444';
            const opacity = 0.2 + u.avg_strength * 0.7;
            const r = 5 + u.avg_strength * 5;
            const isHov = hovUnit === u.name;

            return (
              <g key={`sh-${i}`}
                 onMouseEnter={() => setHovUnit(u.name)}
                 onMouseLeave={() => setHovUnit(null)}
                 style={{ cursor: 'pointer' }}>
                {/* Outer glow */}
                <circle cx={x} cy={y} r={r + 4} fill={baseColor} opacity={opacity * 0.12} />
                {/* Main dot */}
                <circle cx={x} cy={y} r={r} fill={baseColor} opacity={opacity}
                        stroke={isHov ? '#fff' : baseColor} strokeWidth={isHov ? 1.5 : 0.5} />
                {/* Strength % label */}
                <text x={x} y={y + 0.5} fill="#fff" fontSize="5.5" textAnchor="middle"
                      dominantBaseline="middle" fontWeight="bold" opacity={opacity}>
                  {Math.round(u.avg_strength * 100)}
                </text>

                {/* Hover tooltip */}
                {isHov && (
                  <g>
                    <rect x={x + 14} y={y - 30} width={110} height={48}
                          fill="rgba(0,0,0,0.92)" stroke={baseColor} strokeWidth="0.7" rx="3" />
                    <text x={x + 19} y={y - 17} fill="#fff" fontSize="7" fontWeight="bold">
                      {u.name}
                    </text>
                    <text x={x + 19} y={y - 7} fill="#94a3b8" fontSize="6">
                      平均戰力: {Math.round(u.avg_strength * 100)}%
                    </text>
                    <text x={x + 19} y={y + 3} fill="#94a3b8" fontSize="6">
                      存活率: {u.survival_rate}%
                    </text>
                    <text x={x + 19} y={y + 13} fill="#64748b" fontSize="5.5">
                      兵種: {u.unit_type}
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Title */}
          <text x={W / 2} y={18} fill="#94a3b8" fontSize="9" textAnchor="middle">
            蒙地卡羅空間分析 · {stats.total_runs} 次模擬
          </text>
        </svg>
      </div>

      {/* Legend */}
      <div className="grid grid-cols-3 gap-3 mt-3 text-xs">
        <div className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full" style={{ background: '#f97316', opacity: 0.7 }} />
          <span className="text-[var(--color-text-muted)]">橙色光暈 = 交戰頻率（次/場）</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full" style={{ background: '#ef4444', opacity: 0.7 }} />
          <span className="text-[var(--color-text-muted)]">紅色圈 = 灘頭突破率 %</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full" style={{ background: '#3b82f6' }} />
          <span className="w-2 h-2 rounded-full" style={{ background: '#ef4444' }} />
          <span className="text-[var(--color-text-muted)]">圓點透明度 = 平均戰力，hover 看詳細</span>
        </div>
      </div>
    </div>
  );
}
