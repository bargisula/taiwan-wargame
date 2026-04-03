import React, { useState } from 'react';

const ME_TABS = [
  { id: 'overview',    label: '戰場概覽',   icon: '🗺️',  wip: false },
  { id: 'simulation',  label: '戰役模擬',   icon: '▶️',  wip: true },
  { id: 'monte-carlo', label: '蒙地卡羅',   icon: '📊',  wip: true },
  { id: 'analysis',    label: '復盤分析',   icon: '📋',  wip: true },
  { id: 'iran-view',   label: '伊朗視角',   icon: '☪️',  wip: true },
  { id: 'methodology', label: '方法論',     icon: '📖',  wip: true },
];

function WipPlaceholder({ label }) {
  return (
    <div className="flex flex-col items-center justify-center py-24 text-center">
      <div className="text-4xl mb-4">🚧</div>
      <div className="text-slate-400 text-lg font-semibold mb-2">{label} 開發中</div>
      <div className="text-slate-600 text-sm">此功能已規劃，將於後續階段實作</div>
    </div>
  );
}

function OverviewTab() {
  const units_coalition = [
    { name: '美軍航母打擊群（福特號）', type: '⚓', region: '波斯灣' },
    { name: '美軍航母打擊群（林肯號）', type: '⚓', region: '阿拉伯海' },
    { name: '美空軍（烏代德基地）',     type: '✈️', region: '卡達' },
    { name: 'F-117 / B-2 隱形打擊',    type: '✈️', region: '迪哥加西亞' },
    { name: '第五艦隊（巴林）',         type: '⚓', region: '巴林' },
  ];
  const units_iran = [
    { name: 'IRGC 沙赫德無人機隊',     type: '🤖', region: '伊朗中部' },
    { name: 'IRGC 飛彈部隊',           type: '🚀', region: '伊朗西部' },
    { name: '伊朗海軍快艇群',          type: '⛵', region: '波斯灣' },
    { name: '防空系統（Bavar-373）',   type: '📡', region: '伊朗全境' },
  ];

  return (
    <div className="space-y-6">
      {/* 戰場說明 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          { label: '衝突背景', value: '美伊核設施打擊 2026', icon: '⚡' },
          { label: '戰場類型', value: '現實預測（CURRENT）', icon: '📡' },
          { label: '模擬狀態', value: '部分功能可用', icon: '🔧' },
        ].map(({ label, value, icon }) => (
          <div key={label} className="bg-slate-800/50 border border-slate-700 rounded-lg p-4">
            <div className="text-2xl mb-2">{icon}</div>
            <div className="text-xs text-slate-500 mb-1">{label}</div>
            <div className="text-sm font-semibold text-white">{value}</div>
          </div>
        ))}
      </div>

      {/* 雙方兵力 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-slate-800/40 border border-blue-900/50 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-blue-400 mb-3">🟦 美軍聯合部隊</h3>
          <div className="space-y-2">
            {units_coalition.map(u => (
              <div key={u.name} className="flex items-center gap-2 text-xs">
                <span>{u.type}</span>
                <span className="text-slate-300 flex-1">{u.name}</span>
                <span className="text-slate-500">{u.region}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="bg-slate-800/40 border border-red-900/50 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-red-400 mb-3">🟥 伊朗軍事力量</h3>
          <div className="space-y-2">
            {units_iran.map(u => (
              <div key={u.name} className="flex items-center gap-2 text-xs">
                <span>{u.type}</span>
                <span className="text-slate-300 flex-1">{u.name}</span>
                <span className="text-slate-500">{u.region}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 現有功能提示 */}
      <div className="bg-emerald-900/20 border border-emerald-700/40 rounded-lg p-4">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-emerald-400 font-semibold text-sm">✅ 現有功能</span>
        </div>
        <p className="text-xs text-slate-400">
          美伊戰鬥模擬已在「戰鬥模擬」頁面中可使用（選擇 ME_ 開頭情景）。
          本頁面將逐步整合為獨立的中東戰爭專屬介面，包含伊朗視角、荷姆茲機制分析等功能。
        </p>
      </div>
    </div>
  );
}

export default function MiddleEastPage() {
  const [activeTab, setActiveTab] = useState('overview');

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-4">
      {/* 頁首 */}
      <div className="flex items-center gap-3 border-b border-[var(--color-border)] pb-4">
        <span className="text-2xl">☪️</span>
        <div>
          <h1 className="text-xl font-bold text-white">中東戰爭</h1>
          <p className="text-sm text-slate-400">
            美伊衝突 2026 · 核設施打擊 · 荷姆茲海峽封鎖 · 現實預測模式
          </p>
        </div>
        <div className="ml-auto">
          <span className="px-2 py-1 text-xs bg-yellow-900/40 border border-yellow-700/50 text-yellow-400 rounded">
            部分開發中
          </span>
        </div>
      </div>

      {/* 子導覽 */}
      <div className="flex gap-1 border-b border-slate-800 pb-0">
        {ME_TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-1.5 px-3 py-2 text-sm rounded-t transition-colors relative ${
              activeTab === tab.id
                ? 'bg-slate-800 text-white border-b-2 border-orange-500'
                : 'text-slate-500 hover:text-slate-300 hover:bg-slate-800/40'
            }`}
          >
            <span>{tab.icon}</span>
            <span>{tab.label}</span>
            {tab.wip && (
              <span className="w-1.5 h-1.5 rounded-full bg-yellow-500 absolute top-1.5 right-1.5" />
            )}
          </button>
        ))}
      </div>

      {/* 內容區 */}
      <div className="pt-2">
        {activeTab === 'overview'    && <OverviewTab />}
        {activeTab !== 'overview'    && <WipPlaceholder label={ME_TABS.find(t => t.id === activeTab)?.label} />}
      </div>
    </div>
  );
}
