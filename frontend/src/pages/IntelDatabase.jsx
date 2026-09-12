import React, { useState, useEffect, useRef, useCallback } from 'react';

const API = 'http://localhost:8000/api/intel';

// ── 常數 ─────────────────────────────────────────────────────────────────────
const CATEGORIES = [
  '武力展示', '飛彈試射', '兩棲作戰', '空中力量', '海上力量',
  '陸軍部署', '電子戰', '網路作戰', '外交政治', '經濟制裁',
  '演習訓練', '武器採購', '後勤補給', '其他',
];

const IMPORTANCE_LABELS = { 1: '極低', 2: '低', 3: '中', 4: '高', 5: '極高' };
const IMPORTANCE_COLORS = {
  1: 'text-gray-400', 2: 'text-blue-400', 3: 'text-yellow-400',
  4: 'text-orange-400', 5: 'text-red-400',
};

// ── 小工具元件 ────────────────────────────────────────────────────────────────

function Stars({ n }) {
  return (
    <span className={IMPORTANCE_COLORS[n] || 'text-gray-400'} title={IMPORTANCE_LABELS[n]}>
      {'★'.repeat(n)}{'☆'.repeat(5 - n)}
    </span>
  );
}

function Tag({ label, color = 'emerald', onRemove }) {
  const colors = {
    emerald: 'bg-emerald-900/40 text-emerald-300 border-emerald-700/50',
    blue: 'bg-blue-900/40 text-blue-300 border-blue-700/50',
    purple: 'bg-purple-900/40 text-purple-300 border-purple-700/50',
    orange: 'bg-orange-900/40 text-orange-300 border-orange-700/50',
    red: 'bg-red-900/40 text-red-300 border-red-700/50',
  };
  return (
    <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs border ${colors[color] || colors.emerald}`}>
      {label}
      {onRemove && (
        <button onClick={onRemove} className="opacity-60 hover:opacity-100 leading-none">×</button>
      )}
    </span>
  );
}

function TagList({ items, color }) {
  if (!items?.length) return <span className="text-gray-600 text-xs">—</span>;
  return (
    <div className="flex flex-wrap gap-1">
      {items.map(t => <Tag key={t} label={t} color={color} />)}
    </div>
  );
}

function CategoryComboBox({ value, onChange, extraOptions = [] }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  // 合併預設 + 資料庫裡已有的自訂分類（去重）
  const allOptions = [...new Set([...CATEGORIES, ...extraOptions])];

  useEffect(() => {
    const handler = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  return (
    <div ref={ref} className="relative">
      <div className="flex">
        <input
          value={value}
          onChange={e => onChange(e.target.value)}
          onFocus={() => setOpen(true)}
          placeholder="選擇或輸入自訂分類"
          className="flex-1 bg-[var(--color-bg)] border border-[var(--color-border)] rounded-l px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500"
        />
        <button
          type="button"
          onClick={() => setOpen(o => !o)}
          className="px-2 bg-[var(--color-bg)] border border-l-0 border-[var(--color-border)] rounded-r text-gray-400 hover:text-white">
          ▾
        </button>
      </div>
      {open && (
        <div className="absolute z-30 w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded mt-0.5 max-h-48 overflow-y-auto shadow-lg">
          {value.trim() && !allOptions.includes(value.trim()) && (
            <button type="button"
              onClick={() => { onChange(value.trim()); setOpen(false); }}
              className="block w-full text-left px-3 py-1.5 text-sm text-emerald-400 hover:bg-emerald-900/30 border-b border-[var(--color-border)]">
              + 使用「{value.trim()}」
            </button>
          )}
          {allOptions.map(c => (
            <button key={c} type="button"
              onClick={() => { onChange(c); setOpen(false); }}
              className={`block w-full text-left px-3 py-1.5 text-sm hover:bg-emerald-900/30 ${value === c ? 'text-emerald-400' : 'text-gray-300'}`}>
              {c}
              {!CATEGORIES.includes(c) && <span className="ml-1 text-xs text-gray-500">自訂</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function MultiSelectInput({ label, options, selected, onChange, color = 'emerald' }) {
  const [input, setInput] = useState('');
  const filtered = options.filter(o =>
    o.toLowerCase().includes(input.toLowerCase()) && !selected.includes(o)
  );
  const add = (v) => { onChange([...selected, v]); setInput(''); };
  const remove = (v) => onChange(selected.filter(s => s !== v));

  return (
    <div>
      <div className="text-xs text-gray-400 mb-1">{label}</div>
      <div className="flex flex-wrap gap-1 mb-1">
        {selected.map(v => <Tag key={v} label={v} color={color} onRemove={() => remove(v)} />)}
      </div>
      <div className="relative">
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => {
            if (e.key === 'Enter' && input.trim() && !selected.includes(input.trim())) {
              add(input.trim());
            }
          }}
          placeholder={`搜尋或輸入新${label}，Enter 新增`}
          className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1 text-xs text-white focus:outline-none focus:border-emerald-500"
        />
        {input && (
          <div className="absolute z-20 w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded mt-0.5 max-h-36 overflow-y-auto">
            {!selected.includes(input.trim()) && (
              <button onClick={() => add(input.trim())}
                className="block w-full text-left px-2 py-1 text-xs hover:bg-emerald-900/30 text-emerald-400 border-b border-[var(--color-border)]">
                + 新增「{input.trim()}」
              </button>
            )}
            {filtered.map(o => (
              <button key={o} onClick={() => add(o)}
                className="block w-full text-left px-2 py-1 text-xs hover:bg-emerald-900/30 text-gray-300">
                {o}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// ── 文章詳細 Modal ────────────────────────────────────────────────────────────

function ArticleModal({ article, facets, onClose, onSave }) {
  const [edit, setEdit] = useState({
    title: article.title,
    summary: article.summary,
    category: article.category,
    importance: article.importance,
    source: article.source,
    pub_date: article.pub_date,
    tags: [...(article.tags || [])],
    units: [...(article.units || [])],
    weapons: [...(article.weapons || [])],
    bases: [...(article.bases || [])],
    tactics: [...(article.tactics || [])],
  });
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    await onSave(article.id, edit);
    setSaving(false);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={onClose}>
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg w-full max-w-2xl max-h-[90vh] overflow-y-auto p-5"
        onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-emerald-400 font-bold text-lg">編輯文章 #{article.id}</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white text-xl leading-none">×</button>
        </div>

        <div className="grid grid-cols-2 gap-3 mb-4">
          <div className="col-span-2">
            <label className="block text-xs text-gray-400 mb-1">標題</label>
            <input value={edit.title} onChange={e => setEdit({ ...edit, title: e.target.value })}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500" />
          </div>
          <div className="col-span-2">
            <label className="block text-xs text-gray-400 mb-1">摘要</label>
            <textarea value={edit.summary} onChange={e => setEdit({ ...edit, summary: e.target.value })}
              rows={3}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500 resize-none" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">分類</label>
            <CategoryComboBox value={edit.category} onChange={v => setEdit({ ...edit, category: v })} extraOptions={facets.categories || []} />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">重要性</label>
            <select value={edit.importance} onChange={e => setEdit({ ...edit, importance: Number(e.target.value) })}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500">
              {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n} — {IMPORTANCE_LABELS[n]}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">來源</label>
            <input value={edit.source} onChange={e => setEdit({ ...edit, source: e.target.value })}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">日期</label>
            <input type="date" value={edit.pub_date} onChange={e => setEdit({ ...edit, pub_date: e.target.value })}
              className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500" />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 mb-4">
          <MultiSelectInput label="標籤" options={facets.tags || []} selected={edit.tags}
            onChange={v => setEdit({ ...edit, tags: v })} color="emerald" />
          <MultiSelectInput label="攻擊戰術" options={facets.tactics || []} selected={edit.tactics}
            onChange={v => setEdit({ ...edit, tactics: v })} color="red" />
          <MultiSelectInput label="部隊" options={facets.units || []} selected={edit.units}
            onChange={v => setEdit({ ...edit, units: v })} color="blue" />
          <MultiSelectInput label="武器裝備" options={facets.weapons || []} selected={edit.weapons}
            onChange={v => setEdit({ ...edit, weapons: v })} color="purple" />
          <div className="col-span-2">
            <MultiSelectInput label="駐地/地點" options={facets.bases || []} selected={edit.bases}
              onChange={v => setEdit({ ...edit, bases: v })} color="orange" />
          </div>
        </div>

        <div className="mb-4">
          <label className="block text-xs text-gray-400 mb-1">原文</label>
          <pre className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded p-3 text-xs text-gray-300 whitespace-pre-wrap max-h-48 overflow-y-auto">
            {article.content}
          </pre>
        </div>

        <div className="flex gap-2 justify-end">
          <button onClick={onClose}
            className="px-4 py-1.5 rounded border border-[var(--color-border)] text-sm text-gray-400 hover:text-white">
            取消
          </button>
          <button onClick={handleSave} disabled={saving}
            className="px-4 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-sm disabled:opacity-50">
            {saving ? '儲存中…' : '儲存'}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── 主頁面 ────────────────────────────────────────────────────────────────────

export default function IntelDatabase() {
  // 文章列表
  const [articles, setArticles] = useState([]);
  const [facets, setFacets] = useState({ tags: [], units: [], weapons: [], bases: [], tactics: [], categories: [] });
  const [loading, setLoading] = useState(false);

  // 輸入區
  const [inputText, setInputText] = useState('');
  const [inputSource, setInputSource] = useState('');
  const [inputDate, setInputDate] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // 篩選
  const [filters, setFilters] = useState({
    keyword: '', category: '', importance_min: 0,
    date_from: '', date_to: '',
    tags: [], units: [], weapons: [], bases: [], tactics: [],
  });

  // Modal
  const [selectedArticle, setSelectedArticle] = useState(null);

  // Chat
  const [chatQ, setChatQ] = useState('');
  const [chatMessages, setChatMessages] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef(null);

  // ── 資料載入 ──
  const loadFacets = useCallback(async () => {
    try {
      const res = await fetch(`${API}/meta/facets`);
      setFacets(await res.json());
    } catch { /* 略 */ }
  }, []);

  const loadArticles = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (filters.keyword) params.set('keyword', filters.keyword);
      if (filters.category) params.set('category', filters.category);
      if (filters.importance_min > 0) params.set('importance_min', filters.importance_min);
      if (filters.date_from) params.set('date_from', filters.date_from);
      if (filters.date_to) params.set('date_to', filters.date_to);
      if (filters.tags.length) params.set('tags', filters.tags.join(','));
      if (filters.units.length) params.set('units', filters.units.join(','));
      if (filters.weapons.length) params.set('weapons', filters.weapons.join(','));
      if (filters.bases.length) params.set('bases', filters.bases.join(','));
      if (filters.tactics.length) params.set('tactics', filters.tactics.join(','));
      const res = await fetch(`${API}/articles?${params}`);
      setArticles(await res.json());
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => { loadFacets(); }, [loadFacets]);
  useEffect(() => { loadArticles(); }, [loadArticles]);
  useEffect(() => { chatEndRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [chatMessages]);

  // ── 送出文章 ──
  const handleSubmit = async () => {
    if (!inputText.trim()) return;
    setSubmitting(true);
    try {
      const res = await fetch(`${API}/articles`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: inputText, source: inputSource, pub_date: inputDate }),
      });
      if (res.ok) {
        setInputText(''); setInputSource(''); setInputDate('');
        await Promise.all([loadArticles(), loadFacets()]);
      }
    } finally {
      setSubmitting(false);
    }
  };

  // ── 儲存編輯 ──
  const handleSave = async (id, data) => {
    await fetch(`${API}/articles/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    await Promise.all([loadArticles(), loadFacets()]);
  };

  // ── 刪除 ──
  const handleDelete = async (id) => {
    if (!confirm('確定刪除這篇文章？')) return;
    await fetch(`${API}/articles/${id}`, { method: 'DELETE' });
    await loadArticles();
  };

  // ── 對話 ──
  const handleChat = async () => {
    if (!chatQ.trim() || chatLoading) return;
    const q = chatQ.trim();
    setChatQ('');
    setChatMessages(prev => [...prev, { role: 'user', content: q }]);
    setChatLoading(true);
    try {
      const res = await fetch(`${API}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: q,
          tags: filters.tags, units: filters.units,
          weapons: filters.weapons, bases: filters.bases, tactics: filters.tactics,
        }),
      });
      const data = await res.json();
      setChatMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer,
        sources: data.sources,
      }]);
    } finally {
      setChatLoading(false);
    }
  };

  // ── render ──
  return (
    <div className="max-w-full mx-auto px-4 py-4">
      <h1 className="text-xl font-bold text-emerald-400 mb-4">情報知識庫</h1>

      {/* 輸入區 */}
      <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-4 mb-4">
        <div className="text-sm font-semibold text-gray-300 mb-2">新增情報</div>
        <textarea
          value={inputText}
          onChange={e => setInputText(e.target.value)}
          placeholder="貼上新聞或情報文字…（系統將自動分析標籤、部隊、武器、駐地、戰術）"
          rows={4}
          className="w-full bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500 resize-none mb-2"
        />
        <div className="flex flex-wrap gap-2 items-center">
          <input value={inputSource} onChange={e => setInputSource(e.target.value)}
            placeholder="來源（選填）"
            className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500 w-40" />
          <input type="date" value={inputDate} onChange={e => setInputDate(e.target.value)}
            className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500" />
          <button
            onClick={handleSubmit}
            disabled={submitting || !inputText.trim()}
            className="ml-auto px-5 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-sm rounded disabled:opacity-50 flex items-center gap-2"
          >
            {submitting ? (
              <><span className="inline-block w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" /> AI 分析中…</>
            ) : '分析並入庫'}
          </button>
        </div>
      </div>

      {/* 主體：表格 + 對話框 */}
      <div className="flex gap-4" style={{ alignItems: 'flex-start' }}>

        {/* 左側：篩選 + 表格 */}
        <div className="flex-1 min-w-0">
          {/* 篩選列 */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg p-3 mb-3">
            <div className="text-xs font-semibold text-gray-400 mb-2">篩選條件</div>
            <div className="grid grid-cols-2 gap-2 mb-2">
              <input value={filters.keyword} onChange={e => setFilters({ ...filters, keyword: e.target.value })}
                placeholder="關鍵字搜尋…"
                className="col-span-2 bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500" />
              <select value={filters.category} onChange={e => setFilters({ ...filters, category: e.target.value })}
                className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500">
                <option value="">所有分類</option>
                {facets.categories.map(c => <option key={c}>{c}</option>)}
              </select>
              <select value={filters.importance_min} onChange={e => setFilters({ ...filters, importance_min: Number(e.target.value) })}
                className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500">
                <option value={0}>所有重要性</option>
                {[5, 4, 3, 2, 1].map(n => <option key={n} value={n}>≥ {n}★ {IMPORTANCE_LABELS[n]}</option>)}
              </select>
              <input type="date" value={filters.date_from} onChange={e => setFilters({ ...filters, date_from: e.target.value })}
                className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500" />
              <input type="date" value={filters.date_to} onChange={e => setFilters({ ...filters, date_to: e.target.value })}
                className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <MultiSelectInput label="部隊" options={facets.units} selected={filters.units}
                onChange={v => setFilters({ ...filters, units: v })} color="blue" />
              <MultiSelectInput label="武器裝備" options={facets.weapons} selected={filters.weapons}
                onChange={v => setFilters({ ...filters, weapons: v })} color="purple" />
              <MultiSelectInput label="駐地/地點" options={facets.bases} selected={filters.bases}
                onChange={v => setFilters({ ...filters, bases: v })} color="orange" />
              <MultiSelectInput label="攻擊戰術" options={facets.tactics} selected={filters.tactics}
                onChange={v => setFilters({ ...filters, tactics: v })} color="red" />
              <div className="col-span-2">
                <MultiSelectInput label="標籤" options={facets.tags} selected={filters.tags}
                  onChange={v => setFilters({ ...filters, tags: v })} color="emerald" />
              </div>
            </div>
            {(filters.keyword || filters.category || filters.importance_min > 0 ||
              filters.date_from || filters.date_to || filters.tags.length ||
              filters.units.length || filters.weapons.length || filters.bases.length || filters.tactics.length) && (
              <button
                onClick={() => setFilters({ keyword: '', category: '', importance_min: 0, date_from: '', date_to: '', tags: [], units: [], weapons: [], bases: [], tactics: [] })}
                className="mt-2 text-xs text-gray-400 hover:text-red-400 underline">
                清除所有篩選
              </button>
            )}
          </div>

          {/* 表格 */}
          <div className="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg overflow-hidden">
            <div className="flex items-center justify-between px-3 py-2 border-b border-[var(--color-border)]">
              <span className="text-xs text-gray-400">共 {articles.length} 筆</span>
              {loading && <span className="text-xs text-emerald-400 animate-pulse">載入中…</span>}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[var(--color-border)] text-gray-400">
                    <th className="px-3 py-2 text-left w-8">#</th>
                    <th className="px-3 py-2 text-left">標題</th>
                    <th className="px-3 py-2 text-left w-24">分類</th>
                    <th className="px-3 py-2 text-left">部隊</th>
                    <th className="px-3 py-2 text-left">武器</th>
                    <th className="px-3 py-2 text-left">駐地</th>
                    <th className="px-3 py-2 text-left">戰術</th>
                    <th className="px-3 py-2 text-left w-24">重要性</th>
                    <th className="px-3 py-2 text-left w-20">日期</th>
                    <th className="px-3 py-2 w-16"></th>
                  </tr>
                </thead>
                <tbody>
                  {articles.length === 0 && (
                    <tr>
                      <td colSpan={10} className="px-3 py-8 text-center text-gray-500">
                        {loading ? '載入中…' : '尚無情報，請貼上文字入庫'}
                      </td>
                    </tr>
                  )}
                  {articles.map(a => (
                    <tr key={a.id}
                      className="border-b border-[var(--color-border)]/50 hover:bg-[var(--color-bg)]/40 cursor-pointer"
                      onClick={() => setSelectedArticle(a)}>
                      <td className="px-3 py-2 text-gray-500">{a.id}</td>
                      <td className="px-3 py-2 max-w-[200px]">
                        <div className="font-medium text-white truncate">{a.title || '（無標題）'}</div>
                        <div className="text-gray-400 truncate mt-0.5">{a.summary}</div>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {(a.tags || []).slice(0, 3).map(t => <Tag key={t} label={t} color="emerald" />)}
                        </div>
                      </td>
                      <td className="px-3 py-2 text-gray-300 whitespace-nowrap">{a.category}</td>
                      <td className="px-3 py-2"><TagList items={a.units || []} color="blue" /></td>
                      <td className="px-3 py-2"><TagList items={a.weapons || []} color="purple" /></td>
                      <td className="px-3 py-2"><TagList items={a.bases || []} color="orange" /></td>
                      <td className="px-3 py-2"><TagList items={a.tactics || []} color="red" /></td>
                      <td className="px-3 py-2"><Stars n={a.importance} /></td>
                      <td className="px-3 py-2 text-gray-400 whitespace-nowrap">
                        {a.pub_date || a.created_at?.slice(0, 10)}
                      </td>
                      <td className="px-3 py-2" onClick={e => e.stopPropagation()}>
                        <button
                          onClick={() => handleDelete(a.id)}
                          className="text-gray-600 hover:text-red-400 text-base leading-none px-1">
                          🗑
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* 右側：對話框 */}
        <div className="w-80 shrink-0 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg flex flex-col"
          style={{ height: 'calc(100vh - 180px)', position: 'sticky', top: '80px' }}>
          <div className="px-3 py-2 border-b border-[var(--color-border)] flex items-center justify-between">
            <span className="text-sm font-semibold text-emerald-400">AI 情報分析</span>
            <span className="text-xs text-gray-500">Groq · 依篩選範圍</span>
          </div>

          {/* 訊息區 */}
          <div className="flex-1 overflow-y-auto px-3 py-2 space-y-3">
            {chatMessages.length === 0 && (
              <div className="text-xs text-gray-500 text-center pt-8">
                針對知識庫提問<br />
                <span className="text-gray-600">篩選條件將限定查詢範圍</span>
              </div>
            )}
            {chatMessages.map((m, i) => (
              <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[90%] rounded-lg px-3 py-2 text-xs ${
                  m.role === 'user'
                    ? 'bg-emerald-700/40 text-white'
                    : 'bg-[var(--color-bg)] text-gray-200 border border-[var(--color-border)]'
                }`}>
                  <div className="whitespace-pre-wrap">{m.content}</div>
                  {m.sources?.length > 0 && (
                    <div className="mt-2 pt-2 border-t border-white/10">
                      <div className="text-gray-400 mb-1">引用來源：</div>
                      {m.sources.map(s => (
                        <button key={s.id} onClick={() => {
                          const found = articles.find(a => a.id === s.id);
                          if (found) setSelectedArticle(found);
                        }}
                          className="block text-emerald-400 hover:underline">
                          #{s.id} {s.title}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {chatLoading && (
              <div className="flex justify-start">
                <div className="bg-[var(--color-bg)] border border-[var(--color-border)] rounded-lg px-3 py-2 text-xs text-gray-400">
                  <span className="animate-pulse">分析中…</span>
                </div>
              </div>
            )}
            <div ref={chatEndRef} />
          </div>

          {/* 輸入列 */}
          <div className="px-3 py-2 border-t border-[var(--color-border)] flex gap-2">
            <input
              value={chatQ}
              onChange={e => setChatQ(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleChat()}
              placeholder="提問…"
              disabled={chatLoading}
              className="flex-1 bg-[var(--color-bg)] border border-[var(--color-border)] rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500 disabled:opacity-50"
            />
            <button
              onClick={handleChat}
              disabled={chatLoading || !chatQ.trim()}
              className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded disabled:opacity-50">
              送出
            </button>
          </div>
        </div>
      </div>

      {/* 詳細 Modal */}
      {selectedArticle && (
        <ArticleModal
          article={selectedArticle}
          facets={facets}
          onClose={() => setSelectedArticle(null)}
          onSave={handleSave}
        />
      )}
    </div>
  );
}
