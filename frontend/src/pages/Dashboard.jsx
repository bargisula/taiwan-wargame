import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import TaiwanMap from '../components/TaiwanMap';
import IslandChainMap from '../components/IslandChainMap';
import MiddleEastMap from '../components/MiddleEastMap';
import { useScenarios } from '../hooks/useScenarios';

// Units with well-spaced coordinates + stats for hover tooltip
const DEMO_UNITS = [
  // ROC 陸軍
  { unit_id:'roc_6',     name:'第6軍團',  side:'ROC', unit_type:'GROUND',      echelon:'DIVISION',  latitude:25.10, longitude:121.35, strength:0.90, morale:0.85, ammo:0.75 },
  { unit_id:'roc_10',    name:'第10軍團', side:'ROC', unit_type:'GROUND',      echelon:'DIVISION',  latitude:24.20, longitude:120.55, strength:0.85, morale:0.80, ammo:0.70 },
  { unit_id:'roc_8',     name:'第8軍團',  side:'ROC', unit_type:'GROUND',      echelon:'DIVISION',  latitude:22.65, longitude:120.35, strength:0.80, morale:0.75, ammo:0.65 },
  { unit_id:'roc_armor', name:'裝甲旅',   side:'ROC', unit_type:'ARMORED',     echelon:'BRIGADE',   latitude:24.75, longitude:121.05, strength:0.85, morale:0.82, ammo:0.80 },
  { unit_id:'roc_ad',    name:'防空旅',   side:'ROC', unit_type:'AIR_DEFENSE', echelon:'BRIGADE',   latitude:25.30, longitude:121.60, strength:0.80, morale:0.78, ammo:0.70 },
  { unit_id:'roc_air',   name:'空軍聯隊', side:'ROC', unit_type:'AIR',         echelon:'BRIGADE',   latitude:23.60, longitude:120.45, strength:0.75, morale:0.80, ammo:0.60 },
  { unit_id:'roc_arty',  name:'砲兵群',   side:'ROC', unit_type:'ARTILLERY',   echelon:'REGIMENT',  latitude:23.10, longitude:120.60, strength:0.80, morale:0.77, ammo:0.55 },
  { unit_id:'roc_eng',   name:'工兵群',   side:'ROC', unit_type:'ENGINEER',    echelon:'BATTALION', latitude:25.00, longitude:121.20, strength:0.70, morale:0.75, ammo:0.60 },
  // ROC 海軍
  { unit_id:'roc_f124',  name:'第124艦隊 (左營)',       side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:22.704, longitude:120.280, strength:0.80, morale:0.82, ammo:0.75 },
  { unit_id:'roc_f146',  name:'第146艦隊 (澎湖/馬公)',  side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:23.565, longitude:119.586, strength:0.75, morale:0.80, ammo:0.70 },
  { unit_id:'roc_f168',  name:'第168艦隊 (蘇澳)',       side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:24.600, longitude:121.851, strength:0.78, morale:0.81, ammo:0.72 },
  { unit_id:'roc_f131',  name:'第131艦隊 (基隆)',       side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:25.128, longitude:121.742, strength:0.82, morale:0.85, ammo:0.78 },
  { unit_id:'roc_sub',   name:'第256戰隊 (潛艦)',       side:'ROC', unit_type:'SUBMARINE',      echelon:'SQUADRON', latitude:22.550, longitude:120.180, strength:0.85, morale:0.88, ammo:0.80 },
  { unit_id:'roc_mine',  name:'第192艦隊 (佈雷)',       side:'ROC', unit_type:'NAVAL_MINELAYER', echelon:'FLEET',    latitude:22.850, longitude:120.380, strength:0.70, morale:0.78, ammo:0.65 },
  // PLA
  { unit_id:'pla_73',      name:'第73集團軍', side:'PLA', unit_type:'GROUND',      echelon:'DIVISION', latitude:25.80, longitude:119.80, strength:1.0, morale:0.90, ammo:1.0 },
  { unit_id:'pla_71',      name:'第71集團軍', side:'PLA', unit_type:'GROUND',      echelon:'DIVISION', latitude:24.00, longitude:119.00, strength:0.95, morale:0.88, ammo:1.0 },
  { unit_id:'pla_amph',    name:'兩棲師',     side:'PLA', unit_type:'AMPHIBIOUS',  echelon:'DIVISION', latitude:25.10, longitude:119.50, strength:0.90, morale:0.85, ammo:0.90 },
  { unit_id:'pla_airborne',name:'空降旅',     side:'PLA', unit_type:'GROUND',      echelon:'BRIGADE',  latitude:26.30, longitude:119.30, strength:0.85, morale:0.87, ammo:0.85 },
  { unit_id:'pla_air',     name:'空軍師',     side:'PLA', unit_type:'AIR',         echelon:'DIVISION', latitude:26.00, longitude:119.60, strength:0.95, morale:0.90, ammo:0.85 },
  { unit_id:'pla_missile', name:'火箭軍旅',   side:'PLA', unit_type:'MISSILE',     echelon:'BRIGADE',  latitude:23.00, longitude:118.60, strength:0.90, morale:0.92, ammo:0.80 },
  { unit_id:'pla_rocket',  name:'火箭炮團',   side:'PLA', unit_type:'ROCKET_ARTILLERY', echelon:'REGIMENT', latitude:25.50, longitude:119.00, strength:0.90, morale:0.88, ammo:0.90 },
];

