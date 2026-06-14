// 損害估算 —— 編制表 + 損害數據（A 層：裝備 + 人員）。
// 現況：前端示意。數字為「推估」+ CSIS 2025 報告基線，待後端 monte_carlo.py 接入後以本引擎
//       MC 輸出（每場 unit_final × 編制表 → 跨場聚合 + Wilson 風格 CI）drop-in 替換。
// 換算：裝備損失 = (1 − 最終strength) × 編制數；人員傷亡 = 戰力損失 × 編制員額 × CASUALTY_COEFF。

// 傷亡係數：戰力損失 ≠ 人員傷亡（受損單位非全員傷亡）。假設值，列入敏感度。
export const CASUALTY_COEFF = 0.35;

// ── 編制表（每單位類型/階級 → 主戰裝備數 + 員額）──────────────────────────
// source：目前全為「推估」。待讀 國防情報特刊第40期 / 共軍攻台兩棲戰力 PDF 後改「公開資料」。
export const ESTABLISHMENT = [
  { key: 'NAVAL/FLEET',            label: '艦隊',     equip: '驅逐艦/巡防艦', equipCount: 6,   personnel: 1800,  source: '推估' },
  { key: 'SUBMARINE/SQUADRON',     label: '潛艦戰隊', equip: '潛艦',         equipCount: 4,   personnel: 300,   source: '推估' },
  { key: 'NAVAL_MINELAYER/FLEET',  label: '佈雷艦隊', equip: '佈雷艦',       equipCount: 4,   personnel: 600,   source: '推估' },
  { key: 'AIR/BRIGADE',            label: '空軍聯隊', equip: '戰機',         equipCount: 24,  personnel: 1500,  source: '推估' },
  { key: 'AIR/DIVISION',           label: '空軍師',   equip: '戰機',         equipCount: 48,  personnel: 3000,  source: '推估' },
  { key: 'AIR_DEFENSE/BRIGADE',    label: '防空旅',   equip: '防空發射車',   equipCount: 16,  personnel: 1200,  source: '推估' },
  { key: 'GROUND/DIVISION',        label: '軍團/集團軍', equip: '裝甲/火砲',  equipCount: null, personnel: 10000, source: '推估' },
  { key: 'ARMORED/BRIGADE',        label: '裝甲旅',   equip: '主戰車',       equipCount: 100, personnel: 3000,  source: '推估' },
  { key: 'ARTILLERY/REGIMENT',     label: '砲兵群',   equip: '火砲',         equipCount: 36,  personnel: 1500,  source: '推估' },
  { key: 'ENGINEER/BATTALION',     label: '工兵群',   equip: '—',           equipCount: null, personnel: 600,   source: '推估' },
  { key: 'AMPHIBIOUS/DIVISION',    label: '兩棲師',   equip: '兩棲載具',     equipCount: 120, personnel: 8000,  source: '推估' },
  { key: 'MISSILE/BRIGADE',        label: '火箭軍旅', equip: '飛彈發射車',   equipCount: 12,  personnel: 1200,  source: '推估' },
  { key: 'ROCKET_ARTILLERY/REGIMENT', label: '火箭炮團', equip: '火箭炮',    equipCount: 24,  personnel: 1500,  source: '推估' },
];

// ── 損害數據（四方）——CSIS 2025 報告 26 組平均，作示意基線 ───────────────
// value：{ low, high, unit }；單一值時 low===high。pct=true 表示百分比損毀率。
export const DAMAGE_PARTIES = [
  {
    side: '紅 · 解放軍', color: '#ef4444',
    rows: [
      { cat: '驅逐艦 / 巡防艦', low: 8,    high: 12,   unit: '艘' },
      { cat: '潛艦',           low: 2,    high: 3,    unit: '艘' },
      { cat: '戰機',           low: 60,   high: 80,   unit: '架' },
      { cat: '飛彈消耗',       low: 60,   high: 60,   unit: '%', pct: true },
      { cat: '人員傷亡',       low: 3000, high: 5000, unit: '人' },
    ],
  },
  {
    side: '藍 · 美軍', color: '#3b82f6',
    rows: [
      { cat: '航空母艦',       low: 2,     high: 2,     unit: '艘' },
      { cat: '巡洋 / 驅逐艦',  low: 15,    high: 25,    unit: '艘' },
      { cat: '艦載機',         low: 160,   high: 200,   unit: '架' },
      { cat: '戰術戰機',       low: 200,   high: 300,   unit: '架' },
      { cat: '人員傷亡',       low: 8000,  high: 12000, unit: '人' },
      { cat: '沖繩基地損毀',   low: 80,    high: 80,    unit: '%', pct: true },
    ],
  },
  {
    side: '藍 · 台軍', color: '#10b981',
    rows: [
      { cat: '防空陣地損毀',   low: 90,  high: 90,  unit: '%', pct: true },
      { cat: '主力艦艇',       low: 90,  high: 100, unit: '%', pct: true },
      { cat: '戰機損毀',       low: 80,  high: 80,  unit: '%', pct: true },
      { cat: 'GDP 損失',       low: 60,  high: 60,  unit: '%', pct: true },
    ],
  },
  {
    side: '藍 · 日本（有限介入）', color: '#f59e0b',
    rows: [
      { cat: '主力護衛艦',     low: 26,   high: 26,   unit: '艘' },
      { cat: '戰機',           low: 100,  high: 120,  unit: '架' },
      { cat: '人員傷亡',       low: 4662, high: 4662, unit: '人' },
      { cat: '經濟損失',       low: 3000, high: 3000, unit: '億美元' },
    ],
  },
];
