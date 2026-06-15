import React, { useState } from 'react';
import { runStrategyComparison } from '../../utils/api';

// 戰略對比 —— 同一基線下跑各 PLA 戰略，並排結局分布，把「戰略分化」這個後台成果畫出來。
const STRAT_LABEL = {
  BLOCKADE: '封鎖', MISSILE_COERCION: '飛彈脅迫',
  AMPHIBIOUS_ASSAULT: '兩棲突擊', HYBRID: '混合作戰',
};
// 結局分類顏色：紅=PLA 有利、綠=ROC 守住、灰/琥珀=僵局類
const OUTCOME_META = {
  ECONOMIC_SURRENDER:    { label: '能源投降 (PLA)', color: '#ef4444' },
  POLITICAL_COLLAPSE:    { label: '政治崩潰 (PLA)', color: '#f97316' },
  PLA_WIN:               { label: 'PLA 勝',          color: '#dc2626' },
  NUCLEAR_COERCION:      { label: '核威懾停火',       color: '#a855f7' },
  ROC_WIN:               { label: 'ROC 守住',         color: '#10b981' },
  STALEMATE:             { label: '僵局',             color: '#64748b' },
  NEGOTIATED_CEASEFIRE:  { label: '外交停火',         color: '#94a3b8' },
};

// 參數值 → 中文標籤
const LBL = {
  WEAK: '弱勢', MODERATE: '中等', STRONG: '強硬',
  NONE: '無', SYMBOLIC: '象徵', LIGHT: '輕度', MEDIUM: '中度', HEAVY: '重度', DIRECT: '直接',
  HIGH: '高', LOW: '低', CALCULATED: '算計', AGGRESSIVE: '激進', CONSERVATIVE: '保守',
  SPRING: '春季', SUMMER: '夏季', AUTUMN: '秋季', WINTER: '冬季',
};
const L = (v) => LBL[v] ?? v;

function OutcomeBar({ outcomes, total }) {
  const order = Object.keys(OUTCOME_META).filter(k => outcomes[k]);
  return (
    <div className="flex h-6 rounded overflow-hidden border border-[var(--color-border)]">
      {order.map(k => {
        const pct = (outcomes[k] / total) * 100;
        const m = OUTCOME_META[k];
        return (
          <div key={k} style={{ width: `${pct}%`, backgroundColor: m.color }}
            title={`${m.label}: ${outcomes[k]} (${pct.toFixed(0)}%)`} />
        );
      })}
    </div>
  );
}

