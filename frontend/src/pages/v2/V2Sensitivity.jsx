import React from 'react';
import { useNavigate } from 'react-router-dom';
import { CSIS_VARIABLES } from '../../data/v2Campaign';

// 敏感度分析 —— CSIS 式變量表 + 兩層蒙地卡羅架構說明。
// 現況：CSIS 基線數值為對照；接入第一版 sensitivity_analyzer 後以本引擎輸出替換右欄。
export default function V2Sensitivity() {
  const navigate = useNavigate();
  return (
    <div className="max-w-5xl mx-auto px-4 py-6 space-y-6">
      <div>
        <h1 className="text-xl font-bold">敏感度分析</h1>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          結局分布對哪些變量最敏感 —— 把工具從「模擬器」升級為「分析工具」的核心
        </p>
      </div>

      {/* 兩層蒙地卡羅說明 */}
      <div className="p-4 bg-[var(--color-surface)] border border-[var(--color-border)] rounded-lg">
        <h2 className="text-sm font-medium mb-2">兩層蒙地卡羅設計</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="p-3 rounded-lg bg-[var(--color-bg)] border border-[var(--color-border)]">
            <div className="font-bold text-emerald-400">外層 · 認知不確定性</div>
            <div className="text-[var(--color-text-muted)] mt-1">抽 K 組關鍵參數（運力、防空效能、命中率、介入天數…），每組是「一個可能的世界」</div>
          </div>
          <div className="p-3 rounded-lg bg-[var(--color-bg)] border border-[var(--color-border)]">
            <div className="font-bold text-emerald-400">內層 · 偶然不確定性</div>
            <div className="text-[var(--color-text-muted)] mt-1">每組參數跑 N 個 seed，沿用第一版 MonteCarloExecutor</div>
          </div>
          <div className="p-3 rounded-lg bg-[var(--color-bg)] border border-[var(--color-border)]">
            <div className="font-bold text-emerald-400">輸出 · 區間帶</div>
            <div className="text-[var(--color-text-muted)] mt-1">勝率從「單一數字 + CI」變成「參數區間內勝率落在 40%–75%」</div>
          </div>
        </div>
        <div className="mt-3 text-[11px] px-2 py-1.5 rounded bg-amber-900/20 text-amber-400 border border-amber-700/30 inline-block">
          狀態：外層抽樣器待接入（在 MonteCarloExecutor 外包一層迴圈）
        </div>
      </div>

      {/* CSIS 變量表 */}
      <div>
        <h2 className="text-sm font-medium mb-2">CSIS 封鎖情境 · 五組關鍵變量（基線對照）</h2>
        <p className="text-[11px] text-[var(--color-text-muted)] mb-2">
          以下變量取自 CSIS 封鎖情境，僅為內建參考情境之一；其他戰役模式（登陸/斬首/混合）各有不同的關鍵變量。
        </p>
        <div className="overflow-x-auto rounded-lg border border-[var(--color-border)]">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-[var(--color-surface)] text-left text-xs text-[var(--color-text-muted)]">
                <th className="p-3 font-medium">變量</th>
                <th className="p-3 font-medium">調整</th>
                <th className="p-3 font-medium">CSIS 核心結果</th>
              </tr>
            </thead>
            <tbody>
              {CSIS_VARIABLES.map((v) => (
                <tr key={v.variable} className="border-t border-[var(--color-border)]">
                  <td className="p-3 font-medium whitespace-nowrap">{v.variable}</td>
                  <td className="p-3 text-[var(--color-text-muted)] whitespace-nowrap">{v.adjust}</td>
                  <td className="p-3 text-[var(--color-text-muted)]">{v.csisResult}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-[11px] text-[var(--color-text-muted)] mt-2">
          右欄為 CSIS 報告數值，作對照基線。CSIS 結論帶立場，本工具接入後以本引擎輸出替換，讓結論隨參數浮動，並標示對 UN 停火/介入參數的敏感度。
        </p>
      </div>

      <button onClick={() => navigate('/v2/monte-carlo')}
        className="px-4 py-2 text-sm bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors">
        前往蒙地卡羅執行 →
      </button>
    </div>
  );
}
