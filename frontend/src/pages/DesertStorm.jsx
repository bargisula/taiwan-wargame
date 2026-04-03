import React, { useState } from 'react';
import DesertStormControl from '../components/DesertStormControl';
import DSOverview from '../components/DesertStorm/Overview';
import DSMonteCarlo from '../components/DesertStorm/MonteCarlo';

const TABS = [
  { id: 'overview',   label: '戰場概覽', icon: '🗺️',  done: true  },
  { id: 'simulation', label: '戰役模擬', icon: '⚔️',  done: true  },
  { id: 'montecarlo', label: '蒙地卡羅', icon: '🎲',  done: true  },
  { id: 'replay',     label: '復盤分析', icon: '📊',  done: false },
  { id: 'iraq',       label: '伊拉克視角', icon: '🔴', done: false },
  { id: 'method',     label: '方法論',   icon: '📐',  done: false },
];

function WipPlaceholder({ label }) {
  return (
    <div className="flex flex-col items-center justify-center py-24 text-slate-600 space-y-2">
      <span className="text-3xl">🚧</span>
      <div className="text-sm">{label} — 開發中</div>
    </div>
  );
}

export default function DesertStormPage() {
  const [activeTab, setActiveTab] = useState('overview');

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-0">

      {/* 頁首 */}
      <div className="flex items-center gap-3 border-b border-[var(--color-border)] pb-4 mb-0">
        <span className="text-2xl">🏜️</span>
        <div>
          <h1 className="text-xl font-bold text-white">沙漠風暴</h1>
          <p className="text-sm text-slate-400">
            Operation Desert Storm 1991 · 多國聯軍 vs 伊拉克 · 空戰38天 + 地面戰100小時
          </p>
        </div>
      </div>

      {/* 子導覽列 */}
      <div className="flex gap-0 border-b border-slate-700 mt-0 overflow-x-auto">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`relative px-4 py-2.5 text-xs font-medium transition-colors whitespace-nowrap ${
              activeTab === tab.id
                ? 'text-amber-400 border-b-2 border-amber-400 -mb-px'
                : 'text-slate-500 hover:text-slate-300'
            }`}
          >
            <span className="mr-1">{tab.icon}</span>
            {tab.label}
            {!tab.done && (
              <span className="ml-1 inline-block w-1.5 h-1.5 rounded-full bg-slate-600 align-middle" />
            )}
          </button>
        ))}
      </div>

      {/* 內容區 */}
      <div className="pt-5">
        {activeTab === 'overview'   && <DSOverview />}
        {activeTab === 'simulation' && <DesertStormControl />}
        {activeTab === 'montecarlo' && <DSMonteCarlo />}
        {activeTab === 'replay'     && <WipPlaceholder label="復盤分析" />}
        {activeTab === 'iraq'       && <WipPlaceholder label="伊拉克視角" />}
        {activeTab === 'method'     && <WipPlaceholder label="方法論" />}
      </div>

    </div>
  );
}
