/**
 * NodeMap.jsx — 地面戰節點地圖
 * 把 terrain_config 的節點畫在台灣輪廓上，顯示控制狀態
 */
import { useState, useRef, useEffect } from 'react'

// 投影參數（台灣本島）
const BBOX = [119.0, 21.5, 122.5, 25.5]
const W = 480
const H = 540

function proj(lng, lat) {
  const x = ((lng - BBOX[0]) / (BBOX[2] - BBOX[0])) * W
  const y = ((BBOX[3] - lat) / (BBOX[3] - BBOX[1])) * H
  return [x, y]
}

// 節點控制顏色
const CTRL_COLOR = {
  ATTACKER:  { fill: '#ef4444', stroke: '#fca5a5' },
  DEFENDER:  { fill: '#3b82f6', stroke: '#93c5fd' },
  CONTESTED: { fill: '#f59e0b', stroke: '#fcd34d' },
}

// 節點類型圖示
const TYPE_ICON = {
  URBAN:     '🏙',
  PORT_CITY: '⚓',
  PLAIN:     '🌾',
  HIGHLAND:  '⛰',
  BEACH:     '🏖',
}

// 節點大小（按重要性）
const NODE_R = {
  URBAN:     10,
  PORT_CITY: 10,
  PLAIN:      7,
  HIGHLAND:   7,
  BEACH:      6,
}

