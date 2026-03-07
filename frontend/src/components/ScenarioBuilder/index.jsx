import React, { useState, useEffect, useMemo } from 'react';
import { useSupportItems } from '../../hooks/useScenarios';

// ── Default Scenario ──────────────────────────────────────────────────────
const DEFAULT_SCENARIO = {
  scenario_id: '',
  scenario_name: '',
  description: '',
  roc_preparation: {
    mine_density: 40,
    mine_type: 'MIXED',
    reserve_mobilized: false,
    ammo_stockpile_days: 30,
    fuel_reserve_days: 60,
    leadership: 'MODERATE',
    intelligence: {
      quality: 0.5,
      sources: { own_capability: 0.5, us_satellite: false, us_awacs: false },
    },
  },
  pla_initial: {
    strategy: 'AMPHIBIOUS_ASSAULT',
    campaign_plan: 'DIRECT_NORTH',
    leadership: 'CALCULATED',
    surprise_level: 'NONE',
    intelligence: {
      quality: 0.6,
      sources: { own_capability: 0.6, cyber_warfare: false },
    },
    decapitation: {
      ew_success_base: 0.60,
      sf_insertion_prob_per_turn: 0.25,
      disruption_threshold: 0.75,
      phase1_duration: 2,
      phase2_duration: 4,
      phase3_max_duration: 6,
    },
    nuclear: {
      allowed: false,
      trigger_pla_total_strength_ratio: 0.40,
      hit_probability: 0.40,
      carrier_hp_damage_on_miss: 0.30,
      trigger_probability: 0.35,
    },
  },
  third_party: {
    us_japan_support: {
      level: 'NONE',
      intervention_day: null,
      enabled_items: [],
    },
    international_sanctions: 'NONE',
    blockade: {
      energy_reserve_days: 30,
      blockade_drain_rate: 1.0,
      us_light_relief: 0.30,
      us_medium_relief: 0.50,
      us_heavy_relief: 0.80,
    },
  },
  environment: { weather_initial: 'CLEAR', season: 'SPRING' },
  events: {
    random_events_enabled: true,
    typhoon_probability: 0.15,
    fifth_column_enabled: false,
    typhoon_path: {
      enabled: false,
      entry_lat: 23.8,
      entry_lon: 122.5,
      direction_deg: 270,
      speed_km_per_turn: 40,
      radius_km: 150,
      intensity: 0.8,
      duration_days: 3,
      trigger_day: 5,
    },
  },
  extensions: {},
};

// ── Helper Components ─────────────────────────────────────────────────────
function Section({ title, icon, children }) {
  const [open, setOpen] = useState(true);
  return (
    <div className="mb-4 border border-[var(--color-border)] rounded-lg overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3 bg-[var(--color-surface)] hover:bg-[var(--color-accent-dim)] transition-colors text-left"
      >
        <span className="flex items-center gap-2 font-medium">
          <span>{icon}</span> {title}
        </span>
        <span className="text-[var(--color-text-muted)] text-sm">
          {open ? '▲' : '▼'}
        </span>
      </button>
      {open && <div className="p-4 space-y-3">{children}</div>}
    </div>
  );
}

function Field({ label, children, hint }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-sm text-[var(--color-text-muted)]">{label}</label>
      {children}
      {hint && <span className="text-xs text-[var(--color-text-muted)] opacity-60">{hint}</span>}
    </div>
  );
}

function Slider({ value, onChange, min = 0, max = 100, step = 1, label }) {
  return (
    <div className="flex items-center gap-3">
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="flex-1 accent-emerald-400"
      />
      <span className="text-sm font-mono w-12 text-right">{value}{label || ''}</span>
    </div>
  );
}

function Toggle({ value, onChange, label }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm">{label}</span>
      <div
        className={`toggle-switch ${value ? 'active' : ''}`}
        onClick={() => onChange(!value)}
      />
    </div>
  );
}

