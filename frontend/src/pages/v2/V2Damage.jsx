import React, { useState } from 'react';
import { DAMAGE_PARTIES, ESTABLISHMENT, CASUALTY_COEFF } from '../../data/v2Damage';

// 損害估算（A 層：裝備 + 人員）—— 四方損害表 + 編制表。
// 現況：示意數據（CSIS 基線）。待後端 MC 接入後以本引擎輸出 + Wilson CI 替換。
function fmtRange(r) {
  const val = r.low === r.high ? `${r.low}` : `${r.low}–${r.high}`;
  return `${val} ${r.unit}`;
}

export default function V2Damage() {
  const [showEstab, setShowEstab] = useState(false);

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">損害估算</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          A 層 · 裝備與人員損失 · 蒙地卡羅區間（對齊 CSIS 報告 3.1 / 3.2 損耗表）
        </p>
      </div>

      {/* 狀態橫幅 */}
      <div className="p-3 rounded-lg bg-amber-900/20 border border-amber-700/40 text-xs text-amber-300">
        <span className="font-bold">示意數據</span> · 目前為 CSIS 2025（26 組平均）基線 + 推估編制表。
        待後端 <code className="font-mono">monte_carlo.py</code> 接入「每場 unit_final × 編制表 → 跨場聚合 + CI」後，
        以本引擎輸出 drop-in 替換，區間將變為本模型的 95% 信賴區間。
      </div>

      {/* 四方損害表 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {DAMAGE_PARTIES.map((p) => (
          <div key={p.side} className="rounded-lg border border-[var(--color-border)] overflow-hidden">
            <div className="px-4 py-2.5 flex items-center gap-2 bg-[var(--color-surface)] border-b border-[var(--color-border)]">
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: p.color }} />
              <span className="font-bold">{p.side}</span>
            </div>
            <table className="w-full text-sm">
              <tbody>
                {p.rows.map((r) => (
                  <tr key={r.cat} className="border-t border-[var(--color-border)] first:border-t-0">
                    <td className="px-4 py-2 text-[var(--color-text-muted)]">{r.cat}</td>
                    <td className="px-4 py-2 text-right font-mono font-medium" style={{ color: r.pct ? '#f87171' : 'inherit' }}>
                      {fmtRange(r)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>

      {/* 換算方法 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg space-y-2">
        <h2 className="text-sm font-medium">換算方法（strength → 絕對損害）</h2>
        <div className="font-mono text-xs text-[var(--color-text-muted)] space-y-1">
          <div>裝備損失 = (1 − 最終 strength) × 編制裝備數</div>
          <div>人員傷亡 = 戰力損失 × 編制員額 × 傷亡係數（目前 {CASUALTY_COEFF}）</div>
        </div>
        <p className="text-[11px] text-[var(--color-text-muted)]">
          傷亡係數為假設：戰力損失 ≠ 全員傷亡。此係數應列入敏感度分析第一級維度。
          絕對數字的可信度取決於下方編制表——故每列標註來源等級。
        </p>
      </div>

      {/* 編制表（可摺疊）*/}
      <div className="rounded-lg border border-[var(--color-border)] overflow-hidden">
        <button onClick={() => setShowEstab(!showEstab)}
          className="w-full px-4 py-3 flex items-center justify-between bg-[var(--color-surface)] hover:bg-[var(--color-accent-dim)] transition-colors">
          <span className="text-sm font-medium">編制表（{ESTABLISHMENT.length} 類單位）</span>
          <span className="text-xs text-[var(--color-text-muted)]">{showEstab ? '收合 ▲' : '展開 ▼'}</span>
        </button>
        {showEstab && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-[var(--color-text-muted)] border-t border-[var(--color-border)]">
                  <th className="px-4 py-2 font-medium">單位</th>
                  <th className="px-4 py-2 font-medium">主戰裝備</th>
                  <th className="px-4 py-2 font-medium text-right">編制數</th>
                  <th className="px-4 py-2 font-medium text-right">員額</th>
                  <th className="px-4 py-2 font-medium">來源</th>
                </tr>
              </thead>
              <tbody>
                {ESTABLISHMENT.map((e) => (
                  <tr key={e.key} className="border-t border-[var(--color-border)]">
                    <td className="px-4 py-2 font-medium whitespace-nowrap">{e.label}</td>
                    <td className="px-4 py-2 text-[var(--color-text-muted)]">{e.equip}</td>
                    <td className="px-4 py-2 text-right font-mono">{e.equipCount ?? '—'}</td>
                    <td className="px-4 py-2 text-right font-mono">{e.personnel.toLocaleString()}</td>
                    <td className="px-4 py-2">
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-900/30 text-amber-400 border border-amber-700/40">
                        {e.source}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