export default function V2StrategyCompare() {
  const [numRuns, setNumRuns] = useState(16);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const run = async () => {
    setLoading(true); setError(null);
    try {
      const res = await runStrategyComparison({ num_runs: numRuns });
      setData(res);
    } catch (e) {
      setError(e.response?.data?.detail || e.message);
    } finally {
      setLoading(false);
    }
  };

  const usedOutcomes = data
    ? Object.keys(OUTCOME_META).filter(k => data.results.some(r => r.outcomes[k]))
    : [];

  return (
    <div className="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">戰略對比</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          同一基線下跑各 PLA 戰略，看結局怎麼分化。
        </p>
      </div>

      {/* 說明：這頁在比什麼 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg space-y-3">
        <h2 className="text-sm font-bold text-emerald-400">這頁在比什麼？</h2>
        <p className="text-xs text-[var(--color-text-muted)] leading-relaxed">
          固定<strong>同一組初始條件</strong>（示範基線：弱 ROC、無美援、PLA 高奇襲），
          <strong className="text-[var(--color-text)]">只改變 PLA 的「戰略」</strong>這一個變數，每個戰略各跑多次蒙地卡羅模擬，
          比較它們的結局分布。<strong className="text-[var(--color-text)]">同樣的開局，不同戰略走出不同結果</strong>——
          這就是引擎「戰略分化」的證據（也是這工具的核心問題：哪種打法對 PLA 最有效）。
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {[
            ['封鎖', '海空封鎖、不登陸，切斷台灣對外能源', '勝利路徑：能源耗盡 → 政府談判'],
            ['飛彈脅迫', '純飛彈/火力打擊，不登陸', '勝利路徑：癱瘓抵抗意志（難）'],
            ['兩棲突擊', '登陸搶灘、向內陸推進', '勝利路徑：攻佔台北 / 控制全島'],
            ['混合作戰', '封鎖 + 登陸並行', '勝利路徑：兩者綜合'],
          ].map(([name, what, path]) => (
            <div key={name} className="text-xs border border-[var(--color-border)] rounded p-2">
              <span className="font-bold">{name}</span>
              <span className="text-[var(--color-text-muted)]">　{what}</span>
              <div className="text-[11px] text-amber-400/90 mt-0.5">{path}</div>
            </div>
          ))}
        </div>
        <div className="text-[11px] text-[var(--color-text-muted)] border-t border-[var(--color-border)] pt-2">
          <strong>怎麼看：</strong>每條長條 = 該戰略各種結局的占比
          （<span className="text-red-400">紅</span>＝PLA 達成勝利路徑、
          <span className="text-emerald-400">綠</span>＝ROC 守住、
          <span className="text-slate-400">灰</span>＝僵局）；
          右側數字 = PLA 勝率 / ROC 守住率 / 平均持續天數。長條越紅代表該戰略對 PLA 越有效。
        </div>
      </div>

      {/* 控制列 */}
      <div className="flex items-center gap-3 p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
        <label className="text-sm text-[var(--color-text-muted)]">每戰略模擬次數</label>
        <select value={numRuns} onChange={e => setNumRuns(Number(e.target.value))} className="w-24">
          {[8, 16, 24, 40].map(n => <option key={n} value={n}>{n}</option>)}
        </select>
        <button onClick={run} disabled={loading}
          className="ml-auto px-4 py-2 text-sm bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors disabled:opacity-50">
          {loading ? '模擬中…（封鎖跑 120 天較久）' : '▶ 跑戰略對比'}
        </button>
      </div>

      {error && (
        <div className="p-3 bg-red-900/30 border border-red-700 rounded-lg text-red-300 text-sm">
          錯誤：{error}（後端需在 :8000 運行）
        </div>
      )}

      {!data && !loading && (
        <div className="text-center py-12 text-[var(--color-text-muted)] text-sm">
          按「跑戰略對比」開始。預設用偏 PLA 的示範基線，最能看出戰略差異。
        </div>
      )}

      {data && (
        <>
          <div className="p-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
            <div className="text-xs font-medium mb-2">
              固定基線：{data.base_scenario_name}
              <span className="text-[var(--color-text-muted)] font-normal">（除 PLA 打法外，以下條件全部不變；每戰略各跑 {data.num_runs} 次取樣）</span>
            </div>
            {data.baseline && (
              <div className="flex flex-wrap gap-1.5 text-[11px]">
                {[
                  ['ROC 領導', L(data.baseline.roc_leadership)],
                  ['後備動員', data.baseline.reserve_mobilized ? '已動員' : '未動員'],
                  ['彈藥', `${data.baseline.ammo_days} 天`],
                  ['燃料', `${data.baseline.fuel_days} 天`],
                  ['美日支援', L(data.baseline.us_support)],
                  ['PLA 奇襲', L(data.baseline.pla_surprise)],
                  ['PLA 領導', L(data.baseline.pla_leadership)],
                  ['季節', L(data.baseline.season)],
                ].map(([k, v]) => (
                  <span key={k} className="px-2 py-0.5 rounded bg-[var(--color-bg)] border border-[var(--color-border)]">
                    <span className="text-[var(--color-text-muted)]">{k} </span>
                    <span className="font-medium">{v}</span>
                  </span>
                ))}
              </div>
            )}
            <div className="text-[11px] text-[var(--color-text-muted)] mt-2">
              此基線刻意偏 PLA（弱 ROC、無美援、高奇襲），讓各打法的差異最明顯——故稱「示範」基線。
            </div>
          </div>

          {/* 各戰略結局分布 */}
          <div className="space-y-4">
            {data.results.map(r => (
              <div key={r.strategy} className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
                <div className="flex items-baseline justify-between mb-2">
                  <span className="font-bold">{STRAT_LABEL[r.strategy] || r.strategy}</span>
                  <span className="text-xs font-mono text-[var(--color-text-muted)]">
                    PLA 勝率 <span className="text-red-400">{(r.pla_win_rate * 100).toFixed(0)}%</span>
                    　ROC 守住 <span className="text-emerald-400">{(r.roc_win_rate * 100).toFixed(0)}%</span>
                    　平均 {r.mean_days} 天
                  </span>
                </div>
                <OutcomeBar outcomes={r.outcomes} total={data.num_runs} />
              </div>
            ))}
          </div>

          {/* 圖例 */}
          <div className="flex flex-wrap gap-3 text-xs text-[var(--color-text-muted)]">
            {usedOutcomes.map(k => (
              <span key={k} className="flex items-center gap-1.5">
                <span className="w-3 h-3 rounded-sm inline-block" style={{ backgroundColor: OUTCOME_META[k].color }} />
                {OUTCOME_META[k].label}
              </span>
            ))}
          </div>

          <div className="text-[11px] text-[var(--color-text-muted)] border-t border-[var(--color-border)] pt-3">
            這張圖就是引擎「戰略分化」的證據：不同戰略在同一基線下走出不同勝利路徑。改次數重跑，方向應一致。
          </div>
        </>
      )}
    </div>
  );
}