const MAP_VIEWS = [
  { id: 'taiwan',        label: '台灣本島',   icon: '🏝', desc: '戰術層 · D3 精細投影' },
  { id: 'island-chain',  label: '第一島鏈',   icon: '🌏', desc: '戰略層 · 全域態勢' },
  { id: 'middle-east',   label: '中東戰爭',   icon: '🛢', desc: '美伊衝突 · 波斯灣態勢' },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const { scenarios, loading } = useScenarios();
  const [activeMap, setActiveMap] = useState('taiwan');

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          {/* Map view switcher */}
          <div className="flex items-center gap-2 mb-3">
            <h2 className="text-lg font-bold">作戰區域</h2>
            <div className="ml-auto flex gap-1 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-0.5">
              {MAP_VIEWS.map(v => (
                <button
                  key={v.id}
                  onClick={() => setActiveMap(v.id)}
                  title={v.desc}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium transition-all ${
                    activeMap === v.id
                      ? 'bg-emerald-900/60 text-emerald-400 border border-emerald-600/40'
                      : 'text-[var(--color-text-muted)] hover:text-white'
                  }`}
                >
                  <span>{v.icon}</span>
                  <span>{v.label}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Map render */}
          {activeMap === 'taiwan' && (
            <TaiwanMap interactive units={DEMO_UNITS} />
          )}
          {activeMap === 'island-chain' && (
            <IslandChainMap />
          )}
          {activeMap === 'middle-east' && (
            <MiddleEastMap />
          )}
        </div>

        <div className="space-y-4">
          <h2 className="text-lg font-bold">系統概覽</h2>
          <div className="grid grid-cols-2 gap-3">
            <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
              <div className="text-2xl font-bold text-emerald-400">{loading ? '...' : scenarios.length}</div>
              <div className="text-xs text-[var(--color-text-muted)] mt-1">已建立情境</div>
            </div>
            <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
              <div className="text-2xl font-bold text-blue-400">0</div>
              <div className="text-xs text-[var(--color-text-muted)] mt-1">模擬次數</div>
            </div>
            <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
              <div className="text-2xl font-bold text-purple-400">v3.5</div>
              <div className="text-xs text-[var(--color-text-muted)] mt-1">系統版本</div>
            </div>
            <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
              <div className="text-2xl font-bold text-amber-400">Phase 3.5</div>
              <div className="text-xs text-[var(--color-text-muted)] mt-1">進階分析</div>
            </div>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-medium text-[var(--color-text-muted)]">快速操作</h3>
            <button onClick={() => navigate('/scenarios/new')}
              className="w-full text-left px-4 py-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg hover:border-emerald-600/50 transition-colors">
              <div className="font-medium">＋ 建立新情境</div>
              <div className="text-xs text-[var(--color-text-muted)]">設定 ROC 準備度、PLA 策略、第三方支援</div>
            </button>
            <button onClick={() => navigate('/simulation')}
              className="w-full text-left px-4 py-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg hover:border-emerald-600/50 transition-colors">
              <div className="font-medium">▶ 開始模擬</div>
              <div className="text-xs text-[var(--color-text-muted)]">選擇情境並執行戰鬥模擬</div>
            </button>
            <button onClick={() => navigate('/scenarios')}
              className="w-full text-left px-4 py-3 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg hover:border-emerald-600/50 transition-colors">
              <div className="font-medium">📋 管理情境</div>
              <div className="text-xs text-[var(--color-text-muted)]">瀏覽、編輯、刪除已建立的情境</div>
            </button>
          </div>

          {scenarios.length > 0 && (
            <div>
              <h3 className="text-sm font-medium text-[var(--color-text-muted)] mb-2">最近情境</h3>
              <div className="space-y-1">
                {scenarios.slice(0, 3).map((s) => (
                  <div key={s.scenario_id}
                    onClick={() => navigate(`/scenarios/${s.scenario_id}/edit`)}
                    className="px-3 py-2 text-sm rounded-lg hover:bg-[var(--color-surface)] cursor-pointer transition-colors">
                    <span className="font-medium">{s.scenario_name}</span>
                    <span className="text-[var(--color-text-muted)] ml-2 text-xs">{s.scenario_id}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