export default function NodeMap({ nodes = [], keyEvents = [], result = null }) {
  const [tooltip, setTooltip] = useState(null)
  const [viewBox, setViewBox] = useState(`0 0 ${W} ${H}`)
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const panRef = useRef(null)
  const svgRef = useRef(null)

  // 滾輪縮放
  useEffect(() => {
    const el = svgRef.current
    if (!el) return
    const handler = (e) => {
      e.preventDefault()
      const delta = e.deltaY > 0 ? -0.15 : 0.15
      setZoom(z => Math.max(0.5, Math.min(4, z + delta)))
    }
    el.addEventListener('wheel', handler, { passive: false })
    return () => el.removeEventListener('wheel', handler)
  }, [])

  // 計算 viewBox
  useEffect(() => {
    const vw = W / zoom
    const vh = H / zoom
    const cx = W / 2 - pan.x / zoom
    const cy = H / 2 - pan.y / zoom
    setViewBox(`${cx - vw/2} ${cy - vh/2} ${vw} ${vh}`)
  }, [zoom, pan])

  // 拖移
  const onMouseDown = (e) => {
    if (e.button !== 0) return
    panRef.current = { startX: e.clientX - pan.x, startY: e.clientY - pan.y }
  }
  const onMouseMove = (e) => {
    if (!panRef.current) return
    setPan({ x: e.clientX - panRef.current.startX, y: e.clientY - panRef.current.startY })
  }
  const onMouseUp = () => { panRef.current = null }

  // 建立連線（從 adjacency 推導）
  const edges = []
  const edgeSet = new Set()
  nodes.forEach(n => {
    ;(n.neighbors || []).forEach(nb => {
      const key = [n.id, nb].sort().join('--')
      if (!edgeSet.has(key)) {
        edgeSet.add(key)
        const target = nodes.find(x => x.id === nb)
        if (target) edges.push({ from: n, to: target })
      }
    })
  })

  return (
    <div className="relative bg-slate-900 rounded-xl border border-slate-700 overflow-hidden select-none">
      {/* 控制列 */}
      <div className="absolute top-2 left-2 z-10 flex gap-1">
        <button onClick={() => setZoom(z => Math.min(4, z + 0.3))}
          className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-300 hover:bg-slate-700">＋</button>
        <button onClick={() => setZoom(z => Math.max(0.5, z - 0.3))}
          className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-300 hover:bg-slate-700">－</button>
        <button onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }) }}
          className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-300 hover:bg-slate-700">↺</button>
      </div>

      {/* 圖例 */}
      <div className="absolute bottom-2 left-2 z-10 flex gap-2 text-xs">
        {Object.entries(CTRL_COLOR).map(([k, v]) => (
          <div key={k} className="flex items-center gap-1">
            <div className="w-2.5 h-2.5 rounded-full" style={{ background: v.fill }} />
            <span className="text-slate-400">{{ ATTACKER:'攻', DEFENDER:'守', CONTESTED:'激戰' }[k]}</span>
          </div>
        ))}
      </div>

      <svg ref={svgRef} width="100%" viewBox={viewBox}
        style={{ cursor: panRef.current ? 'grabbing' : 'grab', minHeight: 400 }}
        onMouseDown={onMouseDown} onMouseMove={onMouseMove}
        onMouseUp={onMouseUp} onMouseLeave={onMouseUp}>

        {/* 邊（連線） */}
        <g opacity={0.3}>
          {edges.map(({ from, to }, i) => {
            const [x1, y1] = proj(from.lng, from.lat)
            const [x2, y2] = proj(to.lng, to.lat)
            return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2}
              stroke="#475569" strokeWidth={1} />
          })}
        </g>

        {/* 節點 */}
        {nodes.map(n => {
          const [cx, cy] = proj(n.lng, n.lat)
          const color = CTRL_COLOR[n.controller] || CTRL_COLOR.DEFENDER
          const r = NODE_R[n.type] || 7
          return (
            <g key={n.id}
              onMouseEnter={(e) => {
                const rect = svgRef.current?.getBoundingClientRect()
                setTooltip({
                  x: e.clientX - (rect?.left || 0) + 12,
                  y: e.clientY - (rect?.top || 0) - 10,
                  node: n,
                })
              }}
              onMouseLeave={() => setTooltip(null)}
              style={{ cursor: 'pointer' }}>
              {/* 外環（補給狀態） */}
              {n.attacker_strength > 0 && !n.attacker_supplied && (
                <circle cx={cx} cy={cy} r={r + 4}
                  fill="none" stroke="#f59e0b" strokeWidth={1.5}
                  strokeDasharray="3,2" opacity={0.8} />
              )}
              {/* 主體 */}
              <circle cx={cx} cy={cy} r={r}
                fill={color.fill} stroke={color.stroke} strokeWidth={1.5}
                opacity={n.controller === 'DEFENDER' && n.type === 'PLAIN' ? 0.6 : 0.9} />
              {/* 機場標記 */}
              {n.has_airport && (
                <text x={cx} y={cy - r - 2} textAnchor="middle"
                  fontSize={7} fill="#fbbf24">✈</text>
              )}
              {/* 港口標記 */}
              {n.is_port && n.type === 'PORT_CITY' && (
                <text x={cx} y={cy + r + 8} textAnchor="middle"
                  fontSize={7} fill="#60a5fa">⚓</text>
              )}
              {/* 兵力數字（>10 才顯示） */}
              {n.attacker_strength > 10 && (
                <text x={cx} y={cy + 3} textAnchor="middle"
                  fontSize={6} fill="white" fontWeight="bold">
                  {Math.round(n.attacker_strength)}
                </text>
              )}
            </g>
          )
        })}
      </svg>

      {/* Tooltip */}
      {tooltip && (
        <div className="absolute z-30 bg-slate-900/95 border border-slate-600 rounded-lg px-3 py-2 text-xs shadow-lg pointer-events-none"
          style={{ left: tooltip.x, top: tooltip.y, minWidth: 150 }}>
          <div className="font-semibold text-slate-100">{TYPE_ICON[tooltip.node.type]} {tooltip.node.name}</div>
          <div className="text-slate-400 mt-0.5">
            控制：<span className={{ ATTACKER:'text-red-400', DEFENDER:'text-blue-400', CONTESTED:'text-yellow-400' }[tooltip.node.controller]}>
              {{ ATTACKER:'攻方', DEFENDER:'守方', CONTESTED:'激戰中' }[tooltip.node.controller]}
            </span>
          </div>
          {tooltip.node.attacker_strength > 0 && (
            <div className="text-red-300">攻方兵力：{tooltip.node.attacker_strength.toFixed(0)}</div>
          )}
          {tooltip.node.defender_strength > 0 && (
            <div className="text-blue-300">守方兵力：{tooltip.node.defender_strength.toFixed(0)}</div>
          )}
          {tooltip.node.has_airport && <div className="text-yellow-300">✈ 機場</div>}
          {tooltip.node.is_port && <div className="text-sky-300">⚓ 港口</div>}
          {!tooltip.node.attacker_supplied && tooltip.node.attacker_strength > 0 && (
            <div className="text-orange-400">⚠ 補給線切斷</div>
          )}
        </div>
      )}
    </div>
  )
}
