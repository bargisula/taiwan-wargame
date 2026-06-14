import React from 'react';
import { CSIS_PHASES, CSIS_MILESTONES } from '../../data/v2Campaign';

// CSIS 五階段戰役時間軸（D0–D140）+ 關鍵節點。
// currentDay: 若傳入本引擎模擬的 survival_days，會標出目前進度。
export default function PhaseTimeline({ currentDay = null }) {
  const totalDays = 140;
  return (
    <div className="space-y-4">
      {/* 階段條 */}
      <div className="flex rounded-lg overflow-hidden border border-[var(--color-border)]">
        {CSIS_PHASES.map((p, i) => (
          <div
            key={p.id}
            className={`flex-1 p-2 text-center ${i % 2 === 0 ? 'bg-[var(--color-surface)]' : 'bg-[var(--color-bg)]'}`}
            title={p.desc}
          >
            <div className="text-[10px] font-mono text-emerald-400">{p.range}</div>
            <div className="text-xs mt-0.5 leading-tight">{p.label}</div>
          </div>
        ))}
      </div>

      {/* 進度指標（若有本引擎結果）*/}
      {currentDay != null && (
        <div>
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-[var(--color-text-muted)]">本次推演進度</span>
            <span className="font-mono text-emerald-400">D{currentDay} / D{totalDays}</span>
          </div>
          <div className="h-2 rounded-full bg-[var(--color-border)] overflow-hidden">
            <div className="h-full bg-emerald-600 rounded-full" style={{ width: `${Math.min(100, (currentDay / totalDays) * 100)}%` }} />
          </div>
        </div>
      )}

      {/* CSIS 關鍵節點（基線對照）*/}
      <div>
        <div className="text-xs font-medium text-[var(--color-text-muted)] mb-2">
          CSIS 平均關鍵節點（基線對照，非本引擎輸出）
        </div>
        <div className="space-y-1.5">
          {CSIS_MILESTONES.map((m) => (
            <div key={m.day} className="flex items-start gap-2 text-xs">
              <span className="font-mono text-amber-400 shrink-0 w-9">D{m.day}</span>
              <span className="text-[var(--color-text-muted)]">{m.text}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
