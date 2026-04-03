/**
 * DS Overview — 沙漠風暴戰場概覽
 * 靜態資訊：歷史背景、OOB摘要、時間軸、地圖
 */
import React, { useState } from 'react';
import DSGeoMap from './DSGeoMap';

const COALITION = [
  { id: 'US_VII_CORPS',   name: '第7軍裝甲部隊',     type: 'ARMOR',    icon: '🛡️', strength: 0.95, region: '沙烏地北部', note: 'M1A1×2,000' },
  { id: 'US_XVIII_CORPS', name: '第18空降軍',         type: 'AIRBORNE', icon: '🪂', strength: 0.90, region: '沙烏地西部', note: '第82/101師' },
  { id: 'US_MARINES',     name: '海軍陸戰隊',         type: 'INFANTRY', icon: '👤', strength: 0.88, region: '沙烏地東北', note: '正面佯攻' },
  { id: 'UK_1ST_ARMOR',   name: '英軍第1裝甲師',     type: 'ARMOR',    icon: '🛡️', strength: 0.88, region: '沙烏地東北', note: 'Challenger×200' },
  { id: 'FR_6TH_ARMOR',   name: '法軍第6輕裝甲師',   type: 'ARMOR',    icon: '🛡️', strength: 0.82, region: '沙烏地西翼', note: '最外翼掩護' },
  { id: 'EG_2ND_CORPS',   name: '埃及第2軍',         type: 'INFANTRY', icon: '👤', strength: 0.75, region: '沙烏地北部', note: '中路推進' },
  { id: 'US_GULF_FLEET',  name: '波斯灣艦隊',         type: 'NAVAL',    icon: '⚓', strength: 0.92, region: '波斯灣',   note: '戰斧來源' },
  { id: 'US_USAF_SAUDI',  name: 'USAF（達蘭）',      type: 'AIR',      icon: '✈️', strength: 0.95, region: '達蘭',    note: 'F-15/F-16/A-10' },
  { id: 'US_F117',        name: 'F-117 隱形中隊',    type: 'AIR',      icon: '✈️', strength: 0.90, region: '達蘭',    note: '首波穿透防空' },
  { id: 'US_B52',         name: 'B-52 轟炸機',       type: 'AIR',      icon: '✈️', strength: 0.88, region: '迪哥加西亞', note: '地毯轟炸' },
];

const IRAQ = [
  { id: 'IQ_RGFC_NORTH',  name: '共和國衛隊（北科威特）', type: 'ARMOR',      icon: '🛡️', strength: 0.85, region: '科威特北部', note: 'T-72精銳' },
  { id: 'IQ_KUWAIT_OCC',  name: '科威特占領軍',           type: 'INFANTRY',   icon: '👤', strength: 0.65, region: '科威特城',  note: '士氣低落' },
  { id: 'IQ_BASRA_DEF',   name: '巴士拉防衛部隊',         type: 'INFANTRY',   icon: '👤', strength: 0.70, region: '巴士拉',   note: '後備支援' },
  { id: 'IQ_AD_NETWORK',  name: '防空系統（SA-2/3/6）',  type: 'AIR_DEFENSE',icon: '📡', strength: 0.72, region: '伊拉克全境', note: '攔截率5%' },
  { id: 'IQ_SCUD_WEST',   name: 'Scud飛彈部隊',           type: 'MISSILE',    icon: '🚀', strength: 0.80, region: '伊拉克西部', note: '射程650km' },
];

const TIMELINE = [
  { date: '1991/1/17', label: '空戰開始', detail: 'F-117首波打擊巴格達，戰斧齊射', phase: 'AIR' },
  { date: '1991/1/18', label: 'Scud首度打擊以色列', detail: '政治壓力開始累積', phase: 'AIR' },
  { date: '1991/2/10', label: 'B-52開始地毯轟炸共和衛隊', detail: '共衛戰力持續削弱', phase: 'AIR' },
  { date: '1991/2/24', label: '地面戰開始', detail: '「左勾拳」迂迴，四路並進', phase: 'GROUND' },
  { date: '1991/2/26', label: '73 Easting 戰鬥', detail: '第2裝甲騎兵團重創共和衛隊', phase: 'GROUND' },
  { date: '1991/2/27', label: 'Medina Ridge 決戰', detail: '第1裝甲師對決共和衛隊精銳', phase: 'GROUND' },
  { date: '1991/2/28', label: 'Bush宣布停火', detail: '100小時地面戰結束，部分RGFC逃脫', phase: 'GROUND' },
];

const FACILITIES = [
  { id: 'IQ_BAGHDAD_C2',    name: '巴格達指揮中心',       priority: 'T1', hardness: 0.70 },
  { id: 'IQ_AD_NETWORK',    name: '防空雷達網',           priority: 'T1', hardness: 0.50 },
  { id: 'IQ_SCUD_WEST',     name: 'Scud發射陣地',         priority: 'T1', hardness: 0.40 },
  { id: 'IQ_LOGISTICS',     name: '後勤補給樞紐',         priority: 'T2', hardness: 0.35 },
  { id: 'IQ_RGFC_POSITIONS',name: '共和國衛隊集結區',     priority: 'T2', hardness: 0.55 },
  { id: 'IQ_KUWAIT_OCC',    name: '科威特城占領軍',       priority: 'T2', hardness: 0.30 },
  { id: 'IQ_BASRA_BRIDGES', name: '巴士拉橋梁群',         priority: 'T3', hardness: 0.35 },
  { id: 'IQ_AIRBASE_NET',   name: '伊拉克空軍基地群',     priority: 'T3', hardness: 0.45 },
];

