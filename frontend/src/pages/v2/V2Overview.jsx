import React from 'react';

// 起始態勢板（白底黃框）—— 輸入面：一眼看雙方起始兵力 + 條件。
// 步驟 1：靜態版（數據先寫死，版面+配色定下來後再接真資料 + 內嵌蒙地卡羅 + Groq 對話框）。

const PLA = [
  ['海軍打擊群', '2 群 · 055 / 052D'],
  ['航母戰鬥群', '2 · 山東 / 福建'],
  ['兩棲運輸群', '075×3 · 071×8'],
  ['火箭軍', 'DF-15 / 16 / 17 / 26'],
  ['潛艦群', '2 · 093 核潛 / 039A'],
  ['空軍', '殲-20 / 殲-16 師'],
];
const ROC = [
  ['海軍艦隊', '4 · 基隆 / 成功 / 康定'],
  ['潛艦戰隊', '海鯤 / 劍龍'],
  ['空軍聯隊', 'F-16V / IDF'],
  ['防空', '愛國者 / 天弓'],
  ['岸置反艦', '2 · 雄風 / 魚叉'],
  ['陸軍', '3 軍團 + 裝甲旅'],
];
const CONDITIONS = [
  ['美日支援', '中度'], ['季節', '春'], ['颱風機率', '15%'],
  ['奇襲', '低'], ['國際制裁', '無'], ['PLA 戰略', '兩棲突擊'],
];

function ForceList({ items, accent }) {
  return (
    <div className="space-y-2">
      {items.map(([name, detail]) => (
        <div key={name} className="flex items-baseline justify-between border-b border-slate-100 pb-1.5">
          <span className="text-sm font-semibold text-slate-700">{name}</span>
          <span className="text-[11px] text-slate-500 text-right ml-2">{detail}</span>
        </div>
      ))}
      <div className="flex items-center gap-2 pt-1">
        <span className="text-[11px] text-slate-400">火力指標</span>
        <span className="text-xs font-bold" style={{ color: accent }}>{accent === '#dc2626' ? '高' : '中'}</span>
      </div>
    </div>
  );
}

// 淺色態勢示意圖：中國大陸（左）｜台灣海峽｜台灣（中）｜第一島鏈弧
function StraitSchematic() {
  return (
    <svg viewBox="0 0 320 440" className="w-full h-auto" role="img" aria-label="台海與第一島鏈態勢示意">
      {/* 第一島鏈弧（虛線，日本→沖繩→台灣→菲律賓） */}
      <path d="M250,20 C300,110 300,330 270,420" fill="none" stroke="#f59e0b" strokeWidth="2.5" strokeDasharray="6 5" opacity="0.8" />
      <text x="296" y="230" fontSize="11" fill="#b45309" transform="rotate(90 296 230)" textAnchor="middle">第一島鏈</text>
      {[['沖繩', 268, 70], ['台灣', 250, 220], ['菲律賓', 262, 400]].map(([l, x, y]) => (
        <circle key={l} cx={x} cy={y} r="3.5" fill="#f59e0b" />
      ))}

      {/* 中國大陸（左） */}
      <path d="M0,40 L120,30 C150,70 130,130 150,180 C135,240 160,300 130,360 L100,420 L0,420 Z"
            fill="#fde2e2" stroke="#dc2626" strokeWidth="1.5" />
      <text x="48" y="230" fontSize="14" fontWeight="700" fill="#b91c1c">中國大陸</text>

      {/* 台灣海峽 + 威脅軸線 */}
      <text x="170" y="120" fontSize="10" fill="#64748b" textAnchor="middle">台灣海峽</text>
      {[170, 210, 250].map((y) => (
        <g key={y}>
          <line x1="150" y1={y} x2="195" y2={y} stroke="#ef4444" strokeWidth="1.5" opacity="0.55" />
          <path d={`M195,${y} l-6,-3 l0,6 Z`} fill="#ef4444" opacity="0.55" />
        </g>
      ))}

      {/* 台灣（中央，高亮） */}
      <path d="M205,150 C222,162 226,200 220,240 C214,272 204,290 194,286 C188,250 186,200 192,162 Z"
            fill="#d1fae5" stroke="#059669" strokeWidth="2" />
      <text x="206" y="216" fontSize="13" fontWeight="700" fill="#047857">台灣</text>
    </svg>
  );
}

export default function V2Overview() {
  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <div className="bg-white border-2 border-amber-400 rounded-2xl shadow-sm overflow-hidden">
        {/* 標題列 */}
        <div className="px-5 py-3 border-b-2 border-amber-300 bg-amber-50 flex items-baseline gap-3">
          <h1 className="text-lg font-bold text-slate-800">台海戰役 · 起始態勢</h1>
          <span className="text-xs text-amber-700">靜態示意 · 數據待接真資料</span>
        </div>

        {/* 三欄：中國 ｜ 島鏈圖 ｜ 台灣 */}
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.1fr_1fr] gap-0 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
          {/* 左：中國 */}
          <div className="p-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="w-3 h-3 rounded-sm bg-red-600" />
              <h2 className="text-sm font-bold text-slate-800">🇨🇳 中國（PLA）初始兵力</h2>
            </div>
            <ForceList items={PLA} accent="#dc2626" />
          </div>

          {/* 中：態勢圖 */}
          <div className="p-4 bg-slate-50/60 flex items-center justify-center">
            <StraitSchematic />
          </div>

          {/* 右：台灣 */}
          <div className="p-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="w-3 h-3 rounded-sm bg-emerald-600" />
              <h2 className="text-sm font-bold text-slate-800">🇹🇼 台灣（ROC）初始兵力</h2>
            </div>
            <ForceList items={ROC} accent="#059669" />
          </div>
        </div>

        {/* 條件列 */}
        <div className="px-5 py-3 border-t-2 border-amber-300 bg-amber-50">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-600 mr-1">條件：</span>
            {CONDITIONS.map(([k, v]) => (
              <span key={k} className="text-[11px] px-2 py-1 rounded-full bg-white border border-amber-300 text-slate-700">
                <span className="text-slate-400">{k} </span><span className="font-semibold">{v}</span>
              </span>
            ))}
          </div>
        </div>
      </div>

      <p className="text-xs text-[var(--color-text-muted)] mt-3">
        下一步（待開工）：條件列下方加 ① 內嵌蒙地卡羅（選情境+次數→結果直接出現在此頁）② 貼新聞建情境對話框。
      </p>
    </div>
  );
}
