/**
 * GroundCombat.jsx — 地面戰推進模擬頁面
 * 功能：情景選擇、doctrine、參數調整、節點地圖、蒙地卡羅比較
 */
import { useState, useEffect } from 'react'
import axios from 'axios'
import NodeMap from '../components/GroundCombat/NodeMap'

const API = '/api/ground-combat'

const TABS = ['模擬', '蒙地卡羅', 'Doctrine比較']

const GRADE_COLOR = {
  A: 'text-green-400',
  B: 'text-emerald-400',
  C: 'text-yellow-400',
  D: 'text-orange-400',
  F: 'text-red-400',
}

const OUTCOME_LABEL = {
  ATTACKER_CAPITAL: '🏴 台北淪陷',
  ATTACKER_MAJOR:   '🚩 大部佔領',
  ATTACKER_PARTIAL: '⚔️ 局部佔領',
  DEFENDER_HOLDS:   '🛡️ 守方守住',
  DEFENDER_VICTORY: '🎖️ 攻方全滅',
}

const OUTCOME_COLOR = {
  ATTACKER_CAPITAL: 'bg-red-900/60 text-red-300 border-red-700',
  ATTACKER_MAJOR:   'bg-orange-900/60 text-orange-300 border-orange-700',
  ATTACKER_PARTIAL: 'bg-yellow-900/60 text-yellow-300 border-yellow-700',
  DEFENDER_HOLDS:   'bg-blue-900/60 text-blue-300 border-blue-700',
  DEFENDER_VICTORY: 'bg-emerald-900/60 text-emerald-300 border-emerald-700',
}

function StatCard({ label, value, sub, color = 'text-white' }) {
  return (
    <div className="bg-slate-800 border border-slate-700 rounded-lg p-3">
      <div className="text-slate-400 text-xs mb-1">{label}</div>
      <div className={`text-xl font-bold ${color}`}>{value}</div>
      {sub && <div className="text-slate-500 text-xs mt-0.5">{sub}</div>}
    </div>
  )
}

// 滑桿元件
function SliderRow({ label, value, onChange, min, max, step = 1, format = v => v }) {
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="text-slate-400 w-28 shrink-0">{label}</span>
      <input type="range" min={min} max={max} step={step} value={value}
        onChange={e => onChange(Number(e.target.value))}
        className="flex-1 accent-emerald-500" />
      <span className="text-slate-200 w-12 text-right">{format(value)}</span>
    </div>
  )
}

