#!/usr/bin/env python3
"""
run.py — 台海兵推簡化版 CLI 入口
─────────────────────────────────

輸入一個情境 YAML（見 backend/scenarios/），跑蒙地卡羅模擬，輸出：
  1. 終端機的人類可讀摘要
  2. reports/<scenario_id>_<timestamp>.json（完整統計，供程式讀取/重現驗證）
  3. reports/<scenario_id>_<timestamp>.md（可直接貼進報告的摘要草稿）

用法：
    python run.py backend/scenarios/baseline_2026.yaml
    python run.py backend/scenarios/baseline_2026.yaml --runs 200 --seed 42

固定 --seed 才能重現同一組結果；不指定則每次跑會有正常的蒙地卡羅抽樣誤差。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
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
    out_dir = ROOT / args.out_dir
    out_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"{scenario.scenario_id}_{timestamp}"

    # ── 1. JSON：完整統計，供重現驗證 ──────────────────────────────────────
    json_path = out_dir / f"{base_name}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "scenario_id": scenario.scenario_id,
            "scenario_name": scenario.scenario_name,
            "num_runs": args.runs,
            "base_seed": args.seed,
            "elapsed_seconds": round(elapsed, 1),
            "stats": stats,
        }, f, ensure_ascii=False, indent=2)

    # ── 2. Markdown：可直接貼進報告的摘要草稿 ──────────────────────────────
    md_path = out_dir / f"{base_name}.md"
    md = _render_markdown(scenario, args, stats, elapsed)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)

    # ── 3. 終端機摘要 ──────────────────────────────────────────────────────
    print()
    print("結局分布：")
    for outcome, info in stats.get("outcome_distribution", {}).items():
        print(f"  {outcome:<24} {info['count']:>4} 次  ({info['rate']}%)")
    sd = stats.get("survival_days", {})
    print(f"\n平均持續天數：{sd.get('mean')} 天（{sd.get('min')}–{sd.get('max')} 天）")
    print(f"\n耗時 {elapsed:.1f} 秒")
    print(f"\n已輸出：\n  {json_path}\n  {md_path}")


def _render_markdown(scenario, args, stats, elapsed) -> str:
    lines = []
    lines.append(f"# {scenario.scenario_name}（{scenario.scenario_id}）\n")
    lines.append(f"> {scenario.description}\n" if getattr(scenario, "description", None) else "")
    lines.append("## 情境設定\n")
    lines.append(f"- PLA 戰略：`{scenario.pla_initial.strategy.value}`")
    lines.append(f"- 美日支援：`{scenario.third_party.us_japan_support.level.value}`")
    lines.append(f"- 季節：`{scenario.environment.season.value}`")
    lines.append("")
    lines.append("## 方法論\n")
    lines.append(
        "蒙地卡羅模擬：固定情境參數，用不同隨機種子跑 N 次，統計結局分布與信賴區間。\n"
        "戰鬥引擎的目標選擇、撤退、戰役視窗等行為邏輯，定義在 `backend/config/behavior_config.yaml`、"
        "`victory_config.yaml`、`terrain_config.yaml`——這些設定檔本身就是可審閱的方法論文件，"
        "不是黑箱模型。\n"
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