function StrengthBar({ value, side }) {
  const color = side === 'coalition'
    ? (value > 0.7 ? 'bg-blue-500' : value > 0.4 ? 'bg-blue-700' : 'bg-slate-600')
    : (value > 0.7 ? 'bg-red-500'  : value > 0.4 ? 'bg-red-700'  : 'bg-slate-600');
  return (
    <div className="w-16 h-1.5 bg-slate-700 rounded overflow-hidden">
      <div className={`h-full ${color}`} style={{ width: `${value * 100}%` }} />
    </div>
  );
}

export default function DSOverview() {
  const [oobSide, setOobSide] = useState('coalition');

  return (
    <div className="space-y-6">

      {/* 戰役統計卡片 */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          { label: '戰役類型',   value: '歷史復盤',       sub: 'HISTORICAL',        color: 'text-amber-400' },
          { label: '空戰時長',   value: '38天',            sub: '1/17–2/24',         color: 'text-sky-400' },
          { label: '地面戰',     value: '100小時',         sub: '~96小時實際',       color: 'text-orange-400' },
          { label: '聯軍總兵力', value: '~930,000人',      sub: '28個國家',          color: 'text-emerald-400' },
        ].map(({ label, value, sub, color }) => (
          <div key={label} className="bg-slate-800/50 border border-slate-700 rounded-lg p-3">
            <div className="text-xs text-slate-500 mb-1">{label}</div>
            <div className={`text-base font-bold ${color}`}>{value}</div>
            <div className="text-xs text-slate-600 mt-0.5">{sub}</div>
          </div>
        ))}
      </div>

      {/* 地圖（無模擬結果，只顯示初始部署） */}
      <div>
        <h3 className="text-sm font-semibold text-slate-300 mb-2">初始部署態勢</h3>
        <DSGeoMap result={null} groundProgress={0} />
      </div>

      {/* OOB 表格 */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-slate-300">兵力序列（OOB）</h3>
          <div className="flex gap-1">
            {[['coalition', '🟦 聯軍'], ['iraq', '🟥 伊拉克']].map(([id, label]) => (
              <button key={id} onClick={() => setOobSide(id)}
                className={`px-3 py-1 text-xs rounded transition-colors ${
                  oobSide === id
                    ? (id === 'coalition' ? 'bg-blue-900/60 text-blue-300' : 'bg-red-900/60 text-red-300')
                    : 'text-slate-500 hover:text-slate-300'
                }`}>
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-slate-500 border-b border-slate-700">
                <th className="text-left py-1.5 pr-3">單位</th>
                <th className="text-center py-1.5 px-2">兵種</th>
                <th className="text-left py-1.5 px-2">部署地</th>
                <th className="text-left py-1.5 px-2">備註</th>
                <th className="text-right py-1.5 pl-2">初始戰力</th>
              </tr>
            </thead>
            <tbody>
              {(oobSide === 'coalition' ? COALITION : IRAQ).map(u => (
                <tr key={u.id} className="border-b border-slate-800/50 hover:bg-slate-800/30">
                  <td className="py-1.5 pr-3 text-slate-200">{u.name}</td>
                  <td className="py-1.5 px-2 text-center">{u.icon}</td>
                  <td className="py-1.5 px-2 text-slate-400">{u.region}</td>
                  <td className="py-1.5 px-2 text-slate-500">{u.note}</td>
                  <td className="py-1.5 pl-2">
                    <div className="flex items-center gap-2 justify-end">
                      <StrengthBar value={u.strength} side={oobSide} />
                      <span className="text-slate-400 font-mono w-8 text-right">
                        {Math.round(u.strength * 100)}%
                      </span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 目標設施 */}
      <div>
        <h3 className="text-sm font-semibold text-slate-300 mb-3">伊拉克目標設施</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
          {FACILITIES.map(f => (
            <div key={f.id}
              className="bg-slate-800/40 border border-slate-700/50 rounded p-2.5 space-y-1">
              <div className="flex items-center justify-between">
                <span className={`text-xs px-1.5 py-0.5 rounded font-mono ${
                  f.priority === 'T1' ? 'bg-red-900/60 text-red-300' :
                  f.priority === 'T2' ? 'bg-orange-900/60 text-orange-300' :
                  'bg-slate-700 text-slate-400'}`}>
                  {f.priority}
                </span>
                <span className="text-xs text-slate-500">硬化 {Math.round(f.hardness * 100)}%</span>
              </div>
              <div className="text-xs text-slate-200 font-medium">{f.name}</div>
            </div>
          ))}
        </div>
      </div>

      {/* 歷史時間軸 */}
      <div>
        <h3 className="text-sm font-semibold text-slate-300 mb-3">戰役時間軸</h3>
        <div className="relative">
          <div className="absolute left-[72px] top-0 bottom-0 w-px bg-slate-700" />
          <div className="space-y-3">
            {TIMELINE.map((e, i) => (
              <div key={i} className="flex gap-3 items-start">
                <div className="text-xs text-slate-500 font-mono w-[68px] shrink-0 pt-0.5 text-right">
                  {e.date.slice(5)}
                </div>
                <div className={`w-2 h-2 rounded-full mt-1.5 shrink-0 z-10 ${
                  e.phase === 'GROUND' ? 'bg-amber-500' : 'bg-sky-500'}`} />
                <div>
                  <div className="text-xs font-semibold text-slate-200">{e.label}</div>
                  <div className="text-xs text-slate-500">{e.detail}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
        <div className="flex gap-4 mt-3 text-xs text-slate-500">
          <span><span className="inline-block w-2 h-2 rounded-full bg-sky-500 mr-1" />空戰階段</span>
          <span><span className="inline-block w-2 h-2 rounded-full bg-amber-500 mr-1" />地面戰階段</span>
        </div>
      </div>

    </div>
  );
}
