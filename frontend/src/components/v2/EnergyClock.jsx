import React from 'react';
import { ENERGY_RESERVES } from '../../data/v2Campaign';

// 三條能源時鐘 —— CSIS 能源絞殺模型的視覺化。
// daysElapsed: 目前推演天數（用於計算剩餘）。未傳入時顯示初始滿格。
// 註：第一版引擎目前只有單一 fuel_reserve_days，三條分流為前端示意，逐日曲線待後端接入。
export default function EnergyClock({ daysElapsed = 0, placeholder = true }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium">能源儲備時鐘</h3>
        {placeholder && (
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-900/30 text-amber-400 border border-amber-700/40">
            示意 · 三條分流待後端
          </span>
        )}
      </div>
      {ENERGY_RESERVES.map((r) => {
        const remaining = Math.max(0, r.initialDays - daysElapsed);
        const pct = (remaining / r.initialDays) * 100;
        const depleted = remaining <= 0;
        return (
          <div key={r.id}>
            <div className="flex items-center justify-between text-xs mb-1">
              <span className="font-medium">{r.label}</span>
              <span className={depleted ? 'text-red-400 font-bold' : 'text-[var(--color-text-muted)] font-mono'}>
                {depleted ? '耗盡' : `剩 ${remaining} 天 / ${r.initialDays} 天`}
              </span>
            </div>
            <div className="h-2.5 rounded-full bg-[var(--color-border)] overflow-hidden">
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${pct}%`, backgroundColor: depleted ? '#ef4444' : r.color }}
              />
            </div>
            <div className="text-[11px] text-[var(--color-text-muted)] mt-1">{r.critItem}</div>
          </div>
        );
      })}
      <div className="text-[11px] text-[var(--color-text-muted)] border-t border-[var(--color-border)] pt-2">
        台灣能源對外依存度約 98%，封鎖戰役的核心勝負手是切斷補給、而非軍事佔領。
      </div>
    </div>
  );
}
