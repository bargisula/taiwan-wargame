#!/usr/bin/env python3
"""
run.py — 台海兵推簡化版 CLI 入口
─────────────────────────────────

輸入一個情境 YAML（見 backend/scenarios/），跑蒙地卡羅模擬，輸出：
  1. 終端機的人類可讀摘要
  2. reports/<scenario_id>_<timestamp>.json（完整統計 + 固定參數 + 每一次模擬的原始資料，供重現驗證）
  3. reports/<scenario_id>_<timestamp>.md（可直接貼進報告的摘要草稿）
  4. reports/<scenario_id>_<timestamp>_runs.csv（每一次模擬一列的原始資料表，方法論要交代
     「N 次裡面到底變了什麼」時用這份佐證：情境參數全部固定，唯一變動的是隨機種子）

用法：
    python run.py backend/scenarios/baseline_2026.yaml
    python run.py backend/scenarios/baseline_2026.yaml --runs 200 --seed 42

固定 --seed 才能重現同一組結果；不指定則每次跑會有正常的蒙地卡羅抽樣誤差。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

# Windows 主控台預設編碼常常不是 UTF-8（例如 cp950），
# 這裡強制輸出用 UTF-8，避免中文在終端機/重新導向到檔案時變亂碼。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description="跑一個台海兵推情境的蒙地卡羅模擬")
    parser.add_argument("scenario", help="情境 YAML 檔路徑，例如 backend/scenarios/baseline_2026.yaml")
    parser.add_argument("--runs", type=int, default=200, help="蒙地卡羅次數（預設 200）")
    parser.add_argument("--seed", type=int, default=42, help="固定種子，確保可重現（預設 42）")
    parser.add_argument("--workers", type=int, default=4, help="平行工作數（預設 4）")
    parser.add_argument("--out-dir", default="reports", help="輸出資料夾（預設 reports/）")
    args = parser.parse_args()

    from backend.core.config_loader import load_scenario_from_yaml
    from backend.core.monte_carlo import MonteCarloExecutor

    scenario_path = Path(args.scenario)
    if not scenario_path.exists():
        print(f"❌ 找不到情境檔：{scenario_path}")
        sys.exit(1)

    scenario = load_scenario_from_yaml(scenario_path)

    print(f"=== {scenario.scenario_name}（{scenario.scenario_id}） ===")
    print(f"PLA 戰略：{scenario.pla_initial.strategy.value}")
    print(f"美日支援：{scenario.third_party.us_japan_support.level.value}")
    print(f"跑 {args.runs} 次蒙地卡羅，固定種子 {args.seed}...")

    t0 = time.time()
    mc = MonteCarloExecutor(scenario, num_runs=args.runs, base_seed=args.seed, max_workers=args.workers)
    result = mc.run()
    elapsed = time.time() - t0

    stats = result.stats
    runs = [asdict(r) for r in result.runs]
    fixed_params = scenario.model_dump(mode="json")

    out_dir = ROOT / args.out_dir
    out_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"{scenario.scenario_id}_{timestamp}"

    # ── 1. JSON：完整統計 + 固定參數 + 每次模擬原始資料，供重現驗證 ──────────
    json_path = out_dir / f"{base_name}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "scenario_id": scenario.scenario_id,
            "scenario_name": scenario.scenario_name,
            "num_runs": args.runs,
            "base_seed": args.seed,
            "elapsed_seconds": round(elapsed, 1),
            "fixed_parameters": fixed_params,
            "stats": stats,
            "runs": runs,
        }, f, ensure_ascii=False, indent=2)

    # ── 2. CSV：每一次模擬一列，交代「N 次裡到底變了什麼」的原始佐證 ─────────
    csv_path = out_dir / f"{base_name}_runs.csv"
    csv_cols = [
        "run_index", "seed", "outcome", "end_reason", "survival_days", "total_turns",
        "roc_units_remaining", "pla_units_remaining",
        "roc_total_strength", "pla_total_strength", "combat_engagements",
    ]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_cols, extrasaction="ignore")
        writer.writeheader()
        for r in runs:
            writer.writerow(r)

    # ── 3. Markdown：可直接貼進報告的摘要草稿 ──────────────────────────────
    md_path = out_dir / f"{base_name}.md"
    md = _render_markdown(scenario, args, stats, elapsed, runs, csv_path.name)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)

    # ── 4. 終端機摘要 ──────────────────────────────────────────────────────
    print()
    print("結局分布：")
    for outcome, info in stats.get("outcome_distribution", {}).items():
        print(f"  {outcome:<24} {info['count']:>4} 次  ({info['rate']}%)")
    sd = stats.get("survival_days", {})
    print(f"\n平均持續天數：{sd.get('mean')} 天（{sd.get('min')}–{sd.get('max')} 天）")
    print(f"\n耗時 {elapsed:.1f} 秒")
    print(f"\n已輸出：\n  {json_path}\n  {csv_path}\n  {md_path}")


def _enum_val(obj, attr, default):
    """取出欄位值；是 Enum 就取 .value，不是就照印，欄位不存在就用 default。"""
    v = getattr(obj, attr, default)
    return getattr(v, "value", v)


def _render_markdown(scenario, args, stats, elapsed, runs, csv_filename) -> str:
    lines = []
    lines.append(f"# {scenario.scenario_name}（{scenario.scenario_id}）\n")
    lines.append(f"> {scenario.description}\n" if getattr(scenario, "description", None) else "")
    lines.append("## 情境設定（本次執行全程固定，不隨模擬次數改變）\n")
    lines.append(f"- PLA 戰略：`{scenario.pla_initial.strategy.value}`")
    lines.append(f"- PLA 領導風格：`{_enum_val(scenario.pla_initial, 'leadership', 'CALCULATED')}`")
    lines.append(f"- PLA 突襲程度：`{_enum_val(scenario.pla_initial, 'surprise_level', 'NONE')}`")
    lines.append(f"- ROC 領導風格：`{_enum_val(scenario.roc_preparation, 'leadership', 'MODERATE')}`")
    lines.append(f"- ROC 預備役動員：`{scenario.roc_preparation.reserve_mobilized}`")
    lines.append(f"- ROC 彈藥儲備：`{scenario.roc_preparation.ammo_stockpile_days} 天`")
    lines.append(f"- ROC 燃料儲備：`{scenario.roc_preparation.fuel_reserve_days} 天`")
    lines.append(f"- 美日支援：`{scenario.third_party.us_japan_support.level.value}`")
    lines.append(f"- 季節：`{scenario.environment.season.value}`")
    lines.append(f"- 隨機事件：`{'開啟' if scenario.events.random_events_enabled else '關閉'}`"
                 + (f"，颱風機率 `{scenario.events.typhoon_probability}`" if scenario.events.random_events_enabled else ""))
    lines.append("")
    lines.append(
        "完整參數定義見同一批輸出裡的 `.json` 檔（`fixed_parameters` 欄位）或原始情境檔 "
        f"`{Path(args.scenario).name}`。\n"
    )
    lines.append("## 方法論\n")
    lines.append(
        "**蒙地卡羅模擬的核心邏輯：情境參數（上面那些）全部固定不變，"
        f"唯一在 {args.runs} 次模擬之間變動的是亂數種子**（本次用 `{args.seed}` 起算，"
        f"依序為 {args.seed}, {args.seed + 1}, ... {args.seed + args.runs - 1}）。"
        "種子只驅動模擬過程中的隨機成分（如目標選擇的加權隨機、事件觸發），"
        "不改變任何情境假設——這樣統計出來的分布，反映的是「同一組假設下，因為戰場上的偶然性，"
        "結果會怎麼分散」，不是在比較不同假設。\n"
    )
    lines.append(
        "戰鬥引擎的目標選擇、撤退、戰役視窗等行為邏輯，定義在 `backend/config/behavior_config.yaml`、"
        "`victory_config.yaml`、`terrain_config.yaml`——這些設定檔本身就是可審閱的方法論文件，"
        "不是黑箱模型。\n"
    )
    lines.append(
        f"**每一次模擬的原始資料**（種子、結局、持續天數、交戰次數等）列在 `{csv_filename}`，"
        "可自行驗證上面的彙總統計是不是算對了。\n"
    )
    lines.append(f"本次執行：**{args.runs} 次模擬，固定種子 {args.seed}**（重跑同樣參數會得到完全相同的結果）。\n")
    lines.append("## 結果\n")
    lines.append("| 結局 | 次數 | 比例 |")
    lines.append("|---|---|---|")
    for outcome, info in stats.get("outcome_distribution", {}).items():
        lines.append(f"| {outcome} | {info['count']} | {info['rate']}% |")
    sd = stats.get("survival_days", {})
    lines.append("")
    lines.append(f"平均持續 **{sd.get('mean')} 天**（範圍 {sd.get('min')}–{sd.get('max')} 天）。\n")

    lines.append("## 原始資料樣本（前 10 次，完整清單見 CSV）\n")
    lines.append("| # | 種子 | 結局 | 持續天數 | 交戰次數 |")
    lines.append("|---|---|---|---|---|")
    for r in runs[:10]:
        lines.append(
            f"| {r['run_index']} | {r['seed']} | {r['outcome']} | "
            f"{r['survival_days']} | {r['combat_engagements']} |"
        )
    lines.append(f"\n（共 {len(runs)} 次，全部列在 `{csv_filename}`）\n")

    lines.append("## 侷限與下一步\n")
    lines.append(
        "- PLA 的目標選擇會依戰略調整，但 ROC 目前仍用單一固定權重防守，沒有對應的戰略分化。\n"
        "- PLA 戰略在情境開始時就固定，不會依戰況中途切換（沒有動態決策引擎）。\n"
        "- 子區域地形、補給線邏輯、網路戰等變數尚未完全接入引擎。\n"
        "- 以上假設與參數皆為研究設計，不代表任何實際軍事評估或政策立場。\n"
    )
    return "\n".join(l for l in lines if l is not None)


if __name__ == "__main__":
    main()
