import React, { useState } from 'react';
import EnergyClock from '../../components/v2/EnergyClock';
import PhaseTimeline from '../../components/v2/PhaseTimeline';

// 封鎖儀表板 —— 封鎖戰役的核心面板：能源時鐘 + 封鎖覆蓋 + 補給送達 + 階段時間軸。
// 封鎖覆蓋% / 補給送達率為待後端接入的新機制（運力守恆 + 封鎖強度 state）。
function PlaceholderGauge({ label, value, unit, note, color }) {
  return (
    <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium">{label}</span>
        <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-900/30 text-amber-400 border border-amber-700/40">待後端</span>
      </div>
      <div className="mt-2 flex items-baseline gap-1">
        <span className="text-3xl font-bold" style={{ color }}>{value}</span>
        <span className="text-sm text-[var(--color-text-muted)]">{unit}</span>
      </div>
      <div className="h-2 rounded-full bg-[var(--color-border)] overflow-hidden mt-2">
        <div className="h-full rounded-full" style={{ width: `${value}%`, backgroundColor: color }} />
      </div>
      <div className="text-[11px] text-[var(--color-text-muted)] mt-2">{note}</div>
    </div>
  );
}

export default function V2Blockade() {
  // 時間滑桿：示意能源隨天數消耗（前端展示，非引擎輸出）
  const [day, setDay] = useState(0);

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">封鎖儀表板</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          封鎖戰役核心面板 · 能源絞殺 × 補給鎖 × 損耗政治意願
        </p>
      </div>

      {/* 時間滑桿 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
        <div className="flex items-center justify-between text-sm mb-2">
          <span className="font-medium">推演天數（示意）</span>
          <span className="font-mono text-emerald-400">D{day}</span>
        </div>
        <input
          type="range" min="0" max="120" value={day}
          onChange={(e) => setDay(Number(e.target.value))}
          className="w-full"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 能源時鐘（隨滑桿變化）*/}
        <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
          <EnergyClock daysElapsed={day} />
        </div>

        {/* 封鎖指標 */}
        <div className="space-y-4">
          <PlaceholderGauge label="封鎖覆蓋率" value={Math.min(95, 40 + day)} unit="%" color="#ef4444"
            note="封控半徑內被攔截商船比例。需新增封鎖強度 state。" />
          <PlaceholderGauge label="補給送達率" value={Math.max(15, 60 - Math.floor(day / 2))} unit="%" color="#0ea5e9"
            note="= f(護航艦存活, 封鎖強度)。需把固定 transport_capacity 改為運力/護航池（運力守恆）。" />
        </div>
      </div>

      {/* 損耗-政治意願（示意）*/}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-sm font-medium">損耗 → 政治意願</h2>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-900/30 text-amber-400 border border-amber-700/40">待後端</span>
        </div>
        <p className="text-xs text-[var(--color-text-muted)]">
          CSIS 核心因果：藍方損耗達閾值（如航母 2 艘、艦艇 20 艘）→ 國內政治壓力 → 放棄介入。
          需新增「損耗→撤離」判定，並列為敏感度第一級維度。對照第一版已有的 international_ceasefire / economic_surrender 勝負條件。
        </p>
      </div>

      {/* 階段時間軸 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
        <h2 className="text-sm font-medium mb-3">戰役階段時間軸</h2>
        <PhaseTimeline currentDay={day} />
      </div>
    </div>
  );
}