export default function GroundCombatPage() {
  const [activeTab, setActiveTab] = useState('模擬')
  const [scenarios, setScenarios] = useState([])
  const [doctrines, setDoctrines] = useState([])
  const [selectedId, setSelectedId] = useState('GC_NORTH_RUSH')
  const [overrides, setOverrides] = useState({})
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [adjacency, setAdjacency] = useState({})

  // MC
  const [mcLoading, setMcLoading] = useState(false)
  const [mcResult, setMcResult] = useState(null)
  const [mcN, setMcN] = useState(50)

  // Doctrine 比較
  const [cmpLoading, setCmpLoading] = useState(false)
  const [cmpResult, setCmpResult] = useState(null)

  useEffect(() => {
    axios.get(`${API}/scenarios`).then(r => {
      setScenarios(r.data.scenarios)
      setDoctrines(r.data.doctrines)
    })
  }, [])

  const selectedScenario = scenarios.find(s => s.id === selectedId)

  const setOv = (k, v) => setOverrides(prev => ({ ...prev, [k]: v }))

  // 節點資料加入鄰居資訊（供地圖畫邊）
  const enrichedNodes = (result?.node_states || []).map(n => ({
    ...n,
    neighbors: (result?.adjacency || {})[n.id] || [],
  }))

  async function runSim() {
    setLoading(true)
    setResult(null)
    try {
      const body = { scenario_id: selectedId }
      if (Object.keys(overrides).length > 0) body.overrides = overrides
      const r = await axios.post(`${API}/run`, body)
      setResult(r.data)
      // 建 adjacency 快取
      if (!adjacency[selectedId]) {
        axios.get(`${API}/scenarios`).then(() => {}) // placeholder
      }
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  async function runMC() {
    setMcLoading(true)
    setMcResult(null)
    try {
      const body = { scenario_id: selectedId, n: mcN }
      if (Object.keys(overrides).length > 0) body.overrides = overrides
      const r = await axios.post(`${API}/monte-carlo`, body)
      setMcResult(r.data)
    } catch (e) {
      console.error(e)
    } finally {
      setMcLoading(false)
    }
  }

  async function runCmp() {
    setCmpLoading(true)
    setCmpResult(null)
    try {
      const r = await axios.post(`${API}/compare-doctrines?scenario_id=${selectedId}&n=${mcN}`)
      setCmpResult(r.data)
    } catch (e) {
      console.error(e)
    } finally {
      setCmpLoading(false)
    }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-6">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-white">🗺️ 地面戰推進模擬</h1>
        <p className="text-slate-400 text-sm mt-1">節點圖推進 · 補給線 · 殲滅/撤退 · Doctrine AI</p>
      </div>

      {/* Tab */}
      <div className="flex gap-1 mb-4 border-b border-slate-700 pb-2">
        {TABS.map(t => (
          <button key={t} onClick={() => setActiveTab(t)}
            className={`px-4 py-1.5 rounded-t text-sm transition-colors ${
              activeTab === t
                ? 'bg-emerald-600/20 text-emerald-400 border-b-2 border-emerald-500'
                : 'text-slate-400 hover:text-white'
            }`}>{t}</button>
        ))}
      </div>

      <div className="grid grid-cols-12 gap-4">
        {/* 左側控制面板 */}
        <div className="col-span-4 space-y-4">
          {/* 情景選擇 */}
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <div className="text-sm font-semibold text-slate-200 mb-3">作戰情景</div>
            <div className="space-y-1.5">
              {scenarios.map(s => (
                <button key={s.id} onClick={() => { setSelectedId(s.id); setOverrides({}) }}
                  className={`w-full text-left px-3 py-2 rounded-lg text-xs transition-colors ${
                    selectedId === s.id
                      ? 'bg-emerald-700/30 text-emerald-300 border border-emerald-600/50'
                      : 'bg-slate-700/50 text-slate-300 hover:bg-slate-700'
                  }`}>
                  <div className="font-medium">{s.name}</div>
                  <div className="text-slate-500 mt-0.5">
                    {s.doctrine_name} · {s.landing_beaches?.length} 個灘頭
                  </div>
                </button>
              ))}
            </div>
          </div>

          {/* 自訂參數 */}
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
            <div className="text-sm font-semibold text-slate-200 mb-3">參數調整</div>
            <div className="space-y-3">
              {/* Doctrine */}
              <div>
                <div className="text-xs text-slate-400 mb-1.5">作戰指導方針</div>
                <div className="grid grid-cols-2 gap-1">
                  {doctrines.map(d => (
                    <button key={d.id}
                      onClick={() => setOv('advance_doctrine', d.id)}
                      className={`px-2 py-1.5 rounded text-xs transition-colors ${
                        (overrides.advance_doctrine || selectedScenario?.doctrine) === d.id
                          ? 'bg-emerald-700/40 text-emerald-300 border border-emerald-600/50'
                          : 'bg-slate-700 text-slate-400 hover:bg-slate-600'
                      }`}>{d.name}</button>
                  ))}
                </div>
              </div>

              <SliderRow label="登陸初始兵力"
                value={overrides.initial_landing_strength ?? selectedScenario?.params?.initial_landing_strength ?? 100}
                onChange={v => setOv('initial_landing_strength', v)}
                min={50} max={200} step={10} format={v => `${v}`} />

              <SliderRow label="守方兵力倍率"
                value={overrides.defender_strength_mult ?? 1.0}
                onChange={v => setOv('defender_strength_mult', v)}
                min={0.5} max={2.0} step={0.1} format={v => `×${v.toFixed(1)}`} />

              <SliderRow label="增援效率"
                value={overrides.reinforcement_rate ?? selectedScenario?.params?.reinforcement_rate ?? 15}
                onChange={v => setOv('reinforcement_rate', v)}
                min={5} max={30} step={1} />

              <SliderRow label="最大回合"
                value={overrides.ground_max_turns ?? selectedScenario?.params?.ground_max_turns ?? 30}
                onChange={v => setOv('ground_max_turns', v)}
                min={15} max={60} step={5} />
            </div>
          </div>

          {/* MC 場數 */}
          {activeTab !== '模擬' && (
            <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
              <SliderRow label="模擬場數"
                value={mcN} onChange={setMcN}
                min={10} max={200} step={10} format={v => `${v} 場`} />
            </div>
          )}

          {/* 執行按鈕 */}
          <div className="space-y-2">
            {activeTab === '模擬' && (
              <button onClick={runSim} disabled={loading}
                className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-semibold rounded-lg transition-colors">
                {loading ? '⏳ 模擬中...' : '▶ 執行地面戰'}
              </button>
            )}
            {activeTab === '蒙地卡羅' && (
              <button onClick={runMC} disabled={mcLoading}
                className="w-full py-2.5 bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white text-sm font-semibold rounded-lg transition-colors">
                {mcLoading ? '⏳ 計算中...' : `▶ 執行 MC (${mcN}場)`}
              </button>
            )}
            {activeTab === 'Doctrine比較' && (
              <button onClick={runCmp} disabled={cmpLoading}
                className="w-full py-2.5 bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white text-sm font-semibold rounded-lg transition-colors">
                {cmpLoading ? '⏳ 計算中...' : `▶ 比較四種 Doctrine (${mcN}場各)`}
              </button>
            )}
          </div>
        </div>

        {/* 右側主區域 */}
        <div className="col-span-8 space-y-4">
          {/* ─── 模擬 tab ─── */}
          {activeTab === '模擬' && (
            <>
              {result ? (
                <>
                  {/* 結果摘要 */}
                  <div className={`border rounded-xl p-4 ${OUTCOME_COLOR[result.outcome] || 'bg-slate-800 border-slate-700'}`}>
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="text-lg font-bold">{OUTCOME_LABEL[result.outcome]}</div>
                        <div className="text-sm opacity-80 mt-0.5">
                          {result.doctrine_name} · 第 {result.turns_elapsed} 回合結束
                        </div>
                      </div>
                      <div className={`text-4xl font-black ${GRADE_COLOR[result.grade]}`}>
                        {result.grade}
                      </div>
                    </div>
                  </div>

                  {/* 統計卡片 */}
                  <div className="grid grid-cols-4 gap-3">
                    <StatCard label="佔領節點"
                      value={`${result.territory.attacker_nodes}/${result.territory.total_nodes}`}
                      sub={`${result.territory.attacker_pct}%`}
                      color="text-red-400" />
                    <StatCard label="都市/港口"
                      value={`${result.objectives.urban_captured_count}+${result.objectives.port_captured_count}`}
                      sub="城市 + 港口"
                      color="text-orange-400" />
                    <StatCard label="攻方傷亡"
                      value={result.casualties.attacker_total.toFixed(0)}
                      sub={`${result.casualties.annihilations} 次殲滅`}
                      color="text-yellow-400" />
                    <StatCard label="補給容量"
                      value={result.supply_capacity_final.toFixed(1)}
                      sub="最終補給值"
                      color="text-emerald-400" />
                  </div>

                  {/* 地圖 */}
                  <NodeMap nodes={enrichedNodes} result={result} />

                  {/* 事件時間軸 */}
                  <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                    <div className="text-sm font-semibold text-slate-200 mb-3">關鍵事件</div>
                    <div className="space-y-1 max-h-52 overflow-y-auto">
                      {result.key_events.map((e, i) => (
                        <div key={i} className="flex items-start gap-2 text-xs py-1 border-b border-slate-700/50">
                          <span className="text-slate-500 w-8 shrink-0">T{e.turn}</span>
                          <span className="text-slate-300">{e.message}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* 回合曲線 */}
                  {result.turn_snapshots?.length > 0 && (
                    <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                      <div className="text-sm font-semibold text-slate-200 mb-3">節點控制趨勢</div>
                      <div className="flex items-end gap-1 h-20">
                        {result.turn_snapshots.map((snap, i) => (
                          <div key={i} className="flex-1 flex flex-col items-center gap-0.5">
                            <div className="w-full bg-red-600/80 rounded-t"
                              style={{ height: `${snap.attacker_nodes / result.territory.total_nodes * 60}px` }} />
                            {i % 5 === 0 && (
                              <span className="text-slate-500 text-[9px]">{snap.turn}</span>
                            )}
                          </div>
                        ))}
                      </div>
                      <div className="text-xs text-slate-500 mt-1">攻方節點數（每回合）</div>
                    </div>
                  )}
                </>
              ) : (
                <div className="bg-slate-800/50 border border-slate-700 rounded-xl h-64 flex items-center justify-center">
                  <div className="text-slate-500 text-sm">選擇情景後點擊「執行地面戰」</div>
                </div>
              )}
            </>
          )}

          {/* ─── 蒙地卡羅 tab ─── */}
          {activeTab === '蒙地卡羅' && (
            <>
              {mcResult ? (
                <div className="space-y-4">
                  {/* 摘要 */}
                  <div className="grid grid-cols-3 gap-3">
                    <StatCard label="首要目標攻下率"
                      value={`${mcResult.capital_seizure_rate}%`}
                      color={mcResult.capital_seizure_rate > 50 ? 'text-red-400' : 'text-emerald-400'} />
                    <StatCard label="平均回合"
                      value={mcResult.avg_turns} />
                    <StatCard label="平均佔領"
                      value={`${mcResult.avg_territory_pct}%`} />
                  </div>

                  {/* 結局分佈 */}
                  <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                    <div className="text-sm font-semibold text-slate-200 mb-3">結局分佈（{mcResult.n}場）</div>
                    <div className="space-y-2">
                      {Object.entries(mcResult.outcome_counts).map(([k, v]) => (
                        <div key={k} className="flex items-center gap-3 text-xs">
                          <span className="text-slate-400 w-28">{OUTCOME_LABEL[k] || k}</span>
                          <div className="flex-1 bg-slate-700 rounded-full h-3 overflow-hidden">
                            <div className="h-full bg-red-500 rounded-full"
                              style={{ width: `${v / mcResult.n * 100}%` }} />
                          </div>
                          <span className="text-slate-300 w-12 text-right">{(v / mcResult.n * 100).toFixed(0)}%</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* 評級分佈 */}
                  <div className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                    <div className="text-sm font-semibold text-slate-200 mb-3">評級分佈</div>
                    <div className="flex gap-3">
                      {['A','B','C','D','F'].map(g => {
                        const cnt = mcResult.grade_counts?.[g] || 0
                        return (
                          <div key={g} className="flex-1 text-center">
                            <div className={`text-2xl font-black ${GRADE_COLOR[g]}`}>{g}</div>
                            <div className="text-slate-300 text-sm">{cnt}</div>
                            <div className="text-slate-500 text-xs">{(cnt / mcResult.n * 100).toFixed(0)}%</div>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="bg-slate-800/50 border border-slate-700 rounded-xl h-64 flex items-center justify-center">
                  <div className="text-slate-500 text-sm">點擊「執行 MC」開始分析</div>
                </div>
              )}
            </>
          )}

          {/* ─── Doctrine比較 tab ─── */}
          {activeTab === 'Doctrine比較' && (
            <>
              {cmpResult ? (
                <div className="space-y-4">
                  <div className="text-sm text-slate-400">
                    各 Doctrine 在同一登陸點下 {cmpResult.n_per_doctrine} 場的結果比較
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    {Object.entries(cmpResult.doctrines).map(([docId, data]) => (
                      <div key={docId} className="bg-slate-800 border border-slate-700 rounded-xl p-4">
                        <div className="text-sm font-semibold text-slate-200 mb-2">
                          {data.doctrine_name || docId}
                        </div>
                        <div className="space-y-1 text-xs">
                          <div className="flex justify-between">
                            <span className="text-slate-400">首要目標</span>
                            <span className={data.capital_seizure_rate > 50 ? 'text-red-400' : 'text-emerald-400'}>
                              {data.capital_seizure_rate}%
                            </span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-400">平均佔領</span>
                            <span className="text-slate-200">{data.avg_territory_pct}%</span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-400">平均回合</span>
                            <span className="text-slate-200">{data.avg_turns}</span>
                          </div>
                          {/* 主要結局 */}
                          <div className="mt-2 pt-2 border-t border-slate-700">
                            {Object.entries(data.outcome_counts || {}).slice(0, 3).map(([k, v]) => (
                              <div key={k} className="flex justify-between">
                                <span className="text-slate-500">{OUTCOME_LABEL[k] || k}</span>
                                <span className="text-slate-400">{v}/{data.n}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="bg-slate-800/50 border border-slate-700 rounded-xl h-64 flex items-center justify-center">
                  <div className="text-slate-500 text-sm">點擊「比較四種 Doctrine」開始分析</div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
