import React from 'react';
import { CAMPAIGN_MODES } from '../../data/v2Campaign';

// 戰役模式切換 —— 對應第一版 pla_initial.strategy 的四種策略。
export default function CampaignModeSelector({ value, onChange, compact = false }) {
  return (
    <div className={`grid gap-2 ${compact ? 'grid-cols-2 lg:grid-cols-4' : 'grid-cols-1 sm:grid-cols-2'}`}>
      {CAMPAIGN_MODES.map((m) => {
        const active = value === m.id;
        return (
          <button
            key={m.id}
            onClick={() => onChange?.(m.id)}
            className={`text-left p-3 rounded-lg border transition-all ${
              active
                ? 'border-emerald-600/60 bg-emerald-900/30'
                : 'border-[var(--color-border)] bg-[var(--color-surface)] hover:border-emerald-600/40'
            }`}
          >
            <div className="flex items-center gap-2">
              <span className="text-lg">{m.icon}</span>
              <span className={`font-bold ${active ? 'text-emerald-400' : ''}`}>{m.label}</span>
              {m.tag && (
                <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded bg-[var(--color-border)] text-[var(--color-text-muted)] border border-[var(--color-border)]">
                  {m.tag}
                </span>
              )}
            </div>
            {!compact && (
              <>
                <div className="text-sm text-[var(--color-text-muted)] mt-1.5">{m.summary}</div>
                <div className="text-xs mt-2">
                  <span className="text-[var(--color-text-muted)]">核心指標：</span>
                  <span className="text-amber-400">{m.coreMetric}</span>
                </div>
                <div className="text-xs text-[var(--color-text-muted)] mt-1.5 leading-relaxed border-t border-[var(--color-border)] pt-1.5">
                  {m.note}
                </div>
              </>
            )}
          </button>
        );
      })}
    </div>
  );
}
