/**
 * RL 分析頁面
 * 模式A：ROC agent vs PLA 規則（找最優防禦策略）
 * 模式B：PLA agent vs ROC 規則（找 ROC 防禦漏洞）
 */
import React, { useState } from 'react';
import { useScenarios } from '../hooks/useScenarios';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';

/* ── PLA 行動分類 ──────────────────────────────────────────────────────────── */
const PLA_CATEGORY = {
  0:'打擊',1:'打擊',2:'打擊',3:'打擊',4:'打擊',
  5:'登陸',6:'登陸',7:'登陸',8:'登陸',9:'登陸',
  10:'保存',11:'打擊',12:'打擊',13:'封鎖',14:'欺敵',
};

/* ── ROC 行動分類 ──────────────────────────────────────────────────────────── */
const ROC_CATEGORY = {
  0:'打擊',1:'打擊',2:'打擊',3:'打擊',4:'打擊',
  5:'調度',6:'調度',7:'調度',8:'防守',
  9:'海軍',10:'海軍',11:'海軍',
  12:'防空',13:'防空',
  14:'後勤',
};

const CATEGORY_COLOR = {
  '打擊': 'bg-red-900/40 text-red-300',
  '登陸': 'bg-blue-900/40 text-blue-300',
  '保存': 'bg-yellow-900/40 text-yellow-300',
  '封鎖': 'bg-purple-900/40 text-purple-300',
  '欺敵': 'bg-pink-900/40 text-pink-300',
  '調度': 'bg-blue-900/40 text-blue-300',
  '防守': 'bg-yellow-900/40 text-yellow-300',
  '海軍': 'bg-cyan-900/40 text-cyan-300',
  '防空': 'bg-purple-900/40 text-purple-300',
  '後勤': 'bg-green-900/40 text-green-300',
};

function freqColor(rate) {
  if (rate >= 0.5) return 'text-red-400';
  if (rate >= 0.3) return 'text-orange-400';
  if (rate >= 0.15) return 'text-yellow-400';
  return 'text-[var(--color-text-muted)]';
}

