import React from 'react';
import SimulationControl from '../../components/SimulationControl';
import PhaseTimeline from '../../components/v2/PhaseTimeline';

// 推演執行 —— 沿用第一版 SimulationControl，外加 CSIS 五階段時間軸。
export default function V2Simulation() {
  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">推演執行</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          逐回合模擬，對照 CSIS 封鎖戰役五階段時間軸
        </p>
      </div>

      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
        <h2 className="text-sm font-medium mb-3">戰役階段時間軸</h2>
        <PhaseTimeline />
      </div>

      <div>
        <h2 className="text-lg font-bold mb-4">模擬控制</h2>
        <SimulationControl />
      </div>
    </div>
  );
}