function Select({ value, onChange, options }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} className="w-full">
      {options.map(([val, label]) => (
        <option key={val} value={val}>{label}</option>
      ))}
    </select>
  );
}

// ── Effect Badge ──────────────────────────────────────────────────────────
function EffectBadge({ effectKey, value }) {
  const isPositive = value > 0;
  const color = effectKey.startsWith('pla_')
    ? (value < 0 ? 'text-emerald-400' : 'text-red-400')
    : (isPositive ? 'text-emerald-400' : 'text-red-400');
  const sign = value > 0 ? '+' : '';
  const label = effectKey.replace(/_/g, ' ').replace(/roc |pla /i, '');
  return (
    <span className={`inline-block text-xs px-2 py-0.5 rounded ${color} bg-[var(--color-surface)] border border-[var(--color-border)] mr-1 mb-1`}>
      {label}: {sign}{typeof value === 'number' && Math.abs(value) < 1 ? (value * 100).toFixed(0) + '%' : value}
    </span>
  );
}

// ── Main Component ────────────────────────────────────────────────────────
export default function ScenarioBuilder({ onSave, initialScenario, onCancel }) {
  const [form, setForm] = useState(() =>
    initialScenario ? structuredClone(initialScenario) : structuredClone(DEFAULT_SCENARIO)
  );
  const [errors, setErrors] = useState([]);
  const [saving, setSaving] = useState(false);

  const { items: supportItems, loading: itemsLoading, calcEffects } = useSupportItems();
  const [cumulativeEffects, setCumulativeEffects] = useState({});

  const isEdit = !!initialScenario;

  // Recalculate effects when enabled_items change
  useEffect(() => {
    const enabled = form.third_party.us_japan_support.enabled_items;
    if (enabled.length === 0) {
      setCumulativeEffects({});
      return;
    }
    calcEffects(enabled).then(setCumulativeEffects).catch(console.error);
  }, [form.third_party.us_japan_support.enabled_items, calcEffects]);

  // Deep setter helper
  const set = (path, value) => {
    setForm((prev) => {
      const next = structuredClone(prev);
      const keys = path.split('.');
      let obj = next;
      for (let i = 0; i < keys.length - 1; i++) obj = obj[keys[i]];
      obj[keys[keys.length - 1]] = value;
      return next;
    });
  };

  const toggleSupportItem = (itemId) => {
    setForm((prev) => {
      const next = structuredClone(prev);
      const items = next.third_party.us_japan_support.enabled_items;
      const idx = items.indexOf(itemId);
      if (idx >= 0) items.splice(idx, 1);
      else items.push(itemId);
      return next;
    });
  };

  const handleSave = async () => {
    // Basic client-side validation
    const errs = [];
    if (!form.scenario_id.trim()) errs.push('情境 ID 不可為空');
    if (!form.scenario_name.trim()) errs.push('情境名稱不可為空');
    if (form.third_party.us_japan_support.level !== 'NONE' &&
        !form.third_party.us_japan_support.intervention_day) {
      errs.push('有支援時必須設定介入天數');
    }
    if (form.third_party.us_japan_support.level === 'NONE' &&
        form.third_party.us_japan_support.enabled_items.length > 0) {
      errs.push('支援等級為 NONE 時不應有啟用項目');
    }
    if (errs.length) { setErrors(errs); return; }

    setSaving(true);
    setErrors([]);
    try {
      await onSave(form);
    } catch (err) {
      setErrors([err.message]);
    } finally {
      setSaving(false);
    }
  };

  // Group support items by category
  const itemsByCategory = useMemo(() => {
    const groups = {};
    Object.entries(supportItems).forEach(([id, item]) => {
      if (!groups[item.category]) groups[item.category] = [];
      groups[item.category].push({ id, ...item });
    });
    return groups;
  }, [supportItems]);

  return (
    <div className="max-w-3xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-bold">
          {isEdit ? '編輯情境' : '建立新情境'}
        </h2>
        <div className="flex gap-2">
          {onCancel && (
            <button onClick={onCancel}
              className="px-4 py-2 text-sm border border-[var(--color-border)] rounded-lg hover:bg-[var(--color-surface)] transition-colors">
              取消
            </button>
          )}
          <button onClick={handleSave} disabled={saving}
            className="px-4 py-2 text-sm bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors disabled:opacity-50">
            {saving ? '儲存中...' : (isEdit ? '更新' : '建立')}
          </button>
        </div>
      </div>

      {/* Errors */}
      {errors.length > 0 && (
        <div className="mb-4 p-3 bg-red-900/30 border border-red-700 rounded-lg text-red-300 text-sm">
          {errors.map((e, i) => <div key={i}>⚠ {e}</div>)}
        </div>
      )}

      {/* ── Basic Info ── */}
      <Section title="基本資訊" icon="📋">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <Field label="情境 ID" hint="唯一識別碼，例如 baseline_2026">
            <input value={form.scenario_id} disabled={isEdit}
              onChange={(e) => set('scenario_id', e.target.value)}
              placeholder="scenario_id" className={isEdit ? 'opacity-50' : ''} />
          </Field>
          <Field label="情境名稱">
            <input value={form.scenario_name}
              onChange={(e) => set('scenario_name', e.target.value)}
              placeholder="例如：2026年基準情境" />
          </Field>
        </div>
        <Field label="描述">
          <textarea value={form.description} rows={2}
            onChange={(e) => set('description', e.target.value)}
            placeholder="簡述情境設定..." className="w-full" />
        </Field>
      </Section>

      {/* ── ROC Preparation ── */}
      <Section title="ROC 準備度" icon="🇹🇼">
        <Field label={`佈雷密度: ${form.roc_preparation.mine_density}%`}>
          <Slider value={form.roc_preparation.mine_density}
            onChange={(v) => set('roc_preparation.mine_density', v)} />
        </Field>
        <Field label="水雷類型">
          <Select value={form.roc_preparation.mine_type}
            onChange={(v) => set('roc_preparation.mine_type', v)}
            options={[['MIXED', '混合型'], ['ANTI_TANK', '反戰車'], ['ANTI_PERSONNEL', '反人員']]} />
        </Field>
        <Toggle label="後備動員" value={form.roc_preparation.reserve_mobilized}
          onChange={(v) => set('roc_preparation.reserve_mobilized', v)} />
        <div className="grid grid-cols-2 gap-3">
          <Field label={`彈藥儲備: ${form.roc_preparation.ammo_stockpile_days} 天`}>
            <Slider value={form.roc_preparation.ammo_stockpile_days}
              onChange={(v) => set('roc_preparation.ammo_stockpile_days', v)} max={180} label="天" />
          </Field>
          <Field label={`燃料儲備: ${form.roc_preparation.fuel_reserve_days} 天`}>
            <Slider value={form.roc_preparation.fuel_reserve_days}
              onChange={(v) => set('roc_preparation.fuel_reserve_days', v)} max={180} label="天" />
          </Field>
        </div>
        <Field label={`情報品質: ${form.roc_preparation.intelligence.quality}`}>
          <Slider value={form.roc_preparation.intelligence.quality}
            onChange={(v) => set('roc_preparation.intelligence.quality', v)}
            min={0} max={1} step={0.05} />
        </Field>
        <Field label="領導人風格" hint="影響初始士氣 (STRONG +10%、WEAK -10%)">
          <Select value={form.roc_preparation.leadership || 'MODERATE'}
            onChange={(v) => set('roc_preparation.leadership', v)}
            options={[
              ['WEAK', '保守/軟弱'],
              ['MODERATE', '穩健'],
              ['STRONG', '強硬/堅定'],
            ]} />
        </Field>
      </Section>

      {/* ── PLA Initial ── */}
      <Section title="PLA 初始設定" icon="🔴">
        <Field label="戰役策略">
          <Select value={form.pla_initial.strategy}
            onChange={(v) => set('pla_initial.strategy', v)}
            options={[
              ['AMPHIBIOUS_ASSAULT', '兩棲突擊'],
              ['BLOCKADE', '封鎖（能源耗盡）'],
              ['MISSILE_COERCION', '飛彈脅迫'],
              ['MISSILE_STRIKE', '飛彈精準打擊'],
              ['DECAPITATION', '斬首作戰（政治崩潰）'],
              ['HYBRID', '混合作戰'],
            ]} />
        </Field>
        <Field label="主攻方向">
          <Select value={form.pla_initial.campaign_plan}
            onChange={(v) => set('pla_initial.campaign_plan', v)}
            options={[
              ['DIRECT_NORTH',   '直攻北部（金山/淡水/桃園）'],
              ['DIRECT_CENTRAL', '直攻中部（台中/布袋）'],
              ['DIRECT_SOUTH',   '直攻南部（台南/高雄）'],
              ['PINCER',         '南北鉗形'],
              ['ENVELOPMENT',    '北+東包夾'],
            ]} />
        </Field>
        <Field label={`PLA 情報品質: ${form.pla_initial.intelligence.quality}`}>
          <Slider value={form.pla_initial.intelligence.quality}
            onChange={(v) => set('pla_initial.intelligence.quality', v)}
            min={0} max={1} step={0.05} />
        </Field>
        <Toggle label="網路作戰能力" value={form.pla_initial.intelligence.sources.cyber_warfare}
          onChange={(v) => set('pla_initial.intelligence.sources.cyber_warfare', v)} />
        <div className="grid grid-cols-2 gap-3">
          <Field label="領導人風格" hint="影響飛彈強度與後續梯次">
            <Select value={form.pla_initial.leadership || 'CALCULATED'}
              onChange={(v) => set('pla_initial.leadership', v)}
              options={[
                ['CONSERVATIVE', '保守（飛彈×0.7，波次-1）'],
                ['CALCULATED', '穩健（標準）'],
                ['AGGRESSIVE', '激進（飛彈×1.3，波次+1）'],
              ]} />
          </Field>
          <Field label="奇襲等級" hint="影響 T1 ROC 海軍反應速度">
            <Select value={form.pla_initial.surprise_level || 'NONE'}
              onChange={(v) => set('pla_initial.surprise_level', v)}
              options={[
                ['NONE', '無奇襲'],
                ['LOW', '低度（×0.85）'],
                ['MEDIUM', '中度（×0.60）'],
                ['HIGH', '高度（跳過 T1 反應）'],
              ]} />
          </Field>
        </div>
        {/* ── DECAPITATION 進階 (strategy=DECAPITATION 時顯示) ── */}
        {form.pla_initial.strategy === 'DECAPITATION' && (
          <div className="mt-2 p-3 bg-[var(--color-surface)] rounded-lg border border-amber-800/40 space-y-3">
            <div className="text-xs text-amber-400 font-medium uppercase tracking-wider">⚡ 斬首作戰進階設定</div>
            <div className="grid grid-cols-2 gap-3">
              <Field label={`EW 壓制基礎成功率: ${((form.pla_initial.decapitation?.ew_success_base || 0.6) * 100).toFixed(0)}%`}
                hint="受 ROC 情報品質調降">
                <Slider value={form.pla_initial.decapitation?.ew_success_base || 0.6}
                  onChange={(v) => set('pla_initial.decapitation.ew_success_base', v)}
                  min={0.1} max={0.9} step={0.05} />
              </Field>
              <Field label={`SF 插入機率/回合: ${((form.pla_initial.decapitation?.sf_insertion_prob_per_turn || 0.25) * 100).toFixed(0)}%`}>
                <Slider value={form.pla_initial.decapitation?.sf_insertion_prob_per_turn || 0.25}
                  onChange={(v) => set('pla_initial.decapitation.sf_insertion_prob_per_turn', v)}
                  min={0.05} max={0.6} step={0.05} />
              </Field>
              <Field label={`政治崩潰門檻: ${((form.pla_initial.decapitation?.disruption_threshold || 0.75) * 100).toFixed(0)}%`}>
                <Slider value={form.pla_initial.decapitation?.disruption_threshold || 0.75}
                  onChange={(v) => set('pla_initial.decapitation.disruption_threshold', v)}
                  min={0.3} max={0.95} step={0.05} />
              </Field>
            </div>
          </div>
        )}

        {/* ── 核武選項 ── */}
        <div className="mt-2 p-3 bg-[var(--color-surface)] rounded-lg border border-red-900/40 space-y-3">
          <div className="text-xs text-red-400 font-medium uppercase tracking-wider">☢ 核武選項</div>
          <Toggle label="啟用核武選項（PLA 絕境反擊）"
            value={form.pla_initial.nuclear?.allowed || false}
            onChange={(v) => set('pla_initial.nuclear.allowed', v)} />
          {form.pla_initial.nuclear?.allowed && (
            <div className="grid grid-cols-2 gap-3">
              <Field label={`觸發兵力門檻: <${((form.pla_initial.nuclear?.trigger_pla_total_strength_ratio || 0.20) * 100).toFixed(0)}%`}
                hint="PLA島上兵力低於此值才可能觸發">
                <Slider value={form.pla_initial.nuclear?.trigger_pla_total_strength_ratio || 0.20}
                  onChange={(v) => set('pla_initial.nuclear.trigger_pla_total_strength_ratio', v)}
                  min={0.05} max={0.50} step={0.05} />
              </Field>
              <Field label={`命中航母機率: ${((form.pla_initial.nuclear?.hit_probability || 0.40) * 100).toFixed(0)}%`}>
                <Slider value={form.pla_initial.nuclear?.hit_probability || 0.40}
                  onChange={(v) => set('pla_initial.nuclear.hit_probability', v)}
                  min={0.1} max={0.7} step={0.05} />
              </Field>
            </div>
          )}
        </div>
      </Section>

      {/* ── Third Party Support ── */}
      <Section title="第三方介入（美日支援）" icon="🤝">
        <Field label="國際制裁強度" hint="影響 PLA 武器初始庫存與每回合補給（SEVERE 補給×0.5）">
          <Select value={form.third_party.international_sanctions || 'NONE'}
            onChange={(v) => set('third_party.international_sanctions', v)}
            options={[
              ['NONE', '無制裁'],
              ['MODERATE', '中度制裁（補給×0.8）'],
              ['SEVERE', '嚴厲制裁（庫存×0.8，補給×0.5）'],
            ]} />
        </Field>
        <Field label="支援等級">
          <Select value={form.third_party.us_japan_support.level}
            onChange={(v) => {
              set('third_party.us_japan_support.level', v);
              if (v === 'NONE') {
                set('third_party.us_japan_support.intervention_day', null);
                set('third_party.us_japan_support.enabled_items', []);
              }
            }}
            options={[
              ['NONE', '無支援'],
              ['SYMBOLIC', '象徵性'],
              ['LIGHT', '輕度'],
              ['MEDIUM', '中度'],
              ['HEAVY', '重度'],
              ['DIRECT', '直接介入'],
            ]} />
        </Field>

        {/* ── BLOCKADE 能源設定 ── */}
        {form.pla_initial.strategy === 'BLOCKADE' && (
          <div className="p-3 bg-[var(--color-surface)] rounded-lg border border-blue-900/40 space-y-3">
            <div className="text-xs text-blue-400 font-medium uppercase tracking-wider">⚓ 封鎖能源設定</div>
            <Field label={`台灣能源初始儲備: ${form.third_party.blockade?.energy_reserve_days || 30} 天`}
              hint="實際約 14-28 天（天然氣）">
              <Slider value={form.third_party.blockade?.energy_reserve_days || 30}
                onChange={(v) => set('third_party.blockade.energy_reserve_days', v)}
                min={7} max={90} step={1} />
            </Field>
          </div>
        )}

        {form.third_party.us_japan_support.level !== 'NONE' && (
          <>
            <Field label="介入天數 (第幾天開始)">
              <input type="number" min={1} max={90}
                value={form.third_party.us_japan_support.intervention_day || ''}
                onChange={(e) => set('third_party.us_japan_support.intervention_day',
                  e.target.value ? Number(e.target.value) : null)}
                placeholder="例如: 3" />
            </Field>

            {/* Support Items Checklist */}
            <div className="mt-3">
              <div className="text-sm text-[var(--color-text-muted)] mb-2">
                支援項目 (勾選啟用)
              </div>
              {itemsLoading ? (
                <div className="text-sm opacity-50">載入中...</div>
              ) : (
                Object.entries(itemsByCategory).map(([category, catItems]) => (
                  <div key={category} className="mb-3">
                    <div className="text-xs text-[var(--color-accent)] font-medium mb-1 uppercase tracking-wider">
                      {category}
                    </div>
                    {catItems.map((item) => {
                      const checked = form.third_party.us_japan_support.enabled_items.includes(item.id);
                      return (
                        <label key={item.id}
                          className="flex items-start gap-2 py-1.5 px-2 rounded hover:bg-[var(--color-surface)] cursor-pointer">
                          <input type="checkbox" checked={checked}
                            onChange={() => toggleSupportItem(item.id)}
                            className="mt-1 accent-emerald-400" />
                          <div>
                            <div className="text-sm">{item.name}</div>
                            <div className="text-xs text-[var(--color-text-muted)]">{item.description}</div>
                          </div>
                        </label>
                      );
                    })}
                  </div>
                ))
              )}
            </div>

            {/* Cumulative Effects Preview */}
            {Object.keys(cumulativeEffects).length > 0 && (
              <div className="mt-3 p-3 bg-[var(--color-surface)] rounded-lg border border-[var(--color-border)]">
                <div className="text-xs text-[var(--color-text-muted)] mb-2">累加效果預覽</div>
                <div className="flex flex-wrap">
                  {Object.entries(cumulativeEffects).map(([key, val]) => (
                    <EffectBadge key={key} effectKey={key} value={val} />
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </Section>

      {/* ── Environment ── */}
      <Section title="環境條件" icon="🌤">
        <div className="grid grid-cols-2 gap-3">
          <Field label="初始天氣">
            <Select value={form.environment.weather_initial}
              onChange={(v) => set('environment.weather_initial', v)}
              options={[
                ['CLEAR', '晴朗'], ['CLOUDY', '多雲'],
                ['RAIN', '下雨'], ['STORM', '暴風雨'],
              ]} />
          </Field>
          <Field label="季節">
            <Select value={form.environment.season}
              onChange={(v) => set('environment.season', v)}
              options={[
                ['SPRING', '春季'], ['SUMMER', '夏季'],
                ['AUTUMN', '秋季'], ['WINTER', '冬季'],
              ]} />
          </Field>
        </div>
      </Section>

      {/* ── Events ── */}
      <Section title="事件設定" icon="🎲">
        <Toggle label="啟用隨機事件" value={form.events.random_events_enabled}
          onChange={(v) => set('events.random_events_enabled', v)} />
        <Field label={`颱風機率: ${(form.events.typhoon_probability * 100).toFixed(0)}%`}>
          <Slider value={form.events.typhoon_probability}
            onChange={(v) => set('events.typhoon_probability', v)}
            min={0} max={0.5} step={0.05} />
        </Field>
        <Toggle label="第五縱隊活動" value={form.events.fifth_column_enabled}
          onChange={(v) => set('events.fifth_column_enabled', v)} />

        {/* ── 動態颱風路徑 ── */}
        <div className="mt-2 p-3 bg-[var(--color-surface)] rounded-lg border border-cyan-900/40 space-y-3">
          <div className="text-xs text-cyan-400 font-medium uppercase tracking-wider">🌀 動態颱風路徑</div>
          <Toggle label="啟用（取代隨機颱風，使用固定路徑）"
            value={form.events.typhoon_path?.enabled || false}
            onChange={(v) => set('events.typhoon_path.enabled', v)} />
          {form.events.typhoon_path?.enabled && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <Field label={`觸發天: 第 ${form.events.typhoon_path?.trigger_day || 5} 天`}>
                  <Slider value={form.events.typhoon_path?.trigger_day || 5}
                    onChange={(v) => set('events.typhoon_path.trigger_day', v)}
                    min={1} max={20} step={1} />
                </Field>
                <Field label={`持續天數: ${form.events.typhoon_path?.duration_days || 3} 天`}>
                  <Slider value={form.events.typhoon_path?.duration_days || 3}
                    onChange={(v) => set('events.typhoon_path.duration_days', v)}
                    min={1} max={5} step={1} />
                </Field>
                <Field label={`強度: ${((form.events.typhoon_path?.intensity || 0.8) * 100).toFixed(0)}%`}>
                  <Slider value={form.events.typhoon_path?.intensity || 0.8}
                    onChange={(v) => set('events.typhoon_path.intensity', v)}
                    min={0.3} max={1.0} step={0.05} />
                </Field>
                <Field label={`影響半徑: ${form.events.typhoon_path?.radius_km || 150} km`}>
                  <Slider value={form.events.typhoon_path?.radius_km || 150}
                    onChange={(v) => set('events.typhoon_path.radius_km', v)}
                    min={50} max={400} step={10} />
                </Field>
                <Field label={`移動方向: ${form.events.typhoon_path?.direction_deg || 270}°`}
                  hint="0=北 90=東 180=南 270=西（多數颱風由東向西）">
                  <Slider value={form.events.typhoon_path?.direction_deg || 270}
                    onChange={(v) => set('events.typhoon_path.direction_deg', v)}
                    min={180} max={350} step={10} />
                </Field>
                <Field label={`移動速度: ${form.events.typhoon_path?.speed_km_per_turn || 40} km/回合`}>
                  <Slider value={form.events.typhoon_path?.speed_km_per_turn || 40}
                    onChange={(v) => set('events.typhoon_path.speed_km_per_turn', v)}
                    min={10} max={120} step={10} />
                </Field>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Field label={`進入緯度: ${(form.events.typhoon_path?.entry_lat || 23.8).toFixed(1)}°N`}
                  hint="台灣約 22-25°N">
                  <Slider value={form.events.typhoon_path?.entry_lat || 23.8}
                    onChange={(v) => set('events.typhoon_path.entry_lat', v)}
                    min={21.0} max={26.0} step={0.1} />
                </Field>
                <Field label={`進入經度: ${(form.events.typhoon_path?.entry_lon || 122.5).toFixed(1)}°E`}
                  hint="台灣以東約 122-126°E">
                  <Slider value={form.events.typhoon_path?.entry_lon || 122.5}
                    onChange={(v) => set('events.typhoon_path.entry_lon', v)}
                    min={119.0} max={126.0} step={0.1} />
                </Field>
              </div>
              <div className="text-xs text-[var(--color-text-muted)] p-2 bg-black/20 rounded">
                💡 典型台灣颱風：從東部（~123°E, 24°N）以 270° 方向（向西）移動，每回合 40-60km
              </div>
            </div>
          )}
        </div>
      </Section>
    </div>
  );
}