/* ── 勝率曲線 ──────────────────────────────────────────────────────────────── */
function WinRateCurve({ curve, color = '#34d399' }) {
  if (!curve || curve.length < 2) return null;
  const max = Math.max(...curve, 0.01);
  const h = 80, w = Math.max(curve.length * 40, 300);
  const pts = curve.map((v, i) => {
    const x = (i / (curve.length - 1)) * (w - 20) + 10;
    const y = h - (v / max) * (h - 10) - 5;
    return `${x},${y}`;
  }).join(' ');
  return (
    <div className="overflow-x-auto">
      <svg width={w} height={h + 20}>
        <polyline points={pts} fill="none" stroke={color} strokeWidth="2" />
        {curve.map((v, i) => {
          const x = (i / (curve.length - 1)) * (w - 20) + 10;
          const y = h - (v / max) * (h - 10) - 5;
          return (
            <g key={i}>
              <circle cx={x} cy={y} r="3" fill={color} />
              <text x={x} y={h + 15} textAnchor="middle" fontSize="9" fill="#6b7280">
                {(i + 1) * 20}局
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

/* ── 結果面板（共用）──────────────────────────────────────────────────────── */
function ResultPanel({ result, mode }) {
  const isPLA    = mode === 'pla';
  const winKey   = isPLA ? 'pla_win_rate' : 'roc_win_rate';
  const winsKey  = isPLA ? 'pla_wins' : 'roc_wins';
  const lossKey  = isPLA ? 'roc_wins' : 'pla_wins';
  const winLabel = isPLA ? 'PLA 勝率' : 'ROC 勝率';
  const winColor = isPLA ? 'text-red-400' : 'text-emerald-400';
  const barColor = isPLA ? 'bg-red-500' : 'bg-emerald-500';
  const curveColor = isPLA ? '#f87171' : '#34d399';
  const catMap   = isPLA ? PLA_CATEGORY : ROC_CATEGORY;

  const dayLabel = isPLA ? 'PLA 最優作戰時程（勝利場次）' : 'ROC 最優防禦時程（勝利場次）';
  const impLabel = isPLA ? 'PLA 決策使用率' : 'ROC 決策使用率';

  return (
    <div className="space-y-5">
      {/* 數字概覽 */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: winLabel,  value: `${(result[winKey] * 100).toFixed(1)}%`, color: winColor },
          { label: isPLA ? 'PLA 勝場' : 'ROC 勝場', value: result[winsKey],  color: winColor },
          { label: isPLA ? 'ROC 勝場' : 'PLA 勝場', value: result[lossKey],  color: isPLA ? 'text-emerald-400' : 'text-red-400' },
          { label: '平手/停火', value: result.other, color: 'text-yellow-400' },
        ].map(item => (
          <div key={item.label} className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4 text-center">
            <div className={`text-2xl font-bold ${item.color}`}>{item.value}</div>
            <div className="text-xs text-[var(--color-text-muted)] mt-1">{item.label}</div>
          </div>
        ))}
      </div>

      {/* 勝率曲線 */}
      {result.win_rate_curve?.length > 1 && (
        <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
          <h3 className="font-bold text-sm mb-2">訓練過程勝率趨勢</h3>
          <p className="text-xs text-[var(--color-text-muted)] mb-3">每 20 局一點，曲線上升代表策略持續改善。</p>
          <WinRateCurve curve={result.win_rate_curve} color={curveColor} />
        </div>
      )}

      {/* 每天最佳決策 */}
      {result.best_action_per_day?.length > 0 && (
        <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
          <h3 className={`font-bold text-sm mb-1 ${winColor}`}>
            {isPLA ? '⚠️' : '🛡️'} {dayLabel}
          </h3>
          <p className="text-xs text-[var(--color-text-muted)] mb-4">
            {isPLA
              ? '以下為 PLA 勝利場次中每天頻率最高的決策，代表對突破 ROC 現有規則最有效的打法。'
              : '以下為 ROC 勝利場次中每天頻率最高的決策，代表對抗 PLA 固定策略的最優防禦選擇。'}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="text-left py-2 pr-4 text-[var(--color-text-muted)] font-medium w-16">天</th>
                  <th className="text-left py-2 pr-4 text-[var(--color-text-muted)] font-medium w-16">類型</th>
                  <th className="text-left py-2 pr-4 text-[var(--color-text-muted)] font-medium">推薦決策</th>
                  <th className="text-left py-2 text-[var(--color-text-muted)] font-medium w-28">出現頻率</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {result.best_action_per_day.map(row => {
                  const cat    = catMap[row.action_id] || '其他';
                  const catCls = CATEGORY_COLOR[cat] || '';
                  return (
                    <tr key={row.day}>
                      <td className="py-2 pr-4 font-bold text-white">第 {row.day} 天</td>
                      <td className="py-2 pr-4">
                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${catCls}`}>{cat}</span>
                      </td>
                      <td className="py-2 pr-4 text-white">{row.action_name}</td>
                      <td className="py-2">
                        <div className="flex items-center gap-2">
                          <div className="w-20 bg-[var(--color-bg)] rounded-full h-1.5">
                            <div className={`h-1.5 rounded-full ${barColor}`} style={{ width: `${row.frequency * 100}%` }} />
                          </div>
                          <span className={`font-medium ${freqColor(row.frequency)}`}>
                            {(row.frequency * 100).toFixed(0)}%
                          </span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 全局決策重要性 */}
      {result.action_importance && (
        <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
          <h3 className="font-bold text-sm mb-1">{impLabel}（勝利場次）</h3>
          <p className="text-xs text-[var(--color-text-muted)] mb-4">使用率高 = AI 認為這個決策最有效。</p>
          <div className="space-y-2">
            {result.action_importance.slice(0, 8).map(item => {
              const cat    = catMap[item.action_id] || '其他';
              const catCls = CATEGORY_COLOR[cat] || '';
              return (
                <div key={item.action_id} className="flex items-center gap-3">
                  <span className={`px-2 py-0.5 rounded text-xs font-medium w-12 text-center ${catCls}`}>{cat}</span>
                  <span className="text-xs text-white w-44 truncate">{item.action_name}</span>
                  <div className="flex-1 bg-[var(--color-bg)] rounded-full h-2">
                    <div className={`h-2 rounded-full ${barColor}`} style={{ width: `${item.usage_rate * 100}%` }} />
                  </div>
                  <span className={`text-xs font-medium w-10 text-right ${freqColor(item.usage_rate)}`}>
                    {(item.usage_rate * 100).toFixed(1)}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 對應建議 */}
      <div className={`bg-[var(--color-surface)] border rounded-lg p-5 ${isPLA ? 'border-amber-700/50' : 'border-emerald-700/50'}`}>
        <h3 className="font-bold text-sm mb-2 text-yellow-400">
          {isPLA ? '💡 對 ROC 策略設計的建議' : '💡 對 ROC 防禦規則的建議'}
        </h3>
        {isPLA ? (
          <ul className="space-y-1 text-xs text-[var(--color-text-muted)]">
            <li>• 若高頻決策為「優先打防空」→ ROC 應設計防空被削弱後的備援機制</li>
            <li>• 若高頻決策為登陸相關 → 可在反事實分析測試提前反登陸部署的效果</li>
            <li>• 可將結果帶回敏感度分析，針對被集中攻擊的 ROC 單位調整參數</li>
          </ul>
        ) : (
          <ul className="space-y-1 text-xs text-[var(--color-text-muted)]">
            <li>• 高頻防禦決策可考慮寫入 ROC 預設規則，取代原本的「打最近目標」邏輯</li>
            <li>• 若「裝甲旅調度」頻率高 → 初始部署可建立對應情境在反事實分析中比較</li>
            <li>• 若「防空靜默」頻率高 → 代表現有主動防空消耗過快，可調整防空彈藥參數</li>
          </ul>
        )}
      </div>
    </div>
  );
}

/* ── 方法論面板 ────────────────────────────────────────────────────────────── */
function RLMethodologyPanel() {
  const rocRewards = [
    { event: '每回合存活',           value: '+0.05',  color: 'text-emerald-400' },
    { event: 'PLA 兵力下降（每點）', value: '+1.5',   color: 'text-emerald-400' },
    { event: 'PLA 運輸/兩棲艦擊毀',  value: '+0.5',   color: 'text-emerald-400' },
    { event: 'ROC 兵力下降（每點）', value: '−1.0',   color: 'text-red-400' },
    { event: '灘頭陣地成立（每回合）',value: '−0.3',   color: 'text-red-400' },
    { event: 'ROC 勝利（終局）',      value: '+10',    color: 'text-emerald-300 font-bold' },
    { event: 'PLA 勝利（終局）',      value: '−5',     color: 'text-red-400 font-bold' },
  ];
  const plaRewards = [
    { event: '每回合存活',            value: '+0.05',  color: 'text-emerald-400' },
    { event: 'ROC 兵力下降（每點）',  value: '+1.5',   color: 'text-red-300' },
    { event: 'PLA 兵力下降（每點）',  value: '−1.0',   color: 'text-red-400' },
    { event: '灘頭陣地成立',          value: '+0.3',   color: 'text-red-300' },
    { event: 'PLA 勝利（終局）',       value: '+10',   color: 'text-red-300 font-bold' },
    { event: 'ROC 勝利（終局）',       value: '−5',    color: 'text-red-400 font-bold' },
  ];

  return (
    <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-6 space-y-5 text-sm">
      <h3 className="text-base font-bold text-blue-400">🤖 RL 分析 — 方法論</h3>

      {/* 模式簡介 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border border-red-700/40 rounded p-4 space-y-1">
          <h4 className="font-bold text-red-400 text-xs">模式B：PLA 紅隊</h4>
          <p className="text-[var(--color-text-muted)] text-xs">AI 扮演 PLA 指揮官，對抗 ROC 現有規則。找出 ROC 防線哪裡最脆弱。</p>
        </div>
        <div className="border border-emerald-700/40 rounded p-4 space-y-1">
          <h4 className="font-bold text-emerald-400 text-xs">模式A：ROC 藍隊</h4>
          <p className="text-[var(--color-text-muted)] text-xs">AI 扮演 ROC 指揮官，對抗 PLA 現有規則。找出最優防禦指揮策略。</p>
        </div>
      </div>

      {/* Reward 方程式 */}
      <div className="border-t border-[var(--color-border)] pt-4 space-y-4">
        <h4 className="text-xs font-bold text-yellow-400">📐 Reward 方程式</h4>
        <p className="text-xs text-[var(--color-text-muted)]">
          每回合 reward = 以下各項之和；終局 reward 在模擬結束時一次性加入。
          折扣係數 γ = 0.95（越早的決策對學習影響越大）。
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* ROC */}
          <div>
            <p className="text-xs font-bold text-emerald-400 mb-2">模式A — ROC Agent</p>
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="text-left py-1 pr-3 text-[var(--color-text-muted)] font-medium">事件</th>
                  <th className="text-right py-1 text-[var(--color-text-muted)] font-medium w-16">回報</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]/50">
                {rocRewards.map(r => (
                  <tr key={r.event}>
                    <td className="py-1.5 pr-3 text-[var(--color-text-muted)]">{r.event}</td>
                    <td className={`py-1.5 text-right font-mono ${r.color}`}>{r.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {/* PLA */}
          <div>
            <p className="text-xs font-bold text-red-400 mb-2">模式B — PLA Agent</p>
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="text-left py-1 pr-3 text-[var(--color-text-muted)] font-medium">事件</th>
                  <th className="text-right py-1 text-[var(--color-text-muted)] font-medium w-16">回報</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]/50">
                {plaRewards.map(r => (
                  <tr key={r.event}>
                    <td className="py-1.5 pr-3 text-[var(--color-text-muted)]">{r.event}</td>
                    <td className={`py-1.5 text-right font-mono ${r.color}`}>{r.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* 算法補充 */}
      <div className="text-xs text-[var(--color-text-muted)] border-t border-[var(--color-border)] pt-3">
        <span className="text-yellow-400">算法：</span>REINFORCE 策略梯度。每場模擬 = 一個 episode，高回報的決策在下一場被更頻繁選擇。
        訓練 200–500 局後策略穩定，結果統計僅取勝利場次的決策分布。
        <span className="text-yellow-400 ml-2">注意：</span>初始部署（兵力地點）由情境決定，不在 RL 決策範圍內。
      </div>
    </div>
  );
}

/* ── 訓練控制（共用）─────────────────────────────────────────────────────── */
function TrainingPanel({ mode, scenarios }) {
  const isPLA = mode === 'pla';
  const [scenarioId, setScenarioId] = useState('');
  const [nEpisodes, setNEpisodes]   = useState(200);
  const [loading, setLoading]       = useState(false);
  const [error, setError]           = useState('');
  const [result, setResult]         = useState(null);

  async function handleTrain() {
    if (!scenarioId) { setError('請先選擇情境'); return; }
    setLoading(true); setError(''); setResult(null);
    try {
      const endpoint = isPLA ? '/api/rl/train/pla' : '/api/rl/train/roc';
      const res = await fetch(`${API}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario_id: scenarioId, n_episodes: nEpisodes }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setResult(await res.json());
    } catch (e) {
      setError(`訓練失敗：${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  const btnColor = isPLA
    ? 'bg-red-600 hover:bg-red-500'
    : 'bg-emerald-600 hover:bg-emerald-500';

  return (
    <div className="space-y-5">
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
        <h2 className="font-bold text-sm mb-4">訓練設定</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">選擇情境</label>
            <select value={scenarioId} onChange={e => setScenarioId(e.target.value)}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
              <option value="">-- 請選擇 --</option>
              {scenarios.map(s => (
                <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">
              訓練局數（最少 10，建議 200–500）
            </label>
            <input type="number" min={10} max={1000} step={10}
              value={nEpisodes} onChange={e => setNEpisodes(Number(e.target.value))}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm" />
          </div>
          <div className="flex items-end">
            <button onClick={handleTrain} disabled={loading}
              className={`w-full px-4 py-2 ${btnColor} disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm rounded-md font-medium transition-colors`}>
              {loading ? '訓練中…' : '🚀 開始訓練'}
            </button>
          </div>
        </div>
        {loading && (
          <p className="text-xs text-yellow-400 mt-3">
            訓練 {nEpisodes} 局中，約需 {Math.round(nEpisodes / 20)} 秒…
          </p>
        )}
        {error && <p className="text-xs text-red-400 mt-3">{error}</p>}
      </div>

      {result && (
        <>
          {result.data_label && (
            <div className={`text-xs px-4 py-2 rounded border ${
              result.data_source === 'top_episodes'
                ? 'border-yellow-600/50 bg-yellow-900/20 text-yellow-300'
                : 'border-emerald-700/40 bg-emerald-900/10 text-emerald-400'
            }`}>
              ℹ️ {result.data_label}
            </div>
          )}
          <ResultPanel result={result} mode={mode} />
        </>
      )}
    </div>
  );
}

/* ── IBR 結果面板 ──────────────────────────────────────────────────────────── */
function IBRResultPanel({ result }) {
  const rounds = result.rounds || [];

  // 收集每輪雙方勝率（用於折線圖）
  const plaRates = rounds.map(r => r.pla_win_rate);
  const rocRates = rounds.map(r => r.roc_win_rate);

  return (
    <div className="space-y-5">
      {/* 收斂提示 */}
      <div className={`text-xs px-4 py-2 rounded border ${
        result.converged
          ? 'border-emerald-700/40 bg-emerald-900/10 text-emerald-400'
          : 'border-yellow-600/50 bg-yellow-900/20 text-yellow-300'
      }`}>
        {result.converged
          ? '✅ 策略已收斂：雙方最後兩輪同方勝率差異 < 5%，對局趨於穩定。'
          : '⚡ 策略持續震盪：雙方持續相互適應，未出現穩定均衡（零和博弈的正常現象）。'}
      </div>

      {/* 每輪勝率總覽 */}
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
        <h3 className="font-bold text-sm mb-4">各輪訓練結果</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-[var(--color-border)]">
                <th className="text-left py-2 pr-4 text-[var(--color-text-muted)] font-medium w-16">輪次</th>
                <th className="text-left py-2 pr-4 text-[var(--color-text-muted)] font-medium w-24">訓練方</th>
                <th className="text-right py-2 pr-4 text-[var(--color-text-muted)] font-medium">PLA 勝率</th>
                <th className="text-right py-2 text-[var(--color-text-muted)] font-medium">ROC 勝率</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--color-border)]">
              {rounds.map(r => (
                <tr key={r.round}>
                  <td className="py-2 pr-4 font-bold text-white">第 {r.round} 輪</td>
                  <td className="py-2 pr-4">
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                      r.training_side === 'PLA'
                        ? 'bg-red-900/40 text-red-300'
                        : 'bg-emerald-900/40 text-emerald-300'
                    }`}>
                      {r.training_side === 'PLA' ? '⚔️ PLA 學習' : '🛡️ ROC 學習'}
                    </span>
                  </td>
                  <td className={`py-2 pr-4 text-right font-mono ${
                    r.pla_win_rate >= 0.5 ? 'text-red-400' : 'text-[var(--color-text-muted)]'
                  }`}>
                    {(r.pla_win_rate * 100).toFixed(1)}%
                  </td>
                  <td className={`py-2 text-right font-mono ${
                    r.roc_win_rate >= 0.5 ? 'text-emerald-400' : 'text-[var(--color-text-muted)]'
                  }`}>
                    {(r.roc_win_rate * 100).toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 雙方勝率走勢圖 */}
      {rounds.length >= 2 && (
        <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
          <h3 className="font-bold text-sm mb-1">勝率震盪圖</h3>
          <p className="text-xs text-[var(--color-text-muted)] mb-3">
            紅線 = PLA 勝率，綠線 = ROC 勝率。兩線持續交叉 = 零和震盪，趨於平行 = 收斂。
          </p>
          <IBRChart pla={plaRates} roc={rocRates} />
        </div>
      )}

      {/* 最終策略 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {result.final_pla_strategy?.length > 0 && (
          <div className="bg-[var(--color-surface)] border border-red-700/40 rounded-lg p-4">
            <h3 className="font-bold text-xs text-red-400 mb-3">⚔️ PLA 最終策略（最後一輪 PLA 訓練）</h3>
            <div className="space-y-1">
              {result.final_pla_strategy.slice(0, 7).map(row => (
                <div key={row.day} className="flex items-center justify-between text-xs">
                  <span className="text-[var(--color-text-muted)] w-14">第 {row.day} 天</span>
                  <span className="text-white flex-1 truncate mx-2">{row.action_name}</span>
                  <span className={`font-mono ${freqColor(row.frequency)}`}>{(row.frequency * 100).toFixed(0)}%</span>
                </div>
              ))}
            </div>
          </div>
        )}
        {result.final_roc_strategy?.length > 0 && (
          <div className="bg-[var(--color-surface)] border border-emerald-700/40 rounded-lg p-4">
            <h3 className="font-bold text-xs text-emerald-400 mb-3">🛡️ ROC 最終策略（最後一輪 ROC 訓練）</h3>
            <div className="space-y-1">
              {result.final_roc_strategy.slice(0, 7).map(row => (
                <div key={row.day} className="flex items-center justify-between text-xs">
                  <span className="text-[var(--color-text-muted)] w-14">第 {row.day} 天</span>
                  <span className="text-white flex-1 truncate mx-2">{row.action_name}</span>
                  <span className={`font-mono ${freqColor(row.frequency)}`}>{(row.frequency * 100).toFixed(0)}%</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* ── IBR 折線圖 ────────────────────────────────────────────────────────────── */
function IBRChart({ pla, roc }) {
  if (!pla?.length) return null;
  const n = pla.length;
  const w = Math.max(n * 80, 300);
  const h = 100;
  const pad = 20;

  function pts(arr, color) {
    const points = arr.map((v, i) => {
      const x = pad + (i / Math.max(n - 1, 1)) * (w - pad * 2);
      const y = h - pad - v * (h - pad * 2);
      return `${x},${y}`;
    }).join(' ');
    return (
      <g key={color}>
        <polyline points={points} fill="none" stroke={color} strokeWidth="2" />
        {arr.map((v, i) => {
          const x = pad + (i / Math.max(n - 1, 1)) * (w - pad * 2);
          const y = h - pad - v * (h - pad * 2);
          return (
            <g key={i}>
              <circle cx={x} cy={y} r="4" fill={color} />
              <text x={x} y={h + 5} textAnchor="middle" fontSize="9" fill="#6b7280">
                R{i + 1}
              </text>
            </g>
          );
        })}
      </g>
    );
  }

  return (
    <div className="overflow-x-auto">
      <svg width={w} height={h + 16}>
        {/* 50% 基準線 */}
        <line x1={pad} y1={h - pad - 0.5 * (h - pad * 2)} x2={w - pad} y2={h - pad - 0.5 * (h - pad * 2)}
          stroke="#374151" strokeDasharray="4 3" strokeWidth="1" />
        {pts(pla, '#f87171')}
        {pts(roc, '#34d399')}
      </svg>
    </div>
  );
}

/* ── IBR 訓練控制面板 ──────────────────────────────────────────────────────── */
function IBRPanel({ scenarios }) {
  const [scenarioId, setScenarioId] = useState('');
  const [nRounds,   setNRounds]     = useState(4);
  const [nEpisodes, setNEpisodes]   = useState(100);
  const [loading,   setLoading]     = useState(false);
  const [error,     setError]       = useState('');
  const [result,    setResult]      = useState(null);

  async function handleTrain() {
    if (!scenarioId) { setError('請先選擇情境'); return; }
    setLoading(true); setError(''); setResult(null);
    try {
      const res = await fetch(`${API}/api/rl/train/iterated`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario_id: scenarioId,
          n_rounds: nRounds,
          n_episodes_per_round: nEpisodes,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setResult(await res.json());
    } catch (e) {
      setError(`訓練失敗：${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  const totalEp = nRounds * nEpisodes;

  return (
    <div className="space-y-5">
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-5">
        <h2 className="font-bold text-sm mb-1">訓練設定</h2>
        <p className="text-xs text-[var(--color-text-muted)] mb-4">
          每輪交替訓練一方，對方 policy 凍結。奇數輪 = PLA 學習，偶數輪 = ROC 學習。
        </p>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">選擇情境</label>
            <select value={scenarioId} onChange={e => setScenarioId(e.target.value)}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
              <option value="">-- 請選擇 --</option>
              {scenarios.map(s => (
                <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">輪數（建議 4–6）</label>
            <input type="number" min={2} max={10} step={1}
              value={nRounds} onChange={e => setNRounds(Number(e.target.value))}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">每輪局數（建議 100）</label>
            <input type="number" min={10} max={500} step={10}
              value={nEpisodes} onChange={e => setNEpisodes(Number(e.target.value))}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm" />
          </div>
          <div className="flex items-end">
            <button onClick={handleTrain} disabled={loading}
              className="w-full px-4 py-2 bg-purple-700 hover:bg-purple-600 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm rounded-md font-medium transition-colors">
              {loading ? '訓練中…' : '⚔️ 開始交替訓練'}
            </button>
          </div>
        </div>
        {loading && (
          <p className="text-xs text-yellow-400 mt-3">
            共 {totalEp} 場模擬（{nRounds} 輪 × {nEpisodes} 局），約需 {Math.round(totalEp / 20)} 秒…
          </p>
        )}
        {error && <p className="text-xs text-red-400 mt-3">{error}</p>}
      </div>

      {result && <IBRResultPanel result={result} />}
    </div>
  );
}

/* ── 主頁面 ────────────────────────────────────────────────────────────────── */
export default function RLPage() {
  const { scenarios } = useScenarios();
  const [tab, setTab] = useState('pla');
  const [showMethodology, setShowMethodology] = useState(false);

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      {/* 標題 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">🤖 RL 作戰分析</h1>
          <p className="text-sm text-[var(--color-text-muted)] mt-1">
            模式A：ROC 防禦　／　模式B：PLA 紅隊　／　模式C：交替對戰
          </p>
        </div>
        <button onClick={() => setShowMethodology(v => !v)}
          className="px-3 py-1.5 text-xs border border-[var(--color-border)] rounded-md text-[var(--color-text-muted)] hover:text-white transition-colors">
          {showMethodology ? '隱藏說明' : '📖 方法論說明'}
        </button>
      </div>

      {showMethodology && <RLMethodologyPanel />}

      {/* Tab 切換 */}
      <div className="flex gap-2 border-b border-[var(--color-border)] pb-0">
        <button
          onClick={() => setTab('roc')}
          className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            tab === 'roc'
              ? 'border-emerald-400 text-emerald-400'
              : 'border-transparent text-[var(--color-text-muted)] hover:text-white'
          }`}>
          🛡️ 模式A：ROC 藍隊
        </button>
        <button
          onClick={() => setTab('pla')}
          className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            tab === 'pla'
              ? 'border-red-400 text-red-400'
              : 'border-transparent text-[var(--color-text-muted)] hover:text-white'
          }`}>
          ⚔️ 模式B：PLA 紅隊
        </button>
        <button
          onClick={() => setTab('ibr')}
          className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            tab === 'ibr'
              ? 'border-purple-400 text-purple-400'
              : 'border-transparent text-[var(--color-text-muted)] hover:text-white'
          }`}>
          ⚡ 模式C：交替對戰
        </button>
      </div>

      {/* 內容 */}
      {tab === 'roc' && (
        <div>
          <p className="text-xs text-[var(--color-text-muted)] mb-4">
            ROC agent 學習對抗 PLA 固定規則的最優防禦指揮決策，找出哪種組合讓 ROC 勝率最高。
          </p>
          <TrainingPanel mode="roc" scenarios={scenarios} />
        </div>
      )}
      {tab === 'pla' && (
        <div>
          <p className="text-xs text-[var(--color-text-muted)] mb-4">
            PLA agent 學習對抗 ROC 現有規則的最優進攻策略，揭露 ROC 防線哪裡最脆弱。
          </p>
          <TrainingPanel mode="pla" scenarios={scenarios} />
        </div>
      )}
      {tab === 'ibr' && (
        <div>
          <p className="text-xs text-[var(--color-text-muted)] mb-4">
            PLA / ROC 雙方交替學習，互相適應對方策略。觀察勝率是否收斂或持續震盪（不收斂也有意義）。
          </p>
          <IBRPanel scenarios={scenarios} />
        </div>
      )}
    </div>
  );
}
