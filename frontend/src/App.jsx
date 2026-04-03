import React from 'react';
import { Routes, Route, NavLink } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import ScenariosPage from './pages/Scenarios';
import ScenarioEditorPage from './pages/ScenarioEditor';
import SimulationPage from './pages/Simulation';
import MonteCarloPage from './pages/MonteCarlo';
import AnalysisPage from './pages/Analysis';
import MethodologyPage from './pages/Methodology';
import IntelDatabasePage from './pages/IntelDatabase';
import DesertStormPage from './pages/DesertStorm';
import GroundCombatPage from './pages/GroundCombat';
import MiddleEastPage from './pages/MiddleEast';
import RLPage from './pages/RL';

function NavItem({ to, children }) {
  return (
    <NavLink to={to}
      className={({ isActive }) =>
        `px-3 py-1.5 rounded-md text-sm transition-colors ${isActive ? 'bg-emerald-600/20 text-emerald-400' : 'text-[var(--color-text-muted)] hover:text-white hover:bg-[var(--color-surface)]'}`
      }>{children}</NavLink>
  );
}

export default function App() {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-[var(--color-border)] bg-[var(--color-surface)]">
        <div className="max-w-6xl mx-auto px-4 flex items-center justify-between h-14">
          <div className="flex items-center gap-4">
            <NavLink to="/" className="flex items-center gap-2 font-bold text-emerald-400 mr-4">
              <span className="text-lg">⚔️</span>
              <span className="hidden sm:inline">台海兵棋推演</span>
            </NavLink>
            <nav className="flex items-center gap-1">
              <NavItem to="/">首頁</NavItem>
              <NavItem to="/scenarios">情境管理</NavItem>
              <NavItem to="/simulation">戰鬥模擬</NavItem>
              <NavItem to="/monte-carlo">蒙地卡羅</NavItem>
              <NavItem to="/analysis">進階分析</NavItem>
              <NavItem to="/intel">情報庫</NavItem>
              <NavItem to="/desert-storm">沙漠風暴</NavItem>
              <NavItem to="/ground-combat">地面作戰</NavItem>
              <NavItem to="/middle-east">中東戰場</NavItem>
              <NavItem to="/rl">強化學習</NavItem>
              <NavItem to="/methodology">方法論</NavItem>
            </nav>
          </div>
          <div className="text-xs text-[var(--color-text-muted)] font-mono">Phase 3.5 · v3.5</div>
        </div>
      </header>
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/scenarios" element={<ScenariosPage />} />
          <Route path="/scenarios/new" element={<ScenarioEditorPage />} />
          <Route path="/scenarios/:scenarioId/edit" element={<ScenarioEditorPage />} />
          <Route path="/simulation" element={<SimulationPage />} />
          <Route path="/monte-carlo" element={<MonteCarloPage />} />
          <Route path="/analysis" element={<AnalysisPage />} />
          <Route path="/intel" element={<IntelDatabasePage />} />
          <Route path="/desert-storm" element={<DesertStormPage />} />
          <Route path="/ground-combat" element={<GroundCombatPage />} />
          <Route path="/middle-east" element={<MiddleEastPage />} />
          <Route path="/rl" element={<RLPage />} />
          <Route path="/methodology" element={<MethodologyPage />} />
        </Routes>
      </main>
      <footer className="border-t border-[var(--color-border)] py-3 text-center text-xs text-[var(--color-text-muted)]">
        台海兵棋推演系統 · Phase 3.5: 進階分析 · 2026
      </footer>
    </div>
  );
}
