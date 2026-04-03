/**
 * DSGeoMap — 沙漠風暴 GeoJSON SVG 地圖
 * 支援：縮放（滾輪）、拖曳平移、圖層切換
 */
import React, { useState, useRef, useCallback, useEffect } from 'react';

// ── 地圖尺寸與座標框 ──────────────────────────────────────────────────────────
const W = 700, H = 480;
const PAD = 28;
const BBOX = [33.5, 22.0, 51.5, 38.0]; // [minLng, minLat, maxLng, maxLat]

function proj(lng, lat) {
  return [
    PAD + ((lng - BBOX[0]) / (BBOX[2] - BBOX[0])) * (W - 2 * PAD),
    PAD + ((BBOX[3] - lat) / (BBOX[3] - BBOX[1])) * (H - 2 * PAD),
  ];
}

function ringToPath(ring) {
  return ring.map(([lng, lat], i) => {
    const [x, y] = proj(lng, lat);
    return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ') + ' Z';
}

// ── GeoJSON 國家多邊形（精簡版） ─────────────────────────────────────────────
const GEO_DATA = {
  ISRAEL:       { fill:'#374151', stroke:'#6b7280', label:'以色列', lp:[35.0,31.5],  rings:[[[35.719918,32.709192],[35.545665,32.393992],[35.18393,32.532511],[34.974641,31.866582],[35.225892,31.754341],[34.970507,31.616778],[34.927408,31.353435],[35.397561,31.489086],[35.420918,31.100066],[34.922603,29.501326],[34.823243,29.761081],[34.26544,31.21936],[34.556372,31.548824],[34.752587,32.072926],[34.955417,32.827376],[35.098457,33.080539],[35.460709,33.08904],[35.552797,33.264275],[35.821101,33.277426],[35.836397,32.868123],[35.700798,32.716014],[35.719918,32.709192]]] },
  JORDAN:       { fill:'#374151', stroke:'#6b7280', label:'約旦',   lp:[36.8,31.0],  rings:[[[35.545665,32.393992],[35.719918,32.709192],[36.834062,32.312938],[38.792341,33.378686],[39.195468,32.161009],[39.004886,32.010217],[37.002166,31.508413],[37.998849,30.5085],[37.66812,30.338665],[37.503582,30.003776],[36.740528,29.865283],[36.501214,29.505254],[36.068941,29.197495],[34.956037,29.356555],[35.420918,31.100066],[35.397561,31.489086],[35.545252,31.782505],[35.545665,32.393992]]] },
  SYRIA:        { fill:'#374151', stroke:'#6b7280', label:'敘利亞', lp:[38.5,35.2],  rings:[[[35.719918,32.709192],[35.836397,32.868123],[35.821101,33.277426],[36.06646,33.824912],[36.61175,34.201789],[36.448194,34.593935],[35.998403,34.644914],[35.905023,35.410009],[36.149763,35.821535],[36.41755,36.040617],[36.685389,36.259699],[36.739494,36.81752],[37.066761,36.623036],[38.167727,36.90121],[38.699891,36.712927],[39.52258,36.716054],[40.673259,37.091276],[41.212089,37.074352],[42.349591,37.229873],[41.837064,36.605854],[41.289707,36.358815],[41.383965,35.628317],[41.006159,34.419372],[38.792341,33.378686],[36.834062,32.312938],[35.719918,32.709192]]] },
  IRAN:         { fill:'#1a2535', stroke:'#4b5563', label:'伊朗',   lp:[54.0,32.5],  rings:[[[48.567971,29.926778],[48.014568,30.452457],[48.004698,30.985137],[47.685286,30.984853],[47.849204,31.709176],[47.334661,32.469155],[46.109362,33.017287],[45.416691,33.967798],[45.64846,34.748138],[46.151788,35.093259],[46.07634,35.677383],[45.420618,35.977546],[44.772677,37.170437],[44.421403,38.281281],[44.79399,39.713003],[45.457722,38.874139],[46.50572,38.770605],[47.685079,39.508364],[48.010744,38.794015],[48.634375,38.270378],[49.199612,37.582874],[50.147771,37.374567],[50.842354,36.872814],[52.264025,36.700422],[53.82579,36.965031],[54.800304,37.392421],[55.511578,37.964117],[56.619366,38.121394],[57.330434,38.029229],[58.436154,37.522309],[59.234762,37.412988],[60.377638,36.527383],[61.123071,36.491597],[61.210817,35.650072],[60.803193,34.404102],[60.52843,33.676446],[60.9637,33.528832],[60.536078,32.981269],[60.863655,32.18292],[60.941945,31.548075],[61.699314,31.379506],[61.781222,30.73585],[60.874248,29.829239],[61.369309,29.303276],[61.771868,28.699334],[62.72783,28.259645],[62.755426,27.378923],[63.233898,27.217047],[63.316632,26.756532],[61.874187,26.239975],[61.497363,25.078237],[59.616134,25.380157],[58.525761,25.609962],[57.397251,25.739902],[56.970766,26.966106],[56.492139,27.143305],[55.72371,26.964633],[54.71509,26.480658],[53.493097,26.812369],[52.483598,27.580849],[51.520763,27.86569],[50.852948,28.814521],[50.115009,30.147773],[49.57685,29.985715],[48.941333,30.31709],[48.567971,29.926778]]] },
  IRAQ:         { fill:'#450a0a', stroke:'#dc2626', label:'伊拉克', lp:[44.5,33.5],  rings:[[[39.195468,32.161009],[38.792341,33.378686],[41.006159,34.419372],[41.383965,35.628317],[41.289707,36.358815],[41.837064,36.605854],[42.349591,37.229873],[42.779126,37.385264],[43.942259,37.256228],[44.293452,37.001514],[44.772677,37.170437],[45.420618,35.977546],[46.07634,35.677383],[46.151788,35.093259],[45.64846,34.748138],[45.416691,33.967798],[46.109362,33.017287],[47.334661,32.469155],[47.849204,31.709176],[47.685286,30.984853],[48.004698,30.985137],[48.014568,30.452457],[48.567971,29.926778],[47.974519,29.975819],[47.302622,30.05907],[46.568713,29.099025],[44.709499,29.178891],[41.889981,31.190009],[40.399994,31.889992],[39.195468,32.161009]]] },
  KUWAIT:       { fill:'#451a03', stroke:'#f97316', label:'科威特', lp:[47.6,29.5],  rings:[[[47.974519,29.975819],[48.183189,29.534477],[48.093943,29.306299],[48.416094,28.552004],[47.708851,28.526063],[47.459822,29.002519],[46.568713,29.099025],[47.302622,30.05907],[47.974519,29.975819]]] },
  SAUDI_ARABIA: { fill:'#172554', stroke:'#3b82f6', label:'沙烏地', lp:[44.5,25.5],  rings:[[[34.956037,29.356555],[36.068941,29.197495],[36.501214,29.505254],[36.740528,29.865283],[37.503582,30.003776],[37.66812,30.338665],[37.998849,30.5085],[37.002166,31.508413],[39.004886,32.010217],[39.195468,32.161009],[40.399994,31.889992],[41.889981,31.190009],[44.709499,29.178891],[46.568713,29.099025],[47.459822,29.002519],[47.708851,28.526063],[48.416094,28.552004],[48.807595,27.689628],[49.299554,27.461218],[49.470914,27.109999],[50.152422,26.689663],[50.212935,26.277027],[50.113303,25.943972],[50.239859,25.60805],[50.527387,25.327808],[50.660557,24.999896],[50.810108,24.754743],[51.112415,24.556331],[51.389608,24.627386],[51.579519,24.245497],[51.617708,24.014219],[52.000733,23.001154],[55.006803,22.496948],[55.208341,22.70833],[55.666659,22.000001],[54.999982,19.999994],[52.00001,19.000003],[49.116672,18.616668],[48.183344,18.166669],[47.466695,17.116682],[47.000005,16.949999],[46.749994,17.283338],[46.366659,17.233315],[45.399999,17.333335],[45.216651,17.433329],[44.062613,17.410359],[43.791519,17.319977],[43.380794,17.579987],[43.115798,17.08844],[43.218375,16.66689],[42.779332,16.347891],[42.649573,16.774635],[42.347989,17.075806],[42.270888,17.474722],[41.754382,17.833046],[41.221391,18.6716],[40.939341,19.486485],[40.247652,20.174635],[39.801685,20.338862],[39.139399,21.291905],[39.023696,21.986875],[39.066329,22.579656],[38.492772,23.688451],[38.02386,24.078686],[37.483635,24.285495],[37.154818,24.858483],[37.209491,25.084542],[36.931627,25.602959],[36.639604,25.826228],[36.249137,26.570136],[35.640182,27.37652],[35.130187,28.063352],[34.632336,28.058546],[34.787779,28.607427],[34.83222,28.957483],[34.956037,29.356555]]] },
};

// ── SVG 圖示（台海風格） ──────────────────────────────────────────────────────
function TankIcon({ s = 13 }) {
  return <g>
    <rect x={-s*.6} y={-s*.32} width={s*1.2} height={s*.64} rx={s*.12} />
    <rect x={-s*.32} y={-s*.52} width={s*.64} height={s*.22} rx={s*.06} />
    <rect x={-s*.06} y={-s*.68} width={s*.48} height={s*.18} rx={s*.04} />
    <rect x={-s*.68} y={-s*.12} width={s*.1} height={s*.26} rx={s*.03} />
    <rect x={s*.58} y={-s*.12} width={s*.1} height={s*.26} rx={s*.03} />
  </g>;
}
function JetIcon({ s = 13 }) {
  return <g>
    <path d={`M${s*.65},0 L${-s*.5},${-s*.22} L${-s*.3},0 L${-s*.5},${s*.22} Z`} />
    <path d={`M${-s*.05},${-s*.13} L${-s*.58},${-s*.48} L${-s*.58},${-s*.2} Z`} />
    <path d={`M${-s*.05},${s*.13} L${-s*.58},${s*.48} L${-s*.58},${s*.2} Z`} />
  </g>;
}
function ShipIcon({ s = 13 }) {
  return <g>
    <path d={`M${-s*.68},${s*.15} L${s*.68},${s*.15} L${s*.52},${s*.42} L${-s*.52},${s*.42} Z`} />
    <rect x={-s*.08} y={-s*.42} width={s*.16} height={s*.57} rx={s*.04} />
    <path d={`M${-s*.38},${-s*.05} L${s*.38},${-s*.05} L${s*.22},${s*.15} L${-s*.22},${s*.15} Z`} />
  </g>;
}
function MissileIcon({ s = 13 }) {
  return <g transform="rotate(-45)">
    <path d={`M0,${-s*.75} L${s*.22},${s*.32} L0,${s*.2} L${-s*.22},${s*.32} Z`} />
    <path d={`M${-s*.38},${s*.1} L${-s*.22},${s*.42} L0,${s*.2} Z`} />
    <path d={`M${s*.38},${s*.1} L${s*.22},${s*.42} L0,${s*.2} Z`} />
  </g>;
}
function RadarIcon({ s = 13 }) {
  return <g>
    <rect x={-s*.08} y={-s*.08} width={s*.16} height={s*.62} />
    <ellipse cx={0} cy={-s*.18} rx={s*.48} ry={s*.3} fill="none" strokeWidth={s*.12} />
    <line x1={0} y1={-s*.18} x2={0} y2={-s*.48} strokeWidth={s*.1} />
  </g>;
}
function InfantryIcon({ s = 13 }) {
  return <g>
    <circle cx={0} cy={-s*.48} r={s*.2} />
    <line x1={0} y1={-s*.28} x2={0} y2={s*.16} strokeWidth={s*.15} />
    <line x1={-s*.36} y1={-s*.06} x2={s*.36} y2={-s*.06} strokeWidth={s*.12} />
    <line x1={0} y1={s*.16} x2={-s*.3} y2={s*.52} strokeWidth={s*.12} />
    <line x1={0} y1={s*.16} x2={s*.3} y2={s*.52} strokeWidth={s*.12} />
  </g>;
}

const ICONS = { ARMOR: TankIcon, AIR: JetIcon, NAVAL: ShipIcon, MISSILE: MissileIcon, AIR_DEFENSE: RadarIcon, INFANTRY: InfantryIcon };

// ── 圖層按鈕 ─────────────────────────────────────────────────────────────────
function LayerBtn({ icon, label, active, onClick }) {
  return (
    <button onClick={onClick} title={label}
      className={`w-8 h-8 rounded flex items-center justify-center text-sm transition-all border ${
        active
          ? 'bg-emerald-900/60 border-emerald-500/60 text-emerald-400'
          : 'bg-slate-900/80 border-slate-700 text-slate-500 hover:text-slate-300 hover:border-slate-500'
      }`}
    >{icon}</button>
  );
}

// ── 部隊資料 ──────────────────────────────────────────────────────────────────
const COALITION_UNITS = [
  { id:'US_VII_CORPS',   name:'第7軍裝甲部隊',   type:'ARMOR',      lng:46.2, lat:28.6, note:'M1A1 ×2000，左勾拳主力' },
  { id:'US_XVIII_CORPS', name:'第18空降軍',       type:'INFANTRY',   lng:44.5, lat:28.3, note:'最外翼西側，101師空降' },
  { id:'US_MARINES',     name:'海軍陸戰隊',       type:'INFANTRY',   lng:48.1, lat:28.1, note:'正面佯攻科威特城' },
  { id:'UK_1ST_ARMOR',  name:'英第1裝甲師',      type:'ARMOR',      lng:46.8, lat:28.8, note:'Challenger ×200' },
  { id:'US_GULF_FLEET', name:'波斯灣艦隊',       type:'NAVAL',      lng:50.5, lat:26.8, note:'戰斧飛彈來源' },
  { id:'US_USAF_SAUDI', name:'USAF 達蘭',        type:'AIR',        lng:50.2, lat:26.3, note:'F-15/F-16/A-10' },
  { id:'US_F117',       name:'F-117 隱形中隊',   type:'AIR',        lng:49.6, lat:25.8, note:'首波穿透巴格達防空' },
];

const IRAQ_UNITS = [
  { id:'IQ_RGFC',       name:'共和國衛隊',        type:'ARMOR',      lng:47.4, lat:29.9, note:'T-72精銳' },
  { id:'IQ_KUWAIT_OCC', name:'科威特占領軍',      type:'INFANTRY',   lng:48.0, lat:29.4, note:'士氣低落' },
  { id:'IQ_BASRA_DEF',  name:'巴士拉防衛',        type:'INFANTRY',   lng:47.7, lat:30.6, note:'後備支援' },
  { id:'IQ_AD_NET',     name:'防空 SA-2/3/6',    type:'AIR_DEFENSE',lng:44.4, lat:33.3, note:'攔截率5%' },
  { id:'IQ_SCUD',       name:'Scud 西部陣地',     type:'MISSILE',    lng:41.5, lat:33.5, note:'威脅以色列' },
];

const NEUTRAL_UNITS = [
  { id:'IL_PRESSURE',   name:'以色列（政治壓力）', type:'MISSILE',   lng:35.0, lat:31.5, note:'Scud壓力觸發介入風險' },
];

const FACILITIES = [
  { id:'IQ_BAGHDAD_C2', name:'巴格達指揮中心', lng:44.4, lat:33.35, priority:'T1' },
  { id:'IQ_SCUD_WEST',  name:'Scud發射陣地',   lng:42.0, lat:33.6,  priority:'T1' },
  { id:'IQ_LOGISTICS',  name:'巴士拉後勤樞紐', lng:47.8, lat:30.5,  priority:'T2' },
  { id:'IQ_RGFC_POS',   name:'共衛集結區',     lng:47.5, lat:29.8,  priority:'T2' },
];

const LEFT_HOOK = [[46.2,28.6],[44.8,29.5],[46.8,30.5],[47.5,30.2]];

// ── 主元件 ────────────────────────────────────────────────────────────────────
export default function DSGeoMap({ result = null, groundProgress = 0 }) {
  const svgRef  = useRef(null);
  const contRef = useRef(null);

  // Zoom/Pan state
  const [vb, setVb] = useState({ x: 0, y: 0, w: W, h: H });
  const [panning, setPanning] = useState(false);
  const panStart = useRef({ x: 0, y: 0, vx: 0, vy: 0 });

  // Layer toggles
  const [lyCountry,   setLyCountry]   = useState(true);
  const [lyFacility,  setLyFacility]  = useState(true);
  const [lyCoalition, setLyCoalition] = useState(true);
  const [lyIraq,      setLyIraq]      = useState(true);
  const [lyNeutral,   setLyNeutral]   = useState(true);
  const [lyLabels,    setLyLabels]    = useState(true);
  const [lyArrow,     setLyArrow]     = useState(true);

  // Tooltip
  const [tooltip, setTooltip] = useState(null);

  // ── Wheel Zoom ──
  const onWheel = useCallback(e => {
    e.preventDefault();
    const svg = svgRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    const mx = e.clientX - rc.left, my = e.clientY - rc.top;
    const px = vb.x + (mx / rc.width)  * vb.w;
    const py = vb.y + (my / rc.height) * vb.h;
    const f  = e.deltaY > 0 ? 1.15 : 0.87;
    const nw = Math.max(80, Math.min(W * 3, vb.w * f));
    const nh = Math.max(55, Math.min(H * 3, vb.h * f));
    setVb({ x: px - (mx / rc.width) * nw, y: py - (my / rc.height) * nh, w: nw, h: nh });
  }, [vb]);

  useEffect(() => {
    const svg = svgRef.current; if (!svg) return;
    svg.addEventListener('wheel', onWheel, { passive: false });
    return () => svg.removeEventListener('wheel', onWheel);
  }, [onWheel]);

  // ── Drag Pan ──
  const onMD = useCallback(e => {
    if (e.button !== 0) return;
    setPanning(true);
    panStart.current = { x: e.clientX, y: e.clientY, vx: vb.x, vy: vb.y };
  }, [vb]);

  const onMM = useCallback(e => {
    if (!panning) return;
    const svg = svgRef.current; if (!svg) return;
    const rc = svg.getBoundingClientRect();
    const dx = (e.clientX - panStart.current.x) / rc.width  * vb.w;
    const dy = (e.clientY - panStart.current.y) / rc.height * vb.h;
    setVb(v => ({ ...v, x: panStart.current.vx - dx, y: panStart.current.vy - dy }));
  }, [panning, vb.w, vb.h]);

  const onMU = useCallback(() => setPanning(false), []);

  // ── Zoom Buttons ──
  const zoomIn  = () => setVb(v => { const cx=v.x+v.w/2,cy=v.y+v.h/2,nw=v.w*.75,nh=v.h*.75; return {x:cx-nw/2,y:cy-nh/2,w:nw,h:nh}; });
  const zoomOut = () => setVb(v => { const cx=v.x+v.w/2,cy=v.y+v.h/2,nw=Math.min(W*3,v.w*1.33),nh=Math.min(H*3,v.h*1.33); return {x:cx-nw/2,y:cy-nh/2,w:nw,h:nh}; });
  const reset   = () => setVb({ x:0, y:0, w:W, h:H });

  // ── Tooltip helpers（HTML overlay，避免 SVG 內 tooltip 遮住滑鼠觸發 mouseLeave）──
  function showTip(e, name, side, note) {
    const rc = contRef.current?.getBoundingClientRect();
    if (!rc) return;
    // 貼近滑鼠右側，避免超出容器右緣
    let x = e.clientX - rc.left + 14;
    let y = e.clientY - rc.top - 12;
    if (x + 150 > rc.width)  x = e.clientX - rc.left - 160;
    if (y + 70  > rc.height) y = e.clientY - rc.top - 75;
    setTooltip({ x, y, name, side, note });
  }
  function hideTip() { setTooltip(null); }

  // 部隊透明度（根據模擬結果）
  function unitOp(id) {
    if (!result) return 1;
    const u = result.coalition_units?.[id] ?? result.iraq_units?.[id];
    return u ? 0.35 + 0.65 * (u.strength ?? 1) : 1;
  }

  // 左勾拳 path
  const hookD = LEFT_HOOK.map(([lng,lat],i) => {
    const [x,y] = proj(lng,lat);
    return `${i===0?'M':'L'}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');

  // 左勾拳箭頭角度
  const [lx1,ly1] = proj(...LEFT_HOOK[LEFT_HOOK.length-2]);
  const [lx2,ly2] = proj(...LEFT_HOOK[LEFT_HOOK.length-1]);
  const hookAngle = Math.atan2(ly2-ly1, lx2-lx1) * 180 / Math.PI;

  return (
    <div ref={contRef} className="relative w-full select-none">

      {/* ── 右側控制列 ── */}
      <div className="absolute top-2 right-2 z-20 flex flex-col gap-1">
        {/* 圖層 */}
        <LayerBtn icon="🗺" label="國界" active={lyCountry}   onClick={() => setLyCountry(v=>!v)} />
        <LayerBtn icon="🎯" label="設施" active={lyFacility}  onClick={() => setLyFacility(v=>!v)} />
        <LayerBtn icon="🟦" label="聯軍" active={lyCoalition} onClick={() => setLyCoalition(v=>!v)} />
        <LayerBtn icon="🟥" label="伊拉克" active={lyIraq}   onClick={() => setLyIraq(v=>!v)} />
        <LayerBtn icon="⚪" label="中立" active={lyNeutral}   onClick={() => setLyNeutral(v=>!v)} />
        <LayerBtn icon="🏷" label="標籤" active={lyLabels}    onClick={() => setLyLabels(v=>!v)} />
        <LayerBtn icon="↗" label="左勾拳" active={lyArrow}   onClick={() => setLyArrow(v=>!v)} />
        <div className="h-px bg-slate-700 my-0.5" />
        {/* 縮放 */}
        <button onClick={zoomIn}  className="w-8 h-8 bg-slate-900/80 border border-slate-700 rounded text-sm text-emerald-400 hover:bg-slate-800 font-bold">+</button>
        <button onClick={zoomOut} className="w-8 h-8 bg-slate-900/80 border border-slate-700 rounded text-sm text-emerald-400 hover:bg-slate-800 font-bold">−</button>
        <button onClick={reset}   className="w-8 h-8 bg-slate-900/80 border border-slate-700 rounded text-xs text-emerald-400 hover:bg-slate-800">⟲</button>
      </div>

      {/* ── SVG ── */}
      <svg
        ref={svgRef}
        viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
        className="w-full border border-slate-700 rounded-lg"
        style={{ background:'#0c1824', maxHeight:480, cursor: panning ? 'grabbing' : 'grab' }}
        onMouseDown={onMD} onMouseMove={onMM} onMouseUp={onMU} onMouseLeave={onMU}
      >
        {/* 背景延伸（拖曳時不露白） */}
        <rect x={vb.x-200} y={vb.y-200} width={vb.w+400} height={vb.h+400} fill="#0c1824" />

        {/* 格線 */}
        {Array.from({length:20}).map((_,i) => (
          <React.Fragment key={i}>
            <line x1={0} y1={i*40} x2={W} y2={i*40} stroke="#0d2030" strokeWidth="0.4" strokeDasharray="2,10" />
            <line x1={i*40} y1={0} x2={i*40} y2={H} stroke="#0d2030" strokeWidth="0.4" strokeDasharray="2,10" />
          </React.Fragment>
        ))}

        {/* ── 國界層 ── */}
        {lyCountry && Object.entries(GEO_DATA).map(([key, geo]) => (
          <g key={key}>
            {geo.rings.map((ring,ri) => (
              <path key={ri} d={ringToPath(ring)}
                fill={geo.fill} fillOpacity={0.72}
                stroke={geo.stroke} strokeWidth={key==='IRAQ'||key==='KUWAIT'?1.3:0.6}
                strokeOpacity={0.8}
              />
            ))}
            {lyLabels && (() => {
              const [x,y] = proj(...geo.lp);
              return <text x={x} y={y} fill="#94a3b8" fontSize={key==='SAUDI_ARABIA'?9:7.5}
                textAnchor="middle" dominantBaseline="middle" fillOpacity={0.65}
                style={{pointerEvents:'none',userSelect:'none'}}>{geo.label}</text>;
            })()}
          </g>
        ))}

        {/* 科威特邊界虛線 */}
        {lyCountry && (() => {
          const pts = [[47.974519,29.975819],[48.183189,29.534477],[48.093943,29.306299],[48.416094,28.552004],[47.708851,28.526063]];
          const d = pts.map(([lng,lat],i) => { const[x,y]=proj(lng,lat); return `${i===0?'M':'L'}${x.toFixed(1)},${y.toFixed(1)}`; }).join(' ');
          return <path d={d} fill="none" stroke="#f97316" strokeWidth="1.4" strokeOpacity="0.45" strokeDasharray="4,3" />;
        })()}

        {/* 海域文字 */}
        {lyLabels && (() => { const[x,y]=proj(50.0,27.0); return <text x={x} y={y} fill="#1e4a6e" fontSize={9} textAnchor="middle" fontStyle="italic" style={{userSelect:'none'}}>波斯灣</text>; })()}

        {/* ── 設施層 ── */}
        {lyFacility && FACILITIES.map(fac => {
          const [x,y] = proj(fac.lng, fac.lat);
          const color = fac.priority==='T1' ? '#ef4444' : '#f97316';
          const facR  = result?.facilities?.[fac.id];
          const hp    = facR?.hp ?? 1;
          return (
            <g key={fac.id} transform={`translate(${x},${y})`}
              style={{cursor:'pointer'}}
              onMouseEnter={e => showTip(e, fac.name, `設施 ${fac.priority}`, `完整度 ${Math.round(hp*100)}%`)}
              onMouseLeave={hideTip}
            >
              <circle r={6} fill={color} fillOpacity={0.15} stroke={color} strokeWidth={1.3} />
              <circle r={3.5} fill={color} fillOpacity={Math.max(0.25, hp)} />
              {lyLabels && <text y={-9} textAnchor="middle" fill={color} fontSize={5.5}
                fillOpacity={0.85} style={{pointerEvents:'none',userSelect:'none'}}>{fac.name}</text>}
            </g>
          );
        })}

        {/* ── 左勾拳箭頭層 ── */}
        {lyArrow && (
          <g opacity={groundProgress>0?1:0.4}>
            <path d={hookD} fill="none" stroke="#fbbf24" strokeWidth={2}
              strokeDasharray={groundProgress>0?'0':'6,3'} strokeOpacity={0.75} />
            <g transform={`translate(${lx2},${ly2}) rotate(${hookAngle})`}>
              <path d="M0,0 L-9,-4.5 L-9,4.5 Z" fill="#fbbf24" fillOpacity={0.9} />
            </g>
            {lyLabels && (() => { const[mx,my]=proj(...LEFT_HOOK[1]); return <text x={mx-8} y={my-9} fill="#fbbf24" fontSize={7} fillOpacity={0.8} style={{userSelect:'none'}}>左勾拳</text>; })()}
          </g>
        )}

        {/* ── 聯軍部隊層 ── */}
        {lyCoalition && COALITION_UNITS.map(unit => {
          const [x,y] = proj(unit.lng, unit.lat);
          const Icon  = ICONS[unit.type] ?? InfantryIcon;
          const color = '#60a5fa';
          const bg    = '#1e3a5f';
          const op    = unitOp(unit.id);
          return (
            <g key={unit.id} transform={`translate(${x},${y})`} opacity={op}
              style={{cursor:'pointer'}}
              onMouseEnter={e => showTip(e, unit.name, '🟦 聯軍', unit.note)}
              onMouseLeave={hideTip}
            >
              <circle r={11} fill={bg} fillOpacity={0.9} stroke={color} strokeWidth={1.3} />
              <g fill={color} stroke="none"><Icon /></g>
            </g>
          );
        })}

        {/* ── 伊拉克部隊層 ── */}
        {lyIraq && IRAQ_UNITS.map(unit => {
          const [x,y] = proj(unit.lng, unit.lat);
          const Icon  = ICONS[unit.type] ?? InfantryIcon;
          const color = '#f87171';
          const bg    = '#450a0a';
          const op    = unitOp(unit.id);
          return (
            <g key={unit.id} transform={`translate(${x},${y})`} opacity={op}
              style={{cursor:'pointer'}}
              onMouseEnter={e => showTip(e, unit.name, '🟥 伊拉克', unit.note)}
              onMouseLeave={hideTip}
            >
              <circle r={11} fill={bg} fillOpacity={0.9} stroke={color} strokeWidth={1.3} />
              <g fill={color} stroke="none"><Icon /></g>
            </g>
          );
        })}

        {/* ── 中立層（以色列） ── */}
        {lyNeutral && NEUTRAL_UNITS.map(unit => {
          const [x,y] = proj(unit.lng, unit.lat);
          const Icon  = ICONS[unit.type] ?? MissileIcon;
          return (
            <g key={unit.id} transform={`translate(${x},${y})`} opacity={0.75}
              style={{cursor:'pointer'}}
              onMouseEnter={e => showTip(e, unit.name, '⚪ 中立', unit.note)}
              onMouseLeave={hideTip}
            >
              <circle r={11} fill="#1e293b" fillOpacity={0.9} stroke="#94a3b8" strokeWidth={1} />
              <g fill="#94a3b8" stroke="none"><Icon /></g>
            </g>
          );
        })}

        {/* 城市點 */}
        {lyLabels && [
          { name:'巴格達', lng:44.4, lat:33.33, color:'#fef08a' },
          { name:'科威特城', lng:47.98, lat:29.37, color:'#fb923c' },
          { name:'巴士拉', lng:47.78, lat:30.5,  color:'#fca5a5' },
        ].map(city => {
          const [x,y] = proj(city.lng, city.lat);
          return (
            <g key={city.name}>
              <circle cx={x} cy={y} r={3} fill={city.color} fillOpacity={0.9} />
              <text x={x+5} y={y+1} fill={city.color} fontSize={6.5} fillOpacity={0.8}
                style={{userSelect:'none',pointerEvents:'none'}}>{city.name}</text>
            </g>
          );
        })}

        {/* Tooltip 已移至 HTML overlay（SVG 外），這裡不渲染 */}

        {/* ── 圖例 ── */}
        <g transform={`translate(6,6)`}>
          <rect width={78} height={82} rx={3} fill="#0f172a" fillOpacity={0.85} stroke="#334155" strokeWidth={0.7} />
          <text x={6} y={13} fill="#94a3b8" fontSize={7} fontWeight="bold">圖例</text>
          {[
            { color:'#60a5fa', label:'聯軍部隊',   y:24 },
            { color:'#f87171', label:'伊拉克部隊', y:35 },
            { color:'#ef4444', label:'設施 T1',    y:46 },
            { color:'#f97316', label:'設施 T2',    y:57 },
            { color:'#fbbf24', label:'左勾拳路線', y:68 },
            { color:'#94a3b8', label:'中立',        y:79 },
          ].map(({ color, label, y }) => (
            <g key={label}>
              <circle cx={12} cy={y-4} r={3.5} fill={color} fillOpacity={0.8} />
              <text x={20} y={y} fill="#94a3b8" fontSize={6.5}>{label}</text>
            </g>
          ))}
        </g>
      </svg>

      {/* ── HTML Tooltip overlay（pointer-events:none 不會觸發 mouseLeave）── */}
      {tooltip && (
        <div
          className="absolute z-30 bg-slate-900/95 border border-slate-600 rounded-lg px-3 py-2 text-xs shadow-lg"
          style={{ left: tooltip.x, top: tooltip.y, pointerEvents: 'none', minWidth: 140, maxWidth: 180 }}
        >
          <div className="font-semibold text-slate-100 mb-0.5">{tooltip.name}</div>
          {tooltip.side && <div className="text-slate-400 text-[11px]">{tooltip.side}</div>}
          {tooltip.note && <div className="text-slate-500 text-[11px] mt-0.5 leading-tight">{tooltip.note}</div>}
        </div>
      )}

      {/* 縮放提示 */}
      <div className="absolute bottom-2 left-2 text-xs text-slate-700 pointer-events-none">
        滾輪縮放 · 拖曳平移
      </div>
    </div>
  );
}
