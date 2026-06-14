// 台海 V2（延伸應用版）—— 戰役模式、CSIS 階段、能源、變量等共用設定。
// 來源：第一版 pla_initial.strategy + CSIS《台海圍困與介入：2025 兵棋推演評估報告》方法論。
// 註：CSIS 報告的「結論」帶立場，本工具只借其變量結構與判定指標，結論交由敏感度分析浮動呈現。

// ── 四種戰役模式（對應第一版 pla_initial.strategy）──────────────────────
export const CAMPAIGN_MODES = [
  {
    id: 'BLOCKADE',
    label: '封鎖',
    icon: '⛓',
    tag: 'CSIS 參考',
    summary: '能源絞殺 + 海空封控，切斷對外通道迫使談判',
    coreMetric: '能源耗盡時間 / 封鎖週期',
    note: 'CSIS 2025 報告以此為主場景，本工具收為內建參考情境之一——但封鎖只是諸多打法之一，非唯一解。決勝不在軍事佔領，而在台灣 98% 能源對外依存的軟肋。',
  },
  {
    id: 'AMPHIBIOUS_ASSAULT',
    label: '兩棲突擊',
    icon: '🌊',
    summary: '直接登陸搶灘，奪取港口與灘頭',
    coreMetric: '灘頭佔領率 / 補給持續',
    note: '專家審視提醒：上岸相對容易，真正決勝在向內陸突破與持續補給。',
  },
  {
    id: 'MISSILE_COERCION',
    label: '飛彈脅迫',
    icon: '🎯',
    summary: '飽和飛彈打擊 + 精準斬首，癱瘓指揮與防空',
    coreMetric: '指揮中斷分數 / 防空損毀率',
    note: '對應第一版 political_collapse（斬首政治瓦解）判定。',
  },
  {
    id: 'HYBRID',
    label: '混合作戰',
    icon: '🔀',
    summary: '封鎖 + 登陸並行，邊鎖邊推',
    coreMetric: '綜合（能源 + 灘頭 + 損耗）',
    note: 'CSIS 報告自承的局限之一：真實統一戰爭較可能封鎖與登陸並行，而非純封鎖。',
  },
];

// ── CSIS 五階段時間軸（D0–D140）─────────────────────────────────────────
export const CSIS_PHASES = [
  { id: 1, range: 'D0–D7',    label: '突襲與封鎖啟動', desc: '飛彈打擊防空/指揮/港口，海空封控展開' },
  { id: 2, range: 'D8–D30',   label: '封鎖強化與藍方集結', desc: '封鎖擴至 200 海里，美日航母/護航集結' },
  { id: 3, range: 'D31–D90',  label: '破封與反破封', desc: '反艦打航母、無人機打船團 vs 護航突破' },
  { id: 4, range: 'D91–D120', label: '消耗與談判', desc: '損耗評估、心理戰、提出談判條件' },
  { id: 5, range: 'D121–D140',label: '戰後評估', desc: '統計損耗、平民傷亡、戰略得失' },
];

// CSIS 平均關鍵時間節點（示意基線，非本引擎輸出）
export const CSIS_MILESTONES = [
  { day: 3,   text: '台軍防空損毀 50%，港口基本癱瘓' },
  { day: 10,  text: '天然氣耗盡，工業停產' },
  { day: 30,  text: '煤炭耗盡，電力降至 30%，大規模停電' },
  { day: 60,  text: '藍方艦損達 30 艘，補給送達率僅 15%' },
  { day: 90,  text: '藍方評估損耗過高，開始尋求談判' },
  { day: 120, text: '雙方簽署停火，紅方保留部分封鎖' },
];

// ── 三條能源時鐘（CSIS：台灣能源對外依存 98%）──────────────────────────
// 注意：第一版引擎目前只有單一 fuel_reserve_days；三條分流為前端示意，待後端拆分接入。
export const ENERGY_RESERVES = [
  { id: 'gas',  label: '天然氣', initialDays: 10, color: '#f59e0b', critItem: '燃氣發電 → 民用限量' },
  { id: 'coal', label: '煤炭',   initialDays: 30, color: '#64748b', critItem: '火力發電 → 分區停電' },
  { id: 'oil',  label: '石油',   initialDays: 90, color: '#0ea5e9', critItem: '運輸/備援 → 緩衝最久' },
];

// ── CSIS 變量敏感度（5 組關鍵變量）───────────────────────────────────────
// 「核心結果」欄為 CSIS 報告數值，作為對照基線；本工具的 sensitivity_analyzer 接入後以本引擎輸出替換。
export const CSIS_VARIABLES = [
  { variable: '日本角色',   adjust: '中立默許 → 全面參戰', csisResult: '日方艦損 40+、戰機 200+、人員逾萬，本土經濟癱瘓；戰局仍難改' },
  { variable: '美軍集結速度', adjust: '7 天 → 3 天',        csisResult: '補給送達 +20%，能源耗盡延 15 天，但美艦損毀 +10%' },
  { variable: '紅方導彈庫存', adjust: '+50%',              csisResult: '藍方航母損增至 3 艘，沖繩基地全癱，封鎖縮至 60 天' },
  { variable: 'ROC 防空',    adjust: '增天弓-3',           csisResult: '紅方命中率 -15%，封鎖延後 3 天，能源耗盡無明顯變化' },
  { variable: '國際援助',    adjust: '加歐盟/澳物資',       csisResult: '船團規模擴大但紅方打擊延伸，外籍船額外損 10 艘，效果有限' },
];
