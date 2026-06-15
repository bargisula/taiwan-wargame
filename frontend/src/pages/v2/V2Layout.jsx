import React from 'react';
import { Outlet, NavLink } from 'react-router-dom';

// 台海延伸應用版殼層 —— 只呈現台海主線，沙漠風暴/中東/RL 留在實驗室 (/)。
const NAV = [
  { to: '/v2',             label: '戰役總覽', end: true },
  { to: '/v2/assess',      label: '現況評估' },
  { to: '/v2/scenarios',   label: '情境設定' },
  { to: '/v2/simulation',  label: '推演執行' },
  { to: '/v2/compare',     label: '戰略對比' },
  { to: '/v2/procurement', label: '採購評估' },
  { to: '/v2/monte-carlo', label: '蒙地卡羅' },
  { to: '/v2/sensitivity', label: '敏感度分析' },
  { to: '/v2/blockade',    label: '封鎖儀表板' },
  { to: '/v2/damage',      label: '損害估算' },
  { to: '/v2/intel',       label: '情報庫' },
  { to: '/v2/methodology', label: '方法論' },
];

function V2NavItem({ to, end, children }) {
  return (
    <NavLink to={to} end={end}
      className={({ isActive }) =>
        `px-3 py-1.5 rounded-md text-sm transition-colors ${isActive ? 'bg-emerald-600/20 text-emerald-400' : 'text-[var(--color-text-muted)] hover:text-white hover:bg-[var(--color-surface)]'}`
      }>{children}</NavLink>
  );
}

export default function V2Layout() {
  return (
    <div className="v2-theme min-h-screen flex flex-col">
      <div className="h-1 bg-gradient-to-r from-amber-500 via-amber-400 to-transparent" />
      <header className="border-b border-[var(--color-border)] bg-[var(--color-surface)]">
        <div className="max-w-6xl mx-auto px-4 flex items-center justify-between h-14">
          <div className="flex items-center gap-4">
            <NavLink to="/v2" end className="flex items-center gap-2 font-bold text-emerald-400 mr-4">
              <span className="text-lg">🇹🇼</span>
              <span className="hidden sm:inline">台海兵棋推演</span>
            </NavLink>
            <nav className="flex items-center gap-1">
              {NAV.map((n) => (
                <V2NavItem key={n.to} to={n.to} end={n.end}>{n.label}</V2NavItem>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-xs px-2 py-0.5 rounded bg-emerald-900/40 text-emerald-400 border border-emerald-600/30">延伸應用版</span>
            <NavLink to="/" className="text-xs text-[var(--color-text-muted)] hover:text-white transition-colors" title="返回完整實驗室（含沙漠風暴/中東/RL）">
              實驗室 →
            </NavLink>
          </div>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-[var(--color-border)] py-3 text-center text-xs text-[var(--color-text-muted)]">
        台海兵棋推演系統 · 延伸應用版 · 聚焦台海衝突量化分析
      </footer>
    </div>
  );
}
