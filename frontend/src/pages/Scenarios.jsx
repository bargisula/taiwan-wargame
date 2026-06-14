import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useScenarios } from '../hooks/useScenarios';
import { importYamlScenarios } from '../utils/api';

// ── Strategy / Plan labels ────────────────────────────────────────────────
const STRATEGY_LABELS = {
  AMPHIBIOUS_ASSAULT: '兩棲突擊', BLOCKADE: '封鎖',
  MISSILE_COERCION: '飛彈脅迫', HYBRID: '混合作戰',
};
const SUPPORT_LABELS = {
  NONE: '無', SYMBOLIC: '象徵', LIGHT: '輕度',
  MEDIUM: '中度', HEAVY: '重度', DIRECT: '直接',
};
const SUPPORT_COLORS = {
  NONE: 'text-gray-500', SYMBOLIC: 'text-blue-400', LIGHT: 'text-cyan-400',
  MEDIUM: 'text-yellow-400', HEAVY: 'text-orange-400', DIRECT: 'text-red-400',
};

function ScenarioCard({ scenario, onDelete, onEdit }) {
  const roc = scenario.roc_preparation;
  const pla = scenario.pla_initial;
  const tp = scenario.third_party.us_japan_support;

  return (
    <div className="border border-[var(--color-border)] rounded-lg bg-[var(--color-surface)] hover:border-emerald-600/50 transition-all group">
      <div className="p-4">
        {/* Header */}
        <div className="flex items-start justify-between mb-2">
          <div>
            <h3 className="font-bold text-base group-hover:text-emerald-400 transition-colors">
              {scenario.scenario_name}
            </h3>
            <span className="text-xs text-[var(--color-text-muted)] font-mono">
              {scenario.scenario_id}
            </span>
          </div>
          <div className="flex gap-1">
            <button onClick={() => onEdit(scenario.scenario_id)}
              className="p-1.5 text-xs rounded hover:bg-[var(--color-accent-dim)] text-[var(--color-text-muted)] hover:text-white transition-colors"
              title="編輯">
              ✏️
            </button>
            <button onClick={() => onDelete(scenario.scenario_id)}
              className="p-1.5 text-xs rounded hover:bg-red-900/40 text-[var(--color-text-muted)] hover:text-red-400 transition-colors"
              title="刪除">
              🗑
            </button>
          </div>
        </div>

        {scenario.description && (
          <p className="text-sm text-[var(--color-text-muted)] mb-3 line-clamp-2">
            {scenario.description}
          </p>
        )}

        {/* Stats grid */}
        <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
          <div className="flex justify-between">
            <span className="text-[var(--color-text-muted)]">佈雷密度</span>
            <span className="font-mono">{roc.mine_density}%</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--color-text-muted)]">PLA 策略</span>
            <span>{STRATEGY_LABELS[pla.strategy] || pla.strategy}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--color-text-muted)]">彈藥儲備</span>
            <span className="font-mono">{roc.ammo_stockpile_days}天</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--color-text-muted)]">後備動員</span>
            <span>{roc.reserve_mobilized ? '✅' : '❌'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--color-text-muted)]">ROC 情報</span>
            <span className="font-mono">{(roc.intelligence.quality * 100).toFixed(0)}%</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--color-text-muted)]">美日支援</span>
            <span className={SUPPORT_COLORS[tp.level]}>
              {SUPPORT_LABELS[tp.level]}
              {tp.intervention_day && ` (D+${tp.intervention_day})`}
            </span>
          </div>
        </div>

        {/* Support items count */}
        {tp.enabled_items.length > 0 && (
          <div className="mt-2 text-xs text-emerald-400">
            {tp.enabled_items.length} 項支援已啟用
          </div>
        )}
      </div>
    </div>
  );
}

export default function ScenariosPage({ basePath = '' }) {
  const { scenarios, loading, error, reload, remove } = useScenarios();
  const [search, setSearch] = useState('');
  const [importing, setImporting] = useState(false);
  const navigate = useNavigate();

  const filtered = scenarios.filter((s) => {
    const q = search.toLowerCase();
    return (
      s.scenario_name.toLowerCase().includes(q) ||
      s.scenario_id.toLowerCase().includes(q) ||
      s.description?.toLowerCase().includes(q)
    );
  });

  const handleDelete = async (id) => {
    if (!confirm(`確定刪除情境 "${id}"？`)) return;
    try {
      await remove(id);
    } catch (err) {
      alert(`刪除失敗: ${err.message}`);
    }
  };

  const handleImport = async () => {
    setImporting(true);
    try {
      const result = await importYamlScenarios();
      alert(`成功匯入 ${result.count} 個情境`);
      reload();
    } catch (err) {
      alert(`匯入失敗: ${err.message}`);
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto px-4 py-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between mb-6 gap-3">
        <div>
          <h1 className="text-2xl font-bold">情境管理</h1>
          <p className="text-sm text-[var(--color-text-muted)] mt-1">
            共 {scenarios.length} 個情境
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={handleImport} disabled={importing}
            className="px-3 py-2 text-sm border border-[var(--color-border)] rounded-lg hover:bg-[var(--color-surface)] transition-colors disabled:opacity-50">
            {importing ? '匯入中...' : '📥 匯入 YAML'}
          </button>
          <button onClick={() => navigate(`${basePath}/scenarios/new`)}
            className="px-3 py-2 text-sm bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors">
            ＋ 建立新情境
          </button>
        </div>
      </div>

      {/* Search */}
      <div className="mb-4">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="搜尋情境名稱、ID 或描述..."
          className="w-full max-w-md"
        />
      </div>

      {/* Error */}
      {error && (
        <div className="mb-4 p-3 bg-red-900/30 border border-red-700 rounded-lg text-red-300 text-sm">
          {error}
        </div>
      )}

      {/* Loading */}
      {loading ? (
        <div className="text-center py-12 text-[var(--color-text-muted)]">載入中...</div>
      ) : filtered.length === 0 ? (
        <div className="text-center py-12">
          <div className="text-4xl mb-3">📋</div>
          <div className="text-[var(--color-text-muted)]">
            {search ? '找不到符合的情境' : '尚無情境，請建立或匯入'}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((s) => (
            <ScenarioCard
              key={s.scenario_id}
              scenario={s}
              onDelete={handleDelete}
              onEdit={(id) => navigate(`${basePath}/scenarios/${id}/edit`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
