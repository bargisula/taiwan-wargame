import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import IslandChainMap from '../../components/IslandChainMap';
import CampaignModeSelector from '../../components/v2/CampaignModeSelector';
import EnergyClock from '../../components/v2/EnergyClock';
import { useScenarios } from '../../hooks/useScenarios';

// 台海延伸應用版 —— 戰役總覽。戰役模式切換 + 地圖 + 能源時鐘。
export default function V2Overview() {
  const navigate = useNavigate();
  const { scenarios, loading } = useScenarios();
  const [mode, setMode] = useState('BLOCKADE');

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">
      {/* 標題與定位 */}
      <div>
        <h1 className="text-xl font-bold">戰役總覽</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          台海衝突量化分析 · 多情境兵棋推演。戰爭高度多變，CSIS 2025「圍困與介入」僅為內建參考情境之一，非唯一框架。
        </p>
      </div>

      {/* 戰役模式切換 */}
      <div>
        <h2 className="text-sm font-medium text-[var(--color-text-muted)] mb-2">戰役模式</h2>
        <CampaignModeSelector value={mode} onChange={setMode} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 地圖 */}
        <div>
          <div className="flex items-center gap-2 mb-3">
            <h2 className="text-lg font-bold">作戰區域</h2>
            <span className="ml-auto text-xs px-2 py-1 rounded bg-emerald-900/60 text-emerald-400 border border-emerald-600/40">
              🌏 第一島鏈 · 戰略層
            </span>
          </div>
          <IslandChainMap />
        </div>

        {/* 右欄：能源時鐘 + 快速操作 */}
        <div className="space-y-4">
          <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
            <EnergyClock daysElapsed={0} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
              <div className="text-2xl font-bold text-emerald-400">{loading ? '...' : scenarios.length}</div>
              <div className="text-xs text-[var(--color-text-muted)] mt-1">已建立情境</div>
            </div>
            <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
              <div className="text-2xl font-bold text-amber-400">量化分析</div>
              <div className="text-xs text-[var(--color-text-muted)] mt-1">勝率分布 · 敏感度</div>
            </div>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-medium text-[var(--color-text-muted)]">快速操作</h3>
            <button onClick={() => navigate('/v2/scenarios/new')}
              className="w-full text-left px-4 py-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg hover:border-emerald-600/50 transition-colors">
              <div className="font-medium">＋ 建立新情境</div>
              <div className="text-xs text-[var(--color-text-muted)]">設定 ROC 準備度、PLA 策略、第三方支援</div>
            </button>
            <button onClick={() => navigate('/v2/simulation')}
              className="w-full text-left px-4 py-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg hover:border-emerald-600/50 transition-colors">
              <div className="font-medium">▶ 推演執行</div>
              <div className="text-xs text-[var(--color-text-muted)]">選擇情境並執行逐回合模擬</div>
            </button>
            <button onClick={() => navigate('/v2/sensitivity')}
              className="w-full text-left px-4 py-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg hover:border-emerald-600/50 transition-colors">
              <div className="font-medium">📊 敏感度分析</div>
              <div className="text-xs text-[var(--color-text-muted)]">CSIS 式變量表 · 兩層蒙地卡羅</div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
