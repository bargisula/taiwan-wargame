import React, { useState } from 'react';

/* ── 基礎元件 ── */
function Section({ title, children }) {
  const [open, setOpen] = useState(true);
  return (
    <section className="mb-6">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between mb-3 text-left group"
      >
        <h3 className="text-base font-bold text-emerald-400 group-hover:text-emerald-300 transition-colors">{title}</h3>
        <span className="text-[var(--color-text-muted)] text-xs">{open ? '▲' : '▼'}</span>
      </button>
      {open && <div>{children}</div>}
    </section>
  );
}

function P({ children }) {
  return <p className="text-sm text-[var(--color-text-muted)] leading-relaxed mb-3">{children}</p>;
}

function Table({ headers, rows }) {
  return (
    <div className="overflow-x-auto mb-4">
      <table className="w-full text-sm border border-[var(--color-border)]">
        <thead>
          <tr className="bg-[var(--color-surface)]">
            {headers.map((h, i) => (
              <th key={i} className="px-3 py-2 text-left text-xs text-emerald-400 font-semibold border-b border-[var(--color-border)]">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-[var(--color-border)] hover:bg-[var(--color-surface)]">
              {row.map((cell, j) => (
                <td key={j} className="px-3 py-2 text-[var(--color-text-muted)]">{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Code({ children }) {
  return <code className="bg-[var(--color-bg)] px-1.5 py-0.5 rounded text-xs font-mono text-emerald-300 border border-[var(--color-border)]">{children}</code>;
}

function Formula({ children }) {
  return (
    <pre className="bg-[#0d1f12] border border-emerald-900 rounded-lg px-4 py-3 text-xs font-mono text-emerald-300 mb-3 whitespace-pre-wrap leading-relaxed overflow-x-auto">
      {children}
    </pre>
  );
}

function Note({ children }) {
  return (
    <div className="border-l-2 border-blue-500 bg-[#1c2d41] rounded-r px-3 py-2 text-xs text-[var(--color-text-muted)] mb-3">
      {children}
    </div>
  );
}

function Warn({ children }) {
  return (
    <div className="border-l-2 border-orange-500 bg-[#2e1f10] rounded-r px-3 py-2 text-xs text-[var(--color-text-muted)] mb-3">
      {children}
    </div>
  );
}

function Chip({ color, children }) {
  const colors = {
    green:  'bg-emerald-900/50 text-emerald-300 border-emerald-700',
    red:    'bg-red-900/50 text-red-300 border-red-700',
    blue:   'bg-blue-900/50 text-blue-300 border-blue-700',
    yellow: 'bg-yellow-900/50 text-yellow-300 border-yellow-700',
    orange: 'bg-orange-900/50 text-orange-300 border-orange-700',
  };
  return (
    <span className={`inline-block text-xs px-2 py-0.5 rounded-full border font-medium ${colors[color] || colors.blue}`}>
      {children}
    </span>
  );
}

function NewBadge() {
  return (
    <span className="inline-block text-[10px] bg-emerald-900/50 text-emerald-300 border border-emerald-700 rounded px-1.5 py-0.5 ml-1 font-semibold align-middle">
      NEW
    </span>
  );
}

/** 亮點功能卡片 */
function FeatureCard({ type = 'typhoon', children }) {
  const isTyphoon = type === 'typhoon';
  return (
    <div className={`rounded-xl p-4 mb-4 border-2 ${
      isTyphoon
        ? 'bg-gradient-to-r from-yellow-900/20 to-transparent border-yellow-600/60'
        : 'bg-gradient-to-r from-red-900/20 to-transparent border-red-600/60'
    }`}>
      {children}
    </div>
  );
}

/** OOB 兵種色標 */
function UChip({ type, children }) {
  const styles = {
    ground:   'bg-emerald-900/60 text-emerald-300 border border-emerald-700',
    air:      'bg-blue-900/60 text-blue-300 border border-blue-700',
    naval:    'bg-sky-900/60 text-sky-300 border border-sky-700',
    missile:  'bg-red-900/60 text-red-300 border border-red-700',
    special:  'bg-yellow-900/60 text-yellow-300 border border-yellow-700',
  };
  return (
    <span className={`inline-block text-[10px] px-1.5 py-0.5 rounded font-semibold ${styles[type] || styles.ground}`}>
      {children}
    </span>
  );
}

/* ════════════════════════════════════════════════ */
export default function MethodologyPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 py-6">
      <h2 className="text-lg font-bold mb-1">模擬方法論</h2>
      <P>
        本頁說明系統架構、可設定參數的定義與效果，以及戰鬥引擎的數學模型。
        <span className="ml-2 text-emerald-400 font-semibold">v3.5</span>
        <span className="text-[var(--color-text-muted)] text-xs ml-1">— 引擎可信度地基：戰略閘 phase、地面戰單一權威解算、灘頭降級、封鎖能源勝利路徑</span>
      </P>
      <div className="border border-emerald-800 bg-emerald-950/30 rounded-lg px-4 py-3 mb-4 text-xs text-emerald-300">
        <strong>實作現況（2026-06）：</strong> PLA <strong>戰略</strong>決定每回合跑哪些作戰相位、以及戰役視窗長度——封鎖／飛彈脅迫／斬首<strong>不登陸</strong>，封鎖跑 120 天長視窗，兩棲才啟動登陸與地面戰。地面戰由<strong>節點圖唯一權威解算</strong>（不再 Unit 層 + 節點圖雙重扣血）；灘頭達標<strong>降級為階段轉換</strong>，勝負改由持續地面戰（節點圖攻佔台北 / 控制過半節點）判定；封鎖經由能源耗盡走 <Code>economic_surrender</Code> 勝利。以上行為均有回歸測試守護（<Code>backend/tests/test_engine_regression.py</Code>，11 條斷言）。
      </div>
      <Warn>
        <strong className="text-orange-400">規劃中、引擎尚未實作：</strong> 動態 <strong>Campaign Phase 狀態機</strong>（每回合 BLITZ→BLOCKADE… 自動推進、逐相位啟停與修正係數）與 <strong>Strategy Decision Engine</strong>（9 條 pivot 規則依戰場指標動態切換戰略）目前是<strong>設計稿</strong>，引擎以上方「戰略閘 phase」的輕量版替代。下方第 2 節的步驟 0a／15、以及第 3f／3g 節標示為「規劃」的內容屬此類，<strong>非現行引擎行為</strong>。
      </Warn>

      {/* ── 1. 系統架構 ── */}
      <Section title="1. 系統架構">
        <P>系統由三層組成：<strong>情境設定</strong>定義初始條件，<strong>模擬引擎</strong>按回合執行戰鬥邏輯，<strong>蒙地卡羅層</strong>以不同亂數種子重複執行取得統計分佈。</P>
        <div className="grid grid-cols-3 gap-3 mb-4">
          {[
            { icon: '📋', title: '情境層', desc: '定義雙方兵力、戰術意圖、後勤準備與外部因素。所有參數儲存為 JSON，版本化管理，可重現。' },
            { icon: '⚙️', title: '引擎層', desc: '每回合依序執行 13 個階段，使用確定性公式 + 有界亂數。所有魔法數字外部化至 combat_config.yaml。' },
            { icon: '📊', title: '統計層', desc: '以 200 個亂數種子重複執行，取 ROC 勝率、平均持續天數、各勝負條件觸發率等統計指標。' },
          ].map(c => (
            <div key={c.title} className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3">
              <div className="text-sm font-semibold mb-1">{c.icon} {c.title}</div>
              <p className="text-xs text-[var(--color-text-muted)] leading-relaxed">{c.desc}</p>
            </div>
          ))}
        </div>
      </Section>

      {/* ── 2. 時間結構 ── */}
      <Section title="2. 時間結構與每回合執行迴圈">
        <P>1 天 = 2 回合（<Code>combat_config.simulation.turns_per_day</Code>）。最大模擬天數<strong>依戰略而定</strong>：兩棲／飛彈脅迫／斬首 30–45 天、混合 90 天、封鎖 120 天。每回合依序執行下列相位，帶 ★ 的登陸／地面相位<strong>僅在會登陸的戰略（兩棲、混合）執行</strong>，封鎖／飛彈脅迫／斬首整段跳過：</P>
        <Table
          headers={['步驟', '名稱', '說明', '登陸戰略限定']}
          rows={[
            ['1', '飛彈打擊', 'PLA 飛彈攻擊防空 / 指揮 / 登陸區設施', '—'],
            ['2', '火箭炮', 'PLA 火箭炮面壓制', '—'],
            ['3', '海上交戰', '雙向海戰；封鎖戰略靠此持續削弱 ROC 海軍以提升封鎖效能', '—'],
            ['4', '空戰', 'ROC 防空攔截 + PLA 空對地打擊', '—'],
            ['5', '空降 ★', 'PLA 空降旅傘降，ROC 防空攔截', '僅登陸戰略'],
            ['6', '海運 ★', 'PLA 運輸艦向灘頭推進', '僅登陸戰略'],
            ['7', '兩棲登陸 ★', '灘頭戰鬥三階段（AT_SEA → BEACH → CONSOLIDATING）', '僅登陸戰略'],
            ['8', '地面戰（節點圖）★', '由 GroundCombatEngine 唯一權威解算，雙方傷亡每回合增量寫回 Unit', '僅登陸戰略'],
            ['8b', '撤退 ★', '低戰力 / 低士氣單位撤退判斷', '僅登陸戰略'],
            ['9', '地雷 ★', '灘頭觸雷判定', '僅登陸戰略'],
            ['10', '登陸推進 ★', '登陸階段推進 + 後續波次生成（並注入節點圖）', '僅登陸戰略'],
            ['11', '後勤結算', '彈藥消耗、補給、士氣恢復', '—'],
            ['12', '斬首行動', '三階段政治瓦解（DECAPITATION 戰略相關）', '—'],
            ['13', '封鎖能源', '海上封鎖每回合消耗能源儲備，士氣隨之下滑（BLOCKADE 戰略相關）', '—'],
            ['14', '核武評估', 'PLA 絕境時評估是否對美軍核打擊（需 nuclear.allowed）', '—'],
          ]}
        />
        <Note>★ 標記的登陸／地面相位由 <Code>_lands_troops</Code> 閘控：僅兩棲突擊與混合戰略執行；封鎖／飛彈脅迫／斬首跳過整段，因此不會有部隊上岸。</Note>
      </Section>

      {/* ── 3a. ROC 準備度 ── */}
      <Section title="3a. ROC 準備度參數">

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">佈雷密度 mine_density（0–100）</h4>
        <Formula>{`灘頭地雷觸發機率 = mine_density × 0.005 × mine_surprise_factor
例：density=60 → 基礎觸發率 30%`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">水雷類型 mine_type</h4>
        <Table
          headers={['值', '每次觸發傷害', '適用目標']}
          rows={[
            ['MIXED（預設）', '10 – 25%', '通用'],
            ['ANTI_TANK', '20 – 40%', '裝甲車輛'],
            ['ANTI_PERSONNEL', '10 – 25%', '步兵'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">後備動員 reserve_mobilized</h4>
        <Table
          headers={['值', '初始士氣基準']}
          rows={[
            ['true', '0.90'],
            ['false（預設）', '0.75'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">燃料儲備 fuel_reserve_days 對空軍的影響</h4>
        <Formula>{`threshold = fuel_reserve_days × 0.70
fuel_air_mult = max(0.40, 1.0 − (current_day − threshold) / threshold)

當天數超過 threshold 後，ROC 空軍出擊率線性下降，最低降至 40%
例：fuel_reserve_days=60 → threshold=42天，第 42 天後開始衰減`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">領導人風格 roc_preparation.leadership</h4>
        <Table
          headers={['值', '說明', '士氣調整']}
          rows={[
            ['WEAK', '保守/軟弱，反應遲緩', '基準 − 0.10（最低 0.40）'],
            ['MODERATE（預設）', '穩健，標準動員', '無調整'],
            ['STRONG', '強硬/堅定，提前動員', '基準 + 0.10（最高 1.0）'],
          ]}
        />
        <Note>最終初始士氣 = reserve_mobilized 基準（0.90 或 0.75）再加上領導人調整。STRONG + 已動員 = 1.0（滿）。</Note>
      </Section>

      {/* ── 3b. PLA 初始設定 ── */}
      <Section title="3b. PLA 初始設定參數">

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">戰役策略 strategy</h4>
        <Table
          headers={['值', '說明']}
          rows={[
            ['AMPHIBIOUS_ASSAULT', '傳統兩棲突擊，啟用完整海上運輸與登陸邏輯'],
            ['BLOCKADE', '海上封鎖，不進行登陸，封鎖持續時間決定勝負'],
            ['MISSILE_COERCION', '純飛彈脅迫，無兩棲行動'],
            ['MISSILE_STRIKE', '飛彈先制，後續銜接登陸'],
            ['DECAPITATION', '斬首行動，三階段政治瓦解策略'],
            ['HYBRID', '混合作戰：飛彈 + 海上封鎖 + 局部兩棲'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">主攻方向 campaign_plan</h4>
        <Table
          headers={['值', '說明', '運輸船配置']}
          rows={[
            ['DIRECT_NORTH',   '直攻北部（台北方向）', '全部 NORTH → 金山/淡水/桃園隨機'],
            ['DIRECT_CENTRAL', '直攻中部（台中/布袋）', '全部 CENTRAL → 台中/布袋隨機'],
            ['DIRECT_SOUTH',   '直攻南部（高雄方向）', '全部 SOUTH → 台南/高雄隨機'],
            ['PINCER',         '南北鉗形包圍', '第1船 NORTH，第2船 SOUTH'],
            ['ENVELOPMENT',    '東岸迂迴包圍', '輪流 NORTH / EAST'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">奇襲等級 surprise_level（僅影響第 1 回合）</h4>
        <Table
          headers={['值', 'T1 ROC 海軍 & 岸置飛彈命中率', 'T1 水雷觸發率']}
          rows={[
            ['NONE（預設）', '× 1.00', '× 1.00'],
            ['LOW', '× 0.85', '× 0.90'],
            ['MEDIUM', '× 0.60', '× 0.75'],
            ['HIGH', '跳過 T1 海軍反應（= 0）', '× 0.50'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">領導人風格 pla_initial.leadership</h4>
        <Table
          headers={['值', '飛彈打擊強度', '後續登陸波次']}
          rows={[
            ['CONSERVATIVE', '× 0.70（打擊較弱）', '最大波次 − 1'],
            ['CALCULATED（預設）', '× 1.00（標準）', '無調整'],
            ['AGGRESSIVE', '× 1.30（打擊更強）', '最大波次 + 1'],
          ]}
        />
        <Formula>{`飛彈每次消耗 = 基礎消耗率(0.20) / leadership_mult
AGGRESSIVE → 消耗率 = 0.20 / 1.30 ≈ 0.154（相同庫存可打更多次，且每次傷害更高）`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">斬首設定 pla_initial.decapitation <NewBadge /></h4>
        <Table
          headers={['參數', '說明', '預設值']}
          rows={[
            ['ew_suppression_turns', 'Phase 1 電磁壓制持續回合數', '4'],
            ['precision_strike_turns', 'Phase 2 精準打擊持續回合數', '4'],
            ['sf_insertion_probability', 'Phase 3 特種部隊滲透成功機率', '0.45'],
            ['political_collapse_probability', '滲透成功後每回合政治崩潰機率', '0.30'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">核武設定 pla_initial.nuclear <NewBadge /></h4>
        <Table
          headers={['參數', '說明', '預設值']}
          rows={[
            ['allowed', '是否允許核武選項（需顯式啟用）', 'false'],
            ['hit_probability', '核打擊命中美軍航母的機率', '0.40'],
          ]}
        />
      </Section>

      {/* ── 3c. 第三方介入 ── */}
      <Section title="3c. 第三方介入參數">

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">國際制裁強度 international_sanctions</h4>
        <Table
          headers={['值', 'PLA 初始武器庫存', '每回合 PLA 補給率']}
          rows={[
            ['NONE（預設）', '× 1.00', '× 1.00'],
            ['MODERATE', '× 1.00（初始不受影響）', '× 0.80'],
            ['SEVERE', '× 0.80（初始削減 20%）', '× 0.50'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">美日支援等級 us_japan_support.level</h4>
        <Table
          headers={['值', '說明']}
          rows={[
            ['NONE', '無任何介入，ROC 獨自應戰'],
            ['SYMBOLIC', '象徵性表態，僅外交聲明，無軍事效果'],
            ['LIGHT', '提供情報與後勤支援'],
            ['MEDIUM', '提供裝備、彈藥補給、電戰支援'],
            ['HEAVY', '海空軍直接支援，封鎖 PLA 補給線；可觸發核武評估'],
            ['DIRECT', '全面軍事介入，美軍直接參戰；可觸發核武評估'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">封鎖設定 third_party.blockade <NewBadge /></h4>
        <Table
          headers={['參數', '說明', '預設值']}
          rows={[
            ['energy_reserve_days', '初始天然氣儲備天數（台灣實際 LNG 約 14 天）', '14'],
          ]}
        />
        <Note>支援效果在設定的 intervention_day 當天生效。HEAVY / DIRECT 可大幅降低封鎖效率（能源消耗 × 0.20）。</Note>
      </Section>

      {/* ── 3d. 環境條件 ── */}
      <Section title="3d. 環境條件參數">

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">季節 season</h4>
        <Table
          headers={['季節', '登陸難度', '颱風規模', '海軍效能', '適合登陸']}
          rows={[
            ['SPRING（春）', '× 1.00', '× 1.0', '× 1.00', '普通'],
            ['SUMMER（夏）', '× 0.90', '× 2.0', '× 1.00', '最佳（但颱風風險最高）'],
            ['AUTUMN（秋）', '× 1.10', '× 1.2', '× 0.95', '普通'],
            ['WINTER（冬）', '× 1.40', '× 0.3', '× 0.85', '最差（東北季風）'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">天氣修正倍率</h4>
        <Table
          headers={['天氣', '命中率', '行動力', '空軍出擊', '海軍效能', '登陸難度']}
          rows={[
            ['CLEAR',   '× 1.00', '× 1.00', '× 1.00', '× 1.00', '× 1.00'],
            ['RAIN',    '× 0.85', '× 0.80', '× 0.60', '× 0.90', '× 1.20'],
            ['STORM',   '× 0.60', '× 0.50', '× 0.20', '× 0.50', '× 1.80'],
            ['TYPHOON', '× 0.30', '× 0.20', '× 0.00', '× 0.10', '× 3.00'],
          ]}
        />
        <Note>啟用颱風動態路徑時，TYPHOON 天氣由系統依路徑自動產生，各地區影響強度依距離衰減，非全島均一。</Note>
      </Section>

      {/* ── 3e. OOB 初始兵力編成 ── */}
      <Section title="3e. 初始兵力編成（Order of Battle）">
        <P>以下為模擬預設部隊配置，數值來源：<Code>oob_config.yaml</Code>。兵力值（Str）為 0–1 正規化數值。PLA 登陸部隊在 CONSOLIDATING 階段動態生成，不計入初始。</P>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* ROC */}
          <div>
            <h4 className="text-sm font-bold text-emerald-400 mb-2">🇹🇼 中華民國（ROC）— 16 個單位</h4>
            <Table
              headers={['部隊名稱', '兵種', '編制', '地區', 'Str']}
              rows={[
                ['ROC 第6軍團',           <UChip type="ground">地面</UChip>,  '師', '北部', '0.90'],
                ['ROC 第10軍團',          <UChip type="ground">地面</UChip>,  '師', '中部', '0.85'],
                ['ROC 第8軍團',           <UChip type="ground">地面</UChip>,  '師', '南部', '0.80'],
                ['ROC 裝甲旅',            <UChip type="ground">裝甲</UChip>,  '旅', '北部', '0.85'],
                ['ROC 砲兵群',            <UChip type="ground">砲兵</UChip>,  '團', '北部', '0.80'],
                ['ROC 工兵群',            <UChip type="ground">工兵</UChip>,  '營', '北部', '0.70'],
                ['ROC 防空旅',            <UChip type="missile">防空</UChip>, '旅', '北部', '0.80'],
                ['ROC 空軍聯隊',          <UChip type="air">空軍</UChip>,    '旅', '北部', '0.75'],
                ['ROC 第131艦隊（基隆）', <UChip type="naval">海軍</UChip>,  '艦隊','北部', '0.82'],
                ['ROC 第124艦隊（左營）', <UChip type="naval">海軍</UChip>,  '艦隊','南部', '0.80'],
                ['ROC 第146艦隊（澎湖）', <UChip type="naval">海軍</UChip>,  '艦隊','外島', '0.75'],
                ['ROC 第168潛艦中隊（蘇澳）', <UChip type="naval">潛艦</UChip>, '中隊','東部', '0.78'],
                ['ROC 第256戰隊（潛艦）', <UChip type="naval">潛艦</UChip>,  '中隊','南部', '0.85'],
                ['ROC 第192艦隊（佈雷）', <UChip type="naval">佈雷艦</UChip>,'艦隊','南部', '0.70'],
                ['ROC 北部岸置飛彈群',    <UChip type="missile">岸置飛彈</UChip>, '團','北部', '0.85'],
                ['ROC 南部岸置飛彈群',    <UChip type="missile">岸置飛彈</UChip>, '團','南部', '0.80'],
              ]}
            />
          </div>

          {/* PLA */}
          <div>
            <h4 className="text-sm font-bold text-red-400 mb-2">🇨🇳 解放軍（PLA）— 14 個初始單位</h4>
            <Table
              headers={['部隊名稱', '兵種', '編制', '備註', 'Str']}
              rows={[
                ['PLA 空降旅',        <UChip type="ground">空降</UChip>,   '旅',  '空降',           '0.85'],
                ['PLA 火箭軍旅',      <UChip type="missile">飛彈</UChip>,  '旅',  '大陸',           '0.90'],
                ['PLA 空軍師',        <UChip type="air">空軍</UChip>,     '師',  '大陸',           '0.95'],
                ['PLA 火箭炮團',      <UChip type="missile">火箭炮</UChip>,'團',  '大陸',           '0.90'],
                ['PLA 北路打擊群',    <UChip type="naval">打擊艦</UChip>, '艦隊','北部海域',        '1.00'],
                ['PLA 南路打擊群',    <UChip type="naval">打擊艦</UChip>, '艦隊','南部海域',        '0.95'],
                ['PLA 山東號航母群',  <UChip type="special">航母</UChip>, '艦隊','東部（出擊+10%）','0.90'],
                ['PLA 福建號航母群',  <UChip type="special">航母</UChip>, '艦隊','東部（出擊+15%）','0.92'],
                ['PLA 兩棲主力運輸群',<UChip type="naval">重型運輸</UChip>,'艦隊','075×3 第一梯隊', '1.00'],
                ['PLA 徵用船團',      <UChip type="naval">滾裝運輸</UChip>,'艦隊','需港口卸貨',     '0.85'],
                ['PLA 近岸火力支援群',<UChip type="naval">支援艦</UChip>, '艦隊','054A×8 + 056×12','0.90'],
                ['PLA 東岸潛艦群',    <UChip type="naval">潛艦</UChip>,   '艦隊','093×2核潛 + 039A×6','0.95'],
                ['PLA 西岸潛艦群',    <UChip type="naval">潛艦</UChip>,   '艦隊','039A×6 海峽伏擊', '0.88'],
                ['PLA 掃雷群',        <UChip type="naval">掃雷艦</UChip>, '艦隊','',               '0.75'],
              ]}
            />

            <h4 className="text-xs font-bold text-orange-400 mb-2 mt-3">⚡ 登陸部隊模板（CONSOLIDATING 動態生成）</h4>
            <Note>strength ≥ 0.8 → 3 旅；≥ 0.5 → 2 旅；≥ 0.2 → 1 旅。TRANSPORT_RORO 只能生成陸軍旅（無重裝）。</Note>
            <Table
              headers={['模板名稱', '兵種', 'Str', '生成來源']}
              rows={[
                ['PLA 兩棲突擊旅', <UChip type="ground">兩棲</UChip>, '0.85', 'TRANSPORT_HEAVY 限定'],
                ['PLA 陸軍旅',     <UChip type="ground">地面</UChip>, '0.90', 'HEAVY + RORO'],
                ['PLA 裝甲旅',     <UChip type="ground">裝甲</UChip>, '0.85', 'TRANSPORT_HEAVY 限定'],
              ]}
            />
          </div>
        </div>
      </Section>

      {/* ── 3f. Campaign Phase 系統 ── NEW v3.0 */}
      <Section title="3f. 戰略閘 phase（現行）＋ Campaign Phase 狀態機（規劃）">
        <div className="border border-emerald-800 bg-emerald-950/30 rounded-lg px-4 py-3 mb-4 text-xs text-emerald-300">
          <div className="font-bold mb-1">✅ 現行引擎行為 — 戰略閘 phase（輕量版）</div>
          PLA 戰略在開局決定兩件事：<strong>是否登陸</strong>，以及<strong>戰役視窗長度</strong>。封鎖／飛彈脅迫／斬首跳過登陸與地面相關相位（運輸、兩棲、地面、節點圖、撤退、地雷、登陸推進），只跑飛彈／海戰／空戰／封鎖能源等；兩棲突擊與混合才登陸。視窗：封鎖 120 天、混合 90、飛彈 45、其餘 30。讓各戰略走出不同勝利路徑（封鎖→能源投降、飛彈→守不下、兩棲→苦戰僵局）。
          <div className="mt-1.5 text-[10px] text-emerald-400/80 font-mono">simulation_engine._lands_troops / _campaign_max_days；_execute_turn 依此閘控登陸相位</div>
        </div>
        <Warn>
          <strong className="text-orange-400">⚠ 以下為規劃設計稿，引擎尚未實作。</strong> 真正的「每回合動態推進 + 逐相位啟停 + 修正係數 + strategy_sequences」狀態機尚未接入；現行為上方的開局靜態閘控。下表保留作為未來設計參考。
        </Warn>
        <FeatureCard type="typhoon">
          <div className="text-sm font-bold text-orange-400 mb-1">【規劃】Campaign Phase 狀態機</div>
          <p className="text-xs text-[var(--color-text-muted)]">
            （設計稿）四個戰役階段（BLITZ / BLOCKADE / DECAPITATION / REGULAR）各自定義哪些相位啟用並套用修正係數，狀態機每回合依策略序列與天數自動推進。<strong className="text-orange-400">尚未實作。</strong>
          </p>
        </FeatureCard>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">四個戰役階段——作用相位啟/停</h4>
        <div className="overflow-x-auto mb-4">
          <table className="w-full text-xs border border-[var(--color-border)]">
            <thead>
              <tr className="bg-[var(--color-surface)]">
                <th className="px-2 py-2 text-left text-emerald-400 border-b border-[var(--color-border)]">相位</th>
                <th className="px-2 py-2 text-emerald-400 border-b border-[var(--color-border)]">BLITZ（閃電）</th>
                <th className="px-2 py-2 text-emerald-400 border-b border-[var(--color-border)]">BLOCKADE（封鎖）</th>
                <th className="px-2 py-2 text-emerald-400 border-b border-[var(--color-border)]">DECAPITATION（斬首）</th>
                <th className="px-2 py-2 text-emerald-400 border-b border-[var(--color-border)]">REGULAR（常規）</th>
              </tr>
            </thead>
            <tbody>
              {[
                ['missile（飛彈）',         '✅', '✅', '✅', '✅'],
                ['artillery（砲兵）',       '✅', '❌', '✅', '✅'],
                ['naval（海上）',           '✅', '✅', '✅', '✅'],
                ['airborne（空降）',        '❌', '❌', '✅', '✅'],
                ['air（空戰）',             '✅', '✅', '✅', '✅'],
                ['transport（運輸）',       '✅', '❌', '❌', '✅'],
                ['amphibious（兩棲）',      '❌', '❌', '❌', '✅'],
                ['cyber（網路）',           '✅', '✅', '✅', '✅'],
                ['ground（地面）',          '❌', '❌', '❌', '✅'],
                ['retreat（撤退）',         '❌', '❌', '❌', '✅'],
                ['mine_checks（水雷）',     '✅', '✅', '✅', '✅'],
                ['decapitation（斬首行動）','❌', '❌', '✅', '❌'],
                ['blockade_energy（封鎖）', '❌', '✅', '❌', '❌'],
                ['nuclear（核武）',         '❌', '❌', '❌', '✅'],
              ].map(([name, ...vals]) => (
                <tr key={name} className="border-b border-[var(--color-border)] hover:bg-[var(--color-surface)]">
                  <td className="px-2 py-1.5 font-mono text-[var(--color-text-muted)]">{name}</td>
                  {vals.map((v, i) => (
                    <td key={i} className={`px-2 py-1.5 text-center ${v === '✅' ? 'text-emerald-400' : 'text-red-500/60'}`}>{v}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">各階段作戰修正係數</h4>
        <Table
          headers={['修正項目', 'BLITZ', 'BLOCKADE', 'DECAPITATION', 'REGULAR']}
          rows={[
            ['missile_salvo_mult（飛彈齊射倍率）', '× 1.30', '× 0.80', '× 1.20', '× 1.00'],
            ['air_sortie_mult（空軍出擊倍率）',   '× 1.20', '× 1.00', '× 1.10', '× 1.00'],
            ['naval_eff_mult（海軍效能倍率）',    '× 1.10', '× 1.25', '× 1.00', '× 1.00'],
            ['decap_intensity_mult（斬首強度）',  '× 1.00', '× 1.00', '× 1.30', '× 1.00'],
            ['missile_target_priority（目標優先）','AIR_DEFENSE','NAVAL','COMMAND','auto'],
            ['behavior_preset（行為預設）','aggressive','opportunistic','aggressive','balanced'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">策略序列 — 各 PLAStrategy 的 Campaign Phase 推進表</h4>
        <Table
          headers={['PLAStrategy', '序列', '轉換天數']}
          rows={[
            ['AMPHIBIOUS_ASSAULT', 'BLITZ → REGULAR', 'D1–3 BLITZ，D4 起 REGULAR'],
            ['BLOCKADE',           'BLITZ → BLOCKADE', 'D1–2 BLITZ，D3 起 BLOCKADE（無限）'],
            ['MISSILE_COERCION',   'BLITZ → BLOCKADE', 'D1–5 BLITZ，D6 起 BLOCKADE'],
            ['MISSILE_STRIKE',     'BLITZ → REGULAR',  'D1–7 BLITZ，D8 起 REGULAR'],
            ['DECAPITATION',       'BLITZ → DECAPITATION → REGULAR', 'D1–2 BLITZ，D3–7 DECAPITATION，D8 起 REGULAR'],
            ['HYBRID',             'BLITZ → DECAPITATION → REGULAR', 'D1–2 BLITZ，D3–5 DECAPITATION，D6 起 REGULAR'],
          ]}
        />
        <Note>Strategy Decision Engine（步驟 15）切換 PLAStrategy 後，下回合的 _update_campaign_phase() 會用新策略的序列從頭計算，並在天數對應的 phase 繼續推進（不強制重回 BLITZ）。</Note>
      </Section>

      {/* ── 3g. Strategy Decision Engine ── NEW v3.0 */}
      <Section title="3g. Strategy Decision Engine — 動態戰略切換（規劃，未實作）">
        <Warn>
          <strong className="text-orange-400">⚠ 整節為規劃設計稿，引擎尚未實作。</strong> 現行引擎的 PLA 戰略<strong>開局固定、不會中途切換</strong>（對應 PROJECT_BRIEF 待辦 #2 決策引擎）。下方 6 指標與 9 條 pivot 規則是未來設計，<strong>非現行行為</strong>，保留作為實作藍圖。
        </Warn>
        <FeatureCard type="typhoon">
          <div className="text-sm font-bold text-orange-400 mb-1">【規劃】動態戰略 Pivot 系統</div>
          <p className="text-xs text-[var(--color-text-muted)]">
            （設計稿）PLA 指揮 AI 每回合收集 6 項戰場指標，按優先序掃描 9 條 pivot 規則，第一條滿足且未用過的規則觸發即切換 PLAStrategy。<strong className="text-orange-400">尚未實作。</strong>
          </p>
        </FeatureCard>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">6 項戰場指標（_collect_battlefield_metrics）</h4>
        <Table
          headers={['指標', '計算方式', '說明']}
          rows={[
            ['pla_loss_ratio',       'PLA 損失兵力 / 初始兵力', '< 0.35 = 損失輕微；> 0.55 = 重大損失'],
            ['roc_strength_ratio',   'ROC 現存兵力 / 初始兵力', '< 0.25 = 接近崩潰；> 0.55 = 仍具韌性'],
            ['beachhead_ratio',      '灘頭兵力 / PLA 初始地面部隊', '> 0.45 = 灘頭穩固'],
            ['beachhead_established','beachhead_ratio > 0.1 且 CONSOLIDATING', 'boolean：灘頭是否已建立'],
            ['missile_ammo_avg',     'PLA 飛彈 / 砲兵彈藥平均', '< 0.20 = 飛彈接近耗盡'],
            ['us_severity',          'US 支援等級映射（NONE=0, DIRECT=1.0）', '> 0.70 = 美軍重度介入'],
            ['consecutive_stalled',  '連續幾回合灘頭進展 < 2%', '≥ 6 = 地面攻勢停滯'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">9 條 Pivot 規則（依優先順序）</h4>
        <div className="overflow-x-auto mb-4">
          <table className="w-full text-xs border border-[var(--color-border)]">
            <thead>
              <tr className="bg-[var(--color-surface)]">
                <th className="px-2 py-2 text-left text-emerald-400 border-b border-[var(--color-border)]">優先</th>
                <th className="px-2 py-2 text-left text-emerald-400 border-b border-[var(--color-border)]">規則 ID</th>
                <th className="px-2 py-2 text-left text-emerald-400 border-b border-[var(--color-border)]">觸發條件（AND）</th>
                <th className="px-2 py-2 text-left text-emerald-400 border-b border-[var(--color-border)]">切換至</th>
                <th className="px-2 py-2 text-left text-emerald-400 border-b border-[var(--color-border)]">最早天數</th>
              </tr>
            </thead>
            <tbody>
              {[
                ['P10', 'BLITZ_BREAKTHROUGH',         'beachhead_ratio > 0.45，已建立灘頭，pla_loss < 0.35',                           'AMPHIBIOUS_ASSAULT', 'D2'],
                ['P15', 'DECAPITATION_SUCCESS_FOLLOWUP','roc_strength < 0.30（台灣快崩潰）',                                           'AMPHIBIOUS_ASSAULT', 'D4'],
                ['P20', 'DECAPITATION_FAILED_PIVOT',  'roc_strength > 0.55，pla_loss < 0.60（斬首無效，台灣仍強）',                    'AMPHIBIOUS_ASSAULT', 'D7'],
                ['P25', 'MISSILE_EXHAUSTED_ASSAULT',  'missile_ammo < 0.20，us_severity > 0.40（飛彈耗盡但美軍未全介入）',            'AMPHIBIOUS_ASSAULT', 'D5'],
                ['P26', 'MISSILE_STRIKE_EXHAUSTED',   'missile_ammo < 0.20（飛彈打完，準備登陸）',                                    'AMPHIBIOUS_ASSAULT', 'D6'],
                ['P30', 'US_HEAVY_PIVOT_BLOCKADE',    'us_severity > 0.70，pla_loss > 0.40（美軍重介入，改封鎖降低損失）',            'BLOCKADE',           'D8'],
                ['P35', 'GROUND_STALL_BLOCKADE',      'stalled ≥ 6，us_severity > 0.45，已建立灘頭（地面停滯，改長期封鎖）',          'BLOCKADE',           'D12'],
                ['P40', 'PLA_HEAVY_LOSS_BLOCKADE',    'pla_loss > 0.55，roc_strength > 0.35（PLA 損失慘重，改消耗戰）',               'BLOCKADE',           'D10'],
                ['P45', 'ROC_COLLAPSE_FINAL_PUSH',    'roc_strength < 0.25，pla_loss < 0.70（台灣接近崩潰，最後衝刺）',               'AMPHIBIOUS_ASSAULT', 'D6'],
              ].map(([p, id, cond, to, day]) => (
                <tr key={id} className="border-b border-[var(--color-border)] hover:bg-[var(--color-surface)]">
                  <td className="px-2 py-1.5 text-yellow-400 font-bold">{p}</td>
                  <td className="px-2 py-1.5 font-mono text-emerald-300 text-[10px]">{id}</td>
                  <td className="px-2 py-1.5 text-[var(--color-text-muted)]">{cond}</td>
                  <td className={`px-2 py-1.5 font-semibold ${to === 'BLOCKADE' ? 'text-blue-400' : 'text-orange-400'}`}>{to}</td>
                  <td className="px-2 py-1.5 text-[var(--color-text-muted)]">{day}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Formula>{`# Pivot 執行邏輯（_evaluate_and_decide 在步驟 15 呼叫）
for rule in sorted(pivot_rules, key=lambda r: r.priority):
    if rule.id in _strategy_pivots_done:   # 每條規則每場至多一次
        continue
    if current_day < rule.min_day:
        continue
    if _check_pivot_conditions(rule.conditions, metrics):
        _apply_strategy_pivot(rule)        # 更新 PLAStrategy
        _strategy_pivots_done.add(rule.id)
        break                              # 每回合至多一次 pivot`}</Formula>
        <Note>pivot 在步驟 15 執行（所有戰鬥完成後），因此不會影響本回合已完成的相位閘控。新策略的 Campaign Phase 序列從下回合步驟 0a 起生效。</Note>
      </Section>

      {/* ── 3h. 地形系統 ── */}
      <Section title="3h. 地形系統">
        <P>台灣分為 5 個宏觀區域（NORTH / CENTRAL / SOUTH / EAST / ISLANDS），每個區域具備地形防禦倍率，直接影響地面戰鬥與砲兵射程。資料來源：<Code>terrain_config.yaml</Code>。</P>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">地形防禦倍率 — 實際作用於戰鬥公式</h4>
        <Formula>{`# 地面消耗戰（attrition_combat.py）
攻方對守方傷害 = base_dmg / terrain_defense   ← 地形越強越難打穿
守方反擊傷害   = base_dmg × terrain_defense   ← 守方借助地形還擊更有力`}</Formula>
        <Table
          headers={['地形類型', '代表區域', '防禦倍率', '說明']}
          rows={[
            ['URBAN（都市）',           '台北盆地、台中市區、台南、高雄', '× 1.4 – 1.8', '城區建築掩蔽最強，最難攻克'],
            ['PORT_CITY（港都）',       '基隆、花蓮、高雄港',            '× 1.3 – 1.6', '港口設施強化防禦'],
            ['HIGHLAND（高地）',        '林口台地、苗栗丘陵',            '× 1.3 – 1.5', '制高點優勢'],
            ['PLAIN（平原）',           '彰化平原、屏東平原',            '× 1.0 – 1.2', '攻守標準值'],
            ['BEACH（灘頭）',           '各登陸點',                       '× 0.3 – 0.5', '守方幾乎無掩蔽，登陸部隊最脆弱'],
            ['IMPASSABLE（不可通行）',  '中央山脈',                       '—',            '東部（EAST）不與西部任何區域相鄰'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">區域鄰接圖 — 決定攻擊與砲擊目標範圍</h4>
        <P>引擎使用 5 個宏觀區域的鄰接關係，用於兩個機制：</P>
        <div className="grid grid-cols-2 gap-3 mb-3">
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded p-3 text-xs text-[var(--color-text-muted)]">
            <div className="text-emerald-400 font-semibold mb-1">地面部隊攻擊目標</div>
            同區域無敵人時，才向相鄰區域尋找目標。<br/>
            EAST（東部）沒有任何相鄰區 → 東岸 PLA 部隊無法直接攻打西岸目標。
          </div>
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded p-3 text-xs text-[var(--color-text-muted)]">
            <div className="text-emerald-400 font-semibold mb-1">砲兵 / 火箭炮射程</div>
            砲兵可打擊同區域或相鄰區域的目標。<br/>
            例：NORTH 砲兵可覆蓋 CENTRAL 登陸部隊。
          </div>
        </div>
        <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3 text-xs text-[var(--color-text-muted)] font-mono mb-3">
          <div>NORTH ←→ CENTRAL ←→ SOUTH</div>
          <div className="mt-1 text-red-400/70">EAST — 無相鄰區（中央山脈阻隔，不與 NORTH / CENTRAL / SOUTH 互通）</div>
          <div className="mt-1 text-[var(--color-text-muted)]/50">ISLANDS — 無相鄰區（澎湖離島獨立）</div>
        </div>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">登陸區與海上路線 — 決定灘頭分配與水雷部署</h4>
        <Table
          headers={['入侵方向', '可用灘頭（隨機選一）', '灘頭防禦倍率']}
          rows={[
            ['台灣海峽北（NORTH）',   '金山、八里淡水、竹圍、大園、新竹南寮', '× 0.3'],
            ['台灣海峽中（CENTRAL）', '台中梧棲、嘉義布袋',                   '× 0.3'],
            ['台灣海峽南（SOUTH）',   '台南喜樹、高雄西子灣、左營、加祿堂、加冬、恆春', '× 0.3 – 0.5'],
            ['太平洋（EAST）',         '宜蘭壯圍、花蓮七星潭、台東知本、恆春半島', '× 0.3 – 0.4'],
          ]}
        />
        <Note>水雷依 mine_density 部署至有 beach_landing_zones 的灘頭。PLA 運輸艦抵達時隨機抽取該方向一個灘頭登陸。</Note>
        <Note>movement_cost 已套用於地面戰鬥：PLA 攻入高移動成本地形時，攻擊倍率 = 1 / movement_cost（例：urban 1.5 → 攻擊力 ×0.67）。子區域細緻鄰接圖亦已啟用，砲兵與地面部隊的目標搜尋改用 sub-region 精確鄰接關係，水雷亦依 landing_zone 子區域精確部署。</Note>
      </Section>

      {/* ── 4. 戰鬥階段數學模型 ── */}
      <Section title="4. 主要戰鬥相位數學模型">

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">階段 4：飛彈前置打擊</h4>
        <Formula>{`打擊分配：60% 壓制雷達/防空　40% 攻擊登陸區守備（僅登陸前）
每次命中傷害：8 – 15% 設施 HP
設施最大累計損傷：80% HP
人員附帶傷亡 = 設施傷害 × 10%
飛彈每次消耗 = 0.20 / leadership_mult`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">階段 6：空戰</h4>
        <Formula>{`防空偵測機率 = 0.60 + effective_strength × 0.30
鎖定機率     = 0.50 + firepower × 0.35
每次命中傷害 = 15 – 30%，單回合上限 60%
空對地打擊係數 = 0.25，防空壓制後衰減 × 0.60
ROC 空軍出擊率 = 0.60 × fuel_air_mult × weather_mult × carrier_sortie_bonus`}</Formula>
        <Note>PLA 航母群提供出擊率加成：山東號 +10%、福建號 +15%，可疊加。</Note>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">階段 7：海上交戰</h4>
        <Formula>{`反艦飛彈基礎傷害係數：0.20　每次消耗 15%
魚雷基礎傷害係數：    0.25　每次消耗 10%
ROC COASTAL_MISSILE 優先目標：PLA 運輸群
作戰射程限制（超出則不交戰）：
  NAVAL / COASTAL_MISSILE：2.5°（≈ 278 km）
  SUBMARINE：               2.0°（≈ 222 km）
  NAVAL_STRIKE：             5.0°（≈ 540 km）
艦砲對陸支援（NGS）：PLA NAVAL_SUPPORT 對灘頭造成 1.5–4.0% 傷害/回合`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">階段 8：兩棲登陸（三階段）</h4>
        <div className="grid grid-cols-3 gap-3 mb-3">
          {[
            { title: '渡海 AT_SEA', body: '反艦威脅 0.30\n潛艦威脅 0.20\n傷害 10–25%（反艦）\n傷害 15–30%（魚雷）\n最大損傷 50%\n運輸艦脆弱性 × 1.50' },
            { title: '灘頭 BEACH', body: '守方防禦倍率 × 0.30\n守方射擊係數 0.30\n攻方反擊係數 0.15\n攻方最大損傷/回合 50%\n守方最大損傷/回合 15%\n地雷 = density×0.005×surprise' },
            { title: '鞏固 CONSOLIDATING', body: '每回合恢復 15%\n雙方射擊係數 0.20\n攻方最大損傷 30%\n守方最大損傷 25%\n後續波次間隔 8 回合' },
          ].map(s => (
            <div key={s.title} className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded p-3">
              <div className="text-xs font-semibold text-emerald-400 mb-2">{s.title}</div>
              <pre className="text-xs text-[var(--color-text-muted)] whitespace-pre-wrap leading-relaxed">{s.body}</pre>
            </div>
          ))}
        </div>
        <Formula>{`後續波次最大數 = 2 + leadership_wave_bonus（AGGRESSIVE +1，CONSERVATIVE −1）
後續波次運力  = 首波 × 0.60`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">階段 9：地面戰鬥</h4>
        <Formula>{`消耗戰係數：攻方對守方 0.12，守方還擊 0.08
攻方最大單次損傷：40%　守方最大單次損傷：30%
兵種對戰矩陣再乘倍率（詳見第 5 節）
砲兵覆蓋係數：0.20　火箭砲係數：0.20（工事減傷 × 0.60）
士氣衝擊 = 損傷 × 0.50（影響下回合戰力）`}</Formula>
      </Section>

      {/* ── 5. 兵種對戰矩陣 ── */}
      <Section title="5. 兵種對戰矩陣（關鍵數值）">
        <P>交戰傷害最終乘以此倍率，未列出的組合預設為 1.0。</P>
        <div className="grid grid-cols-2 gap-4">
          <Table
            headers={['攻方', '守方', '倍率']}
            rows={[
              ['AIR_DEFENSE', 'AIR', '× 2.0'],
              ['SUBMARINE', 'TRANSPORT_RORO', '× 2.5'],
              ['SUBMARINE', 'TRANSPORT_HEAVY', '× 2.0'],
              ['NAVAL', 'TRANSPORT_RORO', '× 2.2'],
              ['NAVAL', 'TRANSPORT_HEAVY', '× 1.8'],
              ['COASTAL_MISSILE', 'TRANSPORT_RORO', '× 2.2'],
              ['COASTAL_MISSILE', 'TRANSPORT_HEAVY', '× 1.8'],
              ['SUBMARINE', 'CARRIER_GROUP', '× 1.5'],
            ]}
          />
          <Table
            headers={['攻方', '守方', '倍率']}
            rows={[
              ['ARMORED', 'AMPHIBIOUS', '× 1.5'],
              ['ARMORED', 'GROUND', '× 1.3'],
              ['GROUND', 'ARMORED', '× 0.7'],
              ['AIR', 'TRANSPORT_RORO', '× 2.0'],
              ['AIR', 'TRANSPORT_HEAVY', '× 1.6'],
              ['MISSILE', 'AIR_DEFENSE', '× 1.5'],
              ['NAVAL', 'AMPHIBIOUS', '× 1.8'],
              ['SUBMARINE', 'AMPHIBIOUS', '× 2.0'],
            ]}
          />
        </div>
      </Section>

      {/* ── 6. 補給後勤 ── */}
      <Section title="6. 補給後勤系統">

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-1">ROC 補給</h4>
        <Formula>{`ROC 補給因子 = 港口平均HP × 0.60 + 機場HP × 0.40
每回合補給量 = 基礎補給率(0.010) × ROC補給因子
補給上限：ammo 最高補至 0.90`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">PLA 補給（受運輸艦狀態影響）</h4>
        <Formula>{`PLA 補給因子 = Σ(AT_SEA × 1.0 + CONSOLIDATING × 0.5) / 總運輸艦數
每回合補給量 = 基礎補給率(0.008) × PLA補給因子 × 制裁倍率
補給上限：ammo 最高補至 0.85`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">制裁補給倍率疊加</h4>
        <Table
          headers={['制裁等級', '每回合 PLA 補給倍率']}
          rows={[
            ['NONE', '× 1.00'],
            ['MODERATE', '× 0.80'],
            ['SEVERE', '× 0.50'],
          ]}
        />
        <Note>本回合參戰的部隊不補給。被動彈藥消耗每回合固定扣除 0.002，無論是否參戰。</Note>
      </Section>

      {/* ── 7. 彈藥消耗 ── */}
      <Section title="7. 彈藥消耗速率">
        <Table
          headers={['兵種', '每次參戰消耗', '約可戰次數（滿載）']}
          rows={[
            ['步兵 / 裝甲', '5%', '20 次'],
            ['砲兵', '6%', '16 次'],
            ['火箭炮', '8%', '12 次'],
            ['空軍（對地/對空）', '8% / 6%', '12 / 16 次'],
            ['海軍反艦飛彈', '25%', '4 次'],
            ['潛艦魚雷', '10%', '10 次'],
            ['岸置反艦飛彈', '8%', '12 次'],
            ['防空 SAM', '6%', '16 次'],
            ['PLA 飛彈部隊', '20% / leadership_mult', '5 次（CALCULATED）'],
            ['不參戰時', '0.2% / 回合', '被動消耗'],
          ]}
        />
      </Section>

      {/* ── 8. 勝負判定 ── */}
      <Section title="8. 勝負判定">
        <P>引擎在每回合結束後依優先順序逐一檢查 11 個條件，第一個觸發的條件決定結果。</P>
        <Table
          headers={['優先', '條件', '說明', '結果']}
          rows={[
            ['1', '台北淪陷', 'PLA 地面部隊控制台北區域', <Chip color="red">PLA_WIN</Chip>],
            ['2', 'PLA 運輸艦全滅', '所有 PLA 運輸艦 HP = 0', <Chip color="green">ROC_WIN</Chip>],
            ['3', 'ROC 士氣崩潰', 'ROC 全體平均士氣 ≤ 0.10', <Chip color="red">PLA_WIN</Chip>],
            ['4', 'PLA 士氣崩潰', 'PLA 登陸部隊士氣全數崩潰', <Chip color="green">ROC_WIN</Chip>],
            ['5', 'ROC 彈藥耗盡', 'ROC 彈藥整體平均 ≤ 5%', <Chip color="red">PLA_WIN</Chip>],
            ['6', 'PLA 彈藥耗盡', 'PLA 彈藥整體平均 ≤ 5%', <Chip color="green">ROC_WIN</Chip>],
            ['7', <>政治崩潰 <NewBadge /></>, '斬首 Phase 3 成功，台灣政府指揮體系癱瘓', <Chip color="red">POLITICAL_COLLAPSE</Chip>],
            ['8', <>經濟投降 <NewBadge /></>, '封鎖導致能源耗盡且士氣低於閾值', <Chip color="red">ECONOMIC_SURRENDER</Chip>],
            ['9', <>核武脅迫 <NewBadge /></>, 'PLA 核打擊後停火倒數結束', <Chip color="orange">NUCLEAR_COERCION</Chip>],
            ['10', '台北守住（時限）', '達 90 回合 PLA 未控制台北', <Chip color="green">ROC_WIN</Chip>],
            ['11', <>談判停火 <NewBadge /></>, '雙方消耗後談判停火', <Chip color="blue">NEGOTIATED_CEASEFIRE</Chip>],
          ]}
        />
        <Note>POLITICAL_COLLAPSE / ECONOMIC_SURRENDER 算 PLA 勝；NUCLEAR_COERCION / NEGOTIATED_CEASEFIRE 為模糊結局，不計入任一方勝率。</Note>
      </Section>

      {/* ── 9. 颱風動態路徑 ── ★ 亮點 */}
      <Section title="9. 颱風動態路徑 ★">
        <FeatureCard type="typhoon">
          <div className="text-sm font-bold text-yellow-400 mb-1">⚡ 亮點功能 — 動態颱風路徑系統</div>
          <p className="text-xs text-[var(--color-text-muted)]">
            傳統設計以固定機率隨機擲骰決定颱風，過於分散。v2.0 改為設定完整路徑：颱風沿路徑移動，以 Haversine 距離對各地區造成強度遞減的影響。可精確模擬「台海颱風季窗口」的高風險策略決策。
          </p>
        </FeatureCard>

        <h4 className="text-xs font-semibold text-blue-400 mb-2">路徑設定 events.typhoon_path</h4>
        <Table
          headers={['參數', '說明']}
          rows={[
            ['enabled', '啟用動態路徑（啟用後隨機颱風機制停用）'],
            ['start_day', '颱風進入模擬區域的天數'],
            ['duration_days', '颱風持續天數'],
            ['entry_point', 'NORTHEAST / EAST / SOUTHEAST / SOUTH / SOUTHWEST'],
            ['target_region', '颱風核心影響區域：NORTH / CENTRAL / SOUTH'],
            ['intensity', 'WEAK（0.6×）/ MODERATE（1.0×）/ STRONG（1.4×）/ SUPER（1.8×）'],
          ]}
        />

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">地區影響計算</h4>
        <Formula>{`# Haversine 距離計算颱風影響
distance_km    = haversine(typhoon_center, region_center)
effect_radius  = 300 km
regional_factor = max(0, 1 − distance_km / effect_radius) × intensity_mult

# 各戰鬥修正值乘以 regional_factor
hit_rate_mult       = 1.0 − 0.70 × regional_factor
naval_effectiveness = 1.0 − 0.90 × regional_factor
landing_difficulty  = 1.0 + 2.00 × regional_factor
air_sortie_mult     = 1.0 − 1.00 × regional_factor  # 可降至 0.0`}</Formula>
        <Note>PLA 可選擇在颱風登陸前的空窗期發動攻勢，但颱風提早或延後都可能完全改變交戰時機，是「是否賭天氣視窗」的策略決策。</Note>
      </Section>

      {/* ── 10. 斬首行動 ── */}
      <Section title="10. 斬首行動（DECAPITATION）">
        <P>非線性戰術選項，以三階段政治瓦解為目標。每階段依序推進，後一階段需前一階段成功。</P>
        <div className="grid grid-cols-3 gap-3 mb-3">
          {[
            { title: 'Phase 1：電磁壓制（EW）', body: '持續 ew_suppression_turns 回合，壓制 ROC 通訊與雷達。\nROC 命中率 × (1 − ew_strength)\nPLA 飛彈準確度 + 20%' },
            { title: 'Phase 2：精準打擊', body: '針對指揮設施、通訊節點進行打擊。\n每回合 ROC 士氣 − 5%\n指揮設施 HP − 10–20%\ndisruption 累積至閾值觸發 Phase 3' },
            { title: 'Phase 3：特種滲透', body: '以 sf_insertion_probability 嘗試滲透。\n成功：每回合 P(政治崩潰) = political_collapse_prob\n失敗：SF 損失，Phase 3 取消' },
          ].map(s => (
            <div key={s.title} className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded p-3">
              <div className="text-xs font-semibold text-emerald-400 mb-2">{s.title}</div>
              <pre className="text-xs text-[var(--color-text-muted)] whitespace-pre-wrap leading-relaxed">{s.body}</pre>
            </div>
          ))}
        </div>
        <Warn>設計前提：斬首為「以小博大」策略，在正式開戰前嘗試政治速戰。純斬首成功率極低，但提供高收益 / 高風險的非對稱策略選項。</Warn>
      </Section>

      {/* ── 11. 封鎖能源系統 ── */}
      <Section title="11. 封鎖能源系統（BLOCKADE）">
        <P>策略為 BLOCKADE 時啟用。PLA 不進行兩棲登陸，改以海上封鎖切斷台灣能源進口，透過能源耗盡迫使談判投降。</P>
        <Formula>{`初始儲備：energy_reserve_days（台灣實際 LNG 約 14 天）

每回合消耗率（封鎖有效時）：
  基礎消耗 = 0.3–0.4 天/回合
  美方救援（HEAVY/DIRECT）：消耗 × 0.20

能源耗盡（= 0 天）後：
  ROC 士氣每回合 − 0.05
  士氣低於 0.30 → ECONOMIC_SURRENDER`}</Formula>
        <Table
          headers={['美方等級', '能源消耗倍率', '說明']}
          rows={[
            ['NONE / SYMBOLIC / LIGHT', '× 1.00', '封鎖完全有效'],
            ['MEDIUM', '× 0.60', '部分物資突破封鎖'],
            ['HEAVY / DIRECT', '× 0.20', '美軍護航大量突破，封鎖近乎無效'],
          ]}
        />
        <Note>蒙地卡羅驗證：14 天儲備無美方介入時，ECONOMIC_SURRENDER 觸發率約 60%；美軍 DIRECT 介入後降至 0%。</Note>
      </Section>

      {/* ── 12. 核武選項 ── ☢ 亮點 */}
      <Section title="12. 核武選項 ☢">
        <FeatureCard type="nuclear">
          <div className="text-sm font-bold text-red-400 mb-1">☢ 亮點功能 — 核武選項系統</div>
          <p className="text-xs text-[var(--color-text-muted)]">
            v2.0 最高風險情境。需明確在情境中啟用（<Code>nuclear.allowed = true</Code>）。代表 PLA 登陸部隊被美軍大規模反推時，北京考慮以戰術核武威脅美軍航母迫使停火的極端選項。觸發不代表 PLA 獲勝，而是強制帶來 NUCLEAR_COERCION 模糊結局。
          </p>
        </FeatureCard>

        <h4 className="text-xs font-semibold text-blue-400 mb-2">觸發條件（雙路徑，任一滿足 + 美方大規模介入）</h4>
        <Table
          headers={['路徑', '條件', '適用情境']}
          rows={[
            ['主路徑（島上反推）', 'PLA 曾建立灘頭（峰值 ≥ 0.8）AND 島上兵力 < 1.4 AND 兵力 < 峰值 × 82%', 'PLA 登陸後被美軍大規模反推，島上部隊崩潰中'],
            ['備用路徑（海上大損失）', 'PLA 全體兵力剩餘 < 55%', '海上艦隊遭受重大損失（罕見）'],
          ]}
        />
        <P>觸發機率：<Code>0.04 / 回合</Code>，累積至條件消失或觸發。需同時滿足美方 HEAVY 或 DIRECT 介入。</P>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">觸發後效果</h4>
        <Formula>{`1. 國際制裁立即升至 SEVERE
2. 對美軍航母群發動核打擊：
   P(命中) = hit_probability（預設 0.40）
   命中 → 航母 HP = 0，艦隊摧毀
   未命中 → 航母損傷 20–40%，ROC 士氣 +5%
3. ceasefire_delay_turns 回合後（預設 4 回合）→ NUCLEAR_COERCION 結局`}</Formula>

        <h4 className="text-xs font-semibold text-blue-400 mb-2 mt-3">蒙地卡羅驗證（nuclear_last_resort，10 次）</h4>
        <Table
          headers={['結局', '次數', '說明']}
          rows={[
            ['ROC_WIN', '7/10', 'ROC 防守成功，美軍反推 PLA'],
            ['NUCLEAR_COERCION', '2/10', '核威懾成功迫使停火'],
            ['ROC_WIN（含核打擊）', '1/10', '核武發動但未命中，戰局仍以 ROC 勝結束'],
          ]}
        />
        <Warn>核武設計原則：此選項不保證 PLA 勝利。命中率 40%，觸發後必引發 SEVERE 制裁與強制停火（NUCLEAR_COERCION，非 PLA_WIN）。核武的意義在於「逼停戰局」而非「贏得戰爭」。</Warn>
      </Section>

      {/* ── 13. 強化學習訓練模式 ── */}
      <Section title="13. 強化學習訓練模式（RL）">
        <P>系統內建基於 REINFORCE（Policy Gradient）的 PLA 指揮 AI，用 NumPy 實作，不依賴 PyTorch。三種訓練模式：</P>
        <div className="grid grid-cols-3 gap-3 mb-4">
          {[
            { mode: 'Mode A（藍方優化）', color: 'text-blue-400', body: 'ROC 防禦策略優化。對抗固定的 PLA 規則策略集，找出最佳防禦配置與資源分配。' },
            { mode: 'Mode B（紅方優化）', color: 'text-red-400',  body: 'PLA 進攻缺口發掘。對抗現有 ROC 規則策略，揭露 ROC 防禦的漏洞與弱點。' },
            { mode: 'Mode C（迭代最佳反應）', color: 'text-yellow-400', body: '交替訓練：PLA 學習 → 凍結 → ROC 學習 → 凍結 → PLA 重新學習…觀察是否收斂或震盪（零和博弈本質）。' },
          ].map(s => (
            <div key={s.mode} className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3">
              <div className={`text-xs font-semibold mb-2 ${s.color}`}>{s.mode}</div>
              <p className="text-xs text-[var(--color-text-muted)] leading-relaxed">{s.body}</p>
            </div>
          ))}
        </div>
        <Formula>{`# PLA 線性 softmax 策略
π(a|s) = softmax(W @ s + b)

# 狀態向量（10 維，正規化至 [0,1]）
OBS_KEYS = [turn, day, roc_air_defense, roc_naval, roc_ground,
            roc_artillery, pla_naval_count, pla_transport_count,
            beachhead, pla_ammo_avg]

# 動作空間
N_ACTIONS = 15（各種戰術指令組合）

# REINFORCE 梯度更新
∇ log π(a|s) = e_a - p      # softmax log-grad
W += lr × G_t × outer(grad, s)   # 策略梯度上升`}</Formula>
        <Note>訓練結果（W, b 矩陣）可序列化保存，讓 AI 累積跨場景的學習進度。各訓練輪次在前端 RL 頁面即時顯示勝率收斂曲線。</Note>
      </Section>

      {/* ── 14. 蒙地卡羅 ── */}
      <Section title="14. 蒙地卡羅模擬">
        <P>單次模擬含大量隨機因子，蒙地卡羅方法透過統計分佈消除單次亂數的影響。</P>
        <div className="grid grid-cols-2 gap-4 mb-3">
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3">
            <div className="text-xs font-semibold text-emerald-400 mb-2">執行參數</div>
            <Table headers={['項目', '值']} rows={[['種子數量', '200 組'],['每組種子', '固定亂數序列（可重現）'],['執行時間', '約 1–3 秒']]} />
          </div>
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3">
            <div className="text-xs font-semibold text-emerald-400 mb-2">輸出統計</div>
            <Table headers={['指標', '計算方式']} rows={[['ROC 勝率', '勝利次數 / 200'],['平均持續天數', '所有種子平均回合 / 3'],['勝因分佈', '各 11 種條件觸發次數佔比'],['±1σ 信賴區間', '勝率的統計不確定性']]} />
          </div>
        </div>
        <Formula>{`基準情境（baseline_2026）200 次執行結果（參考值）：
  ROC 勝率：62.5% ± 3.4%
  PLA 勝率：37.5%
  平均持續：18.3 天`}</Formula>
        <Note>200 組種子的 95% 信賴區間約 ±7%。要取得 ±3% 精度需約 1,000 次執行；200 次足以區分情境間的顯著差異。</Note>
      </Section>

      {/* ── 14. 配置檔 ── */}
      <Section title="14. 參數配置檔">
        <P>所有數值外部化為 YAML 配置檔，修改數據不需改程式碼：</P>
        <Table
          headers={['檔案', '版本', '內容']}
          rows={[
            ['combat_config.yaml',       'v1+', '各階段係數、彈藥消耗率、飛彈/空降/海軍/核武參數、天氣修正、兵種對戰矩陣、補給系統'],
            ['oob_config.yaml',          'v1+', '部隊編成（ROC/PLA 各單位名稱、類型、firepower、初始 HP）'],
            ['terrain_config.yaml',      'v1+', '地形定義（各區類型、防禦倍率、灘頭設定）'],
            ['victory_config.yaml',      'v1+', '勝負判定閾值（殲滅、士氣、補給、時間）'],
            ['event_config.yaml',        'v1+', '隨機事件庫與觸發機率'],
            ['campaign_phases.yaml',     <span className="text-emerald-400 font-bold">v3.0 NEW</span>, '4 個戰役階段定義（active_phases 閘控表、作戰修正係數、strategy_sequences 策略序列）'],
            ['strategy_decision.yaml',   <span className="text-emerald-400 font-bold">v3.0 NEW</span>, '9 條 pivot 規則（觸發條件、目標策略、最早天數）、6 項戰場指標的閾值設定'],
            ['behavior_config.yaml',     'v2+', '行為預設包（aggressive / opportunistic / balanced）對應的細部係數'],
          ]}
        />
        <Note>campaign_phases.yaml 和 strategy_decision.yaml 的所有閾值（pivot 觸發條件、相位修正係數）均可在 YAML 直接調整，無需修改 Python 引擎程式碼。</Note>
      </Section>

      <div className="text-xs text-[var(--color-text-muted)] text-center mt-8 opacity-50">
        模擬方法論 <span className="text-emerald-400">v3.0</span> ‧ 數值來源：combat_config.yaml / oob_config.yaml / campaign_phases.yaml / strategy_decision.yaml / simulation_engine.py ‧ 本系統為純研究分析工具
      </div>
    </div>
  );
}
