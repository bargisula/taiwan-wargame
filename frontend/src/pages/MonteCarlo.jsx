import React, { useState, useEffect } from 'react';
import { useScenarios } from '../hooks/useScenarios';
import api from '../utils/api';
import MCMap from '../components/MonteCarloMap';

/* ── Color helpers ─────────────────────────────────────── */
const OUTCOME_COLORS = {
  ROC_WIN: '#3b82f6',
  PLA_WIN: '#ef4444',
  STALEMATE: '#d97706',
};
const OUTCOME_LABELS = {
  ROC_WIN: 'ROC 勝利',
  PLA_WIN: 'PLA 勝利',
  STALEMATE: '僵持',
};

/* ── Simple SVG pie chart ──────────────────────────────── */
function PieChart({ data, size = 200 }) {
  const total = data.reduce((s, d) => s + d.value, 0);
  if (total === 0) return null;
  let acc = 0;
  const slices = data.map((d) => {
    const start = acc / total;
    acc += d.value;
    const end = acc / total;
    return { ...d, start, end };
  });

  const toXY = (frac) => {
    const a = Math.PI * 2 * frac - Math.PI / 2;
    return [50 + 45 * Math.cos(a), 50 + 45 * Math.sin(a)];
  };

  return (
    <div className="flex items-center gap-4">
      <svg viewBox="0 0 100 100" width={size} height={size}>
        {slices.map((s, i) => {
          if (s.value === 0) return null;
          const [sx, sy] = toXY(s.start);
          const [ex, ey] = toXY(s.end);
          const large = s.end - s.start > 0.5 ? 1 : 0;
          if (s.end - s.start > 0.999) {
            return <circle key={i} cx={50} cy={50} r={45} fill={s.color} />;
          }
          return (
            <path key={i} fill={s.color}
              d={`M50,50 L${sx},${sy} A45,45 0 ${large},1 ${ex},${ey} Z`} />
          );
        })}
      </svg>
      <div className="flex flex-col gap-1 text-sm">
        {slices.filter(s => s.value > 0).map((s, i) => (
          <div key={i} className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-sm" style={{ background: s.color }} />
            <span className="text-[var(--color-text-muted)]">{s.label}</span>
            <span className="font-mono font-bold">{((s.value / total) * 100).toFixed(1)}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ── Simple histogram ──────────────────────────────────── */
function Histogram({ values, bins = 15, width = 400, height = 160 }) {
  if (!values || values.length === 0) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const binWidth = range / bins;
  const counts = new Array(bins).fill(0);
  values.forEach(v => {
    const idx = Math.min(Math.floor((v - min) / binWidth), bins - 1);
    counts[idx]++;
  });
  const maxCount = Math.max(...counts);
  const barW = width / bins;

  return (
    <svg viewBox={`0 0 ${width} ${height + 20}`} width={width} height={height + 20}
         className="text-[var(--color-text-muted)]">
      {counts.map((c, i) => (
        <rect key={i} x={i * barW + 1} y={height - (c / maxCount) * height}
              width={barW - 2} height={(c / maxCount) * height}
              fill="#3b82f6" opacity={0.7} rx={1} />
      ))}
      <text x={0} y={height + 14} fontSize={10} fill="currentColor">{min}天</text>
      <text x={width} y={height + 14} fontSize={10} fill="currentColor" textAnchor="end">{max}天</text>
      <text x={width / 2} y={height + 14} fontSize={10} fill="currentColor" textAnchor="middle">
        存活天數分佈
      </text>
    </svg>
  );
}

/* ── End reason bar chart ──────────────────────────────── */
function ReasonChart({ reasons, width = 400, height = 140 }) {
  if (!reasons) return null;
  const entries = Object.entries(reasons).sort((a, b) => b[1].count - a[1].count);
  const maxCount = Math.max(...entries.map(e => e[1].count));
  const barH = Math.min(28, height / entries.length);

  return (
    <svg viewBox={`0 0 ${width} ${entries.length * barH + 4}`}
         width={width} height={entries.length * barH + 4}>
      {entries.map(([reason, data], i) => (
        <g key={reason} transform={`translate(0,${i * barH})`}>
          <rect x={160} y={2} width={(data.count / maxCount) * (width - 200)}
                height={barH - 4} fill="#6366f1" opacity={0.7} rx={2} />
          <text x={155} y={barH / 2 + 1} fontSize={11} fill="#94a3b8"
                textAnchor="end" dominantBaseline="middle">
            {reason.length > 20 ? reason.slice(0, 20) + '…' : reason}
          </text>
          <text x={165 + (data.count / maxCount) * (width - 200)}
                y={barH / 2 + 1} fontSize={11} fill="#e2e8f0"
                dominantBaseline="middle">
            {data.count} ({data.percentage}%)
          </text>
        </g>
      ))}
    </svg>
  );
}

/* ── Stat card ─────────────────────────────────────────── */
function Stat({ label, value, sub }) {
  return (
    <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
      <div className="text-xs text-[var(--color-text-muted)] mb-1">{label}</div>
      <div className="text-xl font-bold font-mono">{value}</div>
      {sub && <div className="text-xs text-[var(--color-text-muted)] mt-1">{sub}</div>}
    </div>
  );
}

/* ── History item ──────────────────────────────────────── */
function HistoryItem({ job, onSelect }) {
  const s = job.stats;
  return (
    <button onClick={() => onSelect(job)}
      className="w-full text-left bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3 hover:border-emerald-500/50 transition-colors">
      <div className="flex justify-between items-center mb-1">
        <span className="text-sm font-mono text-emerald-400">{job.scenario_id}</span>
        <span className="text-xs text-[var(--color-text-muted)]">{job.num_runs} 次 · {job.elapsed_seconds}s</span>
      </div>
      <div className="flex gap-4 text-xs">
        <span style={{ color: OUTCOME_COLORS.ROC_WIN }}>ROC {s.win_rates.ROC_WIN.rate}%</span>
        <span style={{ color: OUTCOME_COLORS.PLA_WIN }}>PLA {s.win_rates.PLA_WIN.rate}%</span>
        <span className="text-[var(--color-text-muted)]">平均 {s.survival_days.mean} 天</span>
      </div>
    </button>
  );
}

/* ── Main page ─────────────────────────────────────────── */
export default function MonteCarloPage() {
  const { scenarios, loading: loadingScenarios } = useScenarios();
  const [selectedId, setSelectedId] = useState('');
  const [numRuns, setNumRuns] = useState(100);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    if (scenarios.length > 0 && !selectedId) setSelectedId(scenarios[0].scenario_id);
    // Load history
    api.get('/monte-carlo/jobs').then(res => setHistory(res.data)).catch(() => {});
  }, [scenarios]);

  const runMC = async () => {
    if (!selectedId) return;
    setRunning(true); setResult(null); setError(null);
    try {
      const res = await api.post('/monte-carlo/run', {
        scenario_id: selectedId,
        num_runs: numRuns,
        max_workers: 1,
      });
      setResult(res.data);
      // Refresh history
      const h = await api.get('/monte-carlo/jobs');
      setHistory(h.data);
    } catch (e) {
      setError(e.response?.data?.detail || 'Monte Carlo 執行失敗');
    }
    setRunning(false);
  };

  const s = result?.stats;
  const survivalDays = result?.runs?.map(r => r.survival_days) || [];

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <h2 className="text-lg font-bold mb-4">蒙地卡羅分析</h2>

      {/* ── Controls ────────────────────────────── */}
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4 mb-6">
        <div className="text-sm text-[var(--color-text-muted)] mb-3">批次模擬控制</div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">選擇情境</label>
            <select value={selectedId} onChange={e => setSelectedId(e.target.value)}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm">
              {scenarios.map(s => (
                <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-[var(--color-text-muted)] mb-1">模擬次數</label>
            <input type="number" value={numRuns}
              onChange={e => setNumRuns(Math.max(10, Math.min(2000, parseInt(e.target.value) || 100)))}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm font-mono" />
          </div>
          <div className="sm:col-span-2">
            <button onClick={runMC} disabled={running || !selectedId}
              className="w-full bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white font-bold py-2 px-4 rounded text-sm transition-colors">
              {running ? `模擬中...` : `▶ 執行 ${numRuns} 次模擬`}
            </button>
          </div>
        </div>
        {error && <div className="text-red-400 text-sm mt-2">{error}</div>}
      </div>

      {/* ── Results ─────────────────────────────── */}
      {s && (
        <div className="space-y-6">
          {/* Stats cards */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <Stat label="ROC 勝率"
              value={`${s.win_rates.ROC_WIN.rate}%`}
              sub={`${s.win_rates.ROC_WIN.count} / ${s.total_runs} (CI: ${s.win_rates.ROC_WIN.ci_95[0]}-${s.win_rates.ROC_WIN.ci_95[1]}%)`} />
            <Stat label="PLA 勝率"
              value={`${s.win_rates.PLA_WIN.rate}%`}
              sub={`${s.win_rates.PLA_WIN.count} / ${s.total_runs}`} />
            <Stat label="僵持率"
              value={`${s.win_rates.STALEMATE.rate}%`}
              sub={`${s.win_rates.STALEMATE.count} 次`} />
            <Stat label="平均存活"
              value={`${s.survival_days.mean} 天`}
              sub={`± ${s.survival_days.std} (${s.survival_days.min}-${s.survival_days.max})`} />
            <Stat label="執行時間"
              value={`${result.elapsed_seconds}s`}
              sub={`${result.num_runs} 次模擬`} />
          </div>

          {/* Charts row */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
              <div className="text-sm font-bold mb-3">勝率分佈</div>
              <PieChart data={[
                { label: 'ROC 勝利', value: s.win_rates.ROC_WIN.count, color: OUTCOME_COLORS.ROC_WIN },
                { label: 'PLA 勝利', value: s.win_rates.PLA_WIN.count, color: OUTCOME_COLORS.PLA_WIN },
                { label: '僵持', value: s.win_rates.STALEMATE.count, color: OUTCOME_COLORS.STALEMATE },
              ]} />
            </div>
            <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
              <div className="text-sm font-bold mb-3">存活天數分佈</div>
              <Histogram values={survivalDays} />
            </div>
          </div>

          {/* End reasons */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4">
            <div className="text-sm font-bold mb-3">結局類型分佈</div>
            <ReasonChart reasons={s.end_reasons} />
          </div>

          {/* Spatial analysis map */}
          <MCMap stats={s} />
        </div>
      )}

      {/* ── History ─────────────────────────────── */}
      {history.length > 0 && (
        <div className="mt-6">
          <div className="text-sm font-bold mb-3">歷史紀錄</div>
          <div className="space-y-2">
            {history.map(job => (
              <HistoryItem key={job.job_id} job={job}
                onSelect={(j) => setResult(j)} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
