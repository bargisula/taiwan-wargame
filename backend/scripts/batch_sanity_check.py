"""
batch_sanity_check.py
─────────────────────
對 scenarios.db 的所有情境各跑 1 次模擬，
收集結果後執行合理性檢查，輸出 CSV 與 HTML 報告。

用法（在 taiwan-wargame/ 根目錄執行）：
    python -m backend.scripts.batch_sanity_check
"""

import sys
import os
import csv
import json
import html
from pathlib import Path
from datetime import datetime

# ── 確保 project root 在 sys.path ───────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]   # taiwan-wargame/
sys.path.insert(0, str(ROOT))

from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.data import DEFAULT_DB_PATH
from backend.core.simulation_engine import SimulationEngine

# ═══════════════════════════════════════════════════════════════════════════
# 1. 執行所有情境
# ═══════════════════════════════════════════════════════════════════════════

SEED = 42   # 固定種子，讓每次跑出來可重現

def run_all(db_path=DEFAULT_DB_PATH, seed=SEED):
    repo = ScenarioRepository(db_path)
    scenarios = repo.list_all()
    print(f"找到 {len(scenarios)} 個情境，開始執行...\n")

    results = []
    for sc in scenarios:
        try:
            engine = SimulationEngine(sc, seed=seed)
            r = engine.run()

            # 萃取關鍵欄位
            row = {
                # ── 情境識別 ──
                "scenario_id":   sc.scenario_id,
                "scenario_name": sc.scenario_name,

                # ── 情境關鍵參數 ──
                "strategy":        sc.pla_initial.strategy.value,
                "campaign_plan":   sc.pla_initial.campaign_plan.value,
                "pla_leadership":  getattr(sc.pla_initial, "leadership", "CALCULATED"),
                "surprise_level":  getattr(sc.pla_initial, "surprise_level", "NONE"),
                "roc_leadership":  getattr(sc.roc_preparation, "leadership", "MODERATE"),
                "reserve":         sc.roc_preparation.reserve_mobilized,
                "ammo_days":       sc.roc_preparation.ammo_stockpile_days,
                "fuel_days":       sc.roc_preparation.fuel_reserve_days,
                "season":          sc.environment.season.value,
                "typhoon_prob":    sc.events.typhoon_probability,
                "us_support":      sc.third_party.us_japan_support.level.value,
                "sanctions":       getattr(sc.third_party, "international_sanctions", "NONE"),

                # ── 模擬結果 ──
                "outcome":         r["outcome"],
                "end_reason":      r["end_reason"],
                "days":            r["survival_days"],
                "turns":           r["total_turns"],
                "roc_strength":    r["roc_total_strength"],
                "pla_strength":    r["pla_total_strength"],
                "engagements":     r["combat_engagements"],
            }
            results.append(row)
            winner = "🟢 ROC" if r["outcome"] == "ROC_WIN" else ("🔴 PLA" if r["outcome"] == "PLA_WIN" else "⚪ 平局")
            print(f"  [{sc.scenario_id[:30]:<30}]  {winner}  {r['end_reason'][:40]}  ({r['survival_days']}天)")

        except Exception as e:
            print(f"  ❌ {sc.scenario_id} 執行失敗: {e}")
            results.append({"scenario_id": sc.scenario_id, "scenario_name": sc.scenario_name,
                             "outcome": "ERROR", "end_reason": str(e),
                             "days": 0, "turns": 0})

    return results


# ═══════════════════════════════════════════════════════════════════════════
# 2. 合理性檢查規則
# ═══════════════════════════════════════════════════════════════════════════

def _val(row, key):
    v = row.get(key, "")
    return v.value if hasattr(v, "value") else str(v)

CHECKS = [
    {
        "id":   "C01",
        "desc": "颱風高機率(≥0.4) + 夏季 → PLA 登陸應極度困難，預期 ROC 勝",
        "cond": lambda r: float(r.get("typhoon_prob", 0)) >= 0.4 and r.get("season") == "SUMMER",
        "expect_roc_win": True,
    },
    {
        "id":   "C02",
        "desc": "冬季登陸(WINTER) → 海況惡劣，PLA 不應輕易贏",
        "cond": lambda r: r.get("season") == "WINTER" and r.get("strategy") == "AMPHIBIOUS_ASSAULT",
        "expect_roc_win": True,
    },
    {
        "id":   "C03",
        "desc": "美日 DIRECT 介入 → ROC 應有壓倒性優勢",
        "cond": lambda r: r.get("us_support") == "DIRECT",
        "expect_roc_win": True,
    },
    {
        "id":   "C04",
        "desc": "BLOCKADE 策略 → 不應觸發『台北淪陷』（無登陸）",
        "cond": lambda r: r.get("strategy") == "BLOCKADE",
        "expect_roc_win": None,   # 不限勝負，只查 end_reason
        "forbidden_reason_kw": "台北",
    },
    {
        "id":   "C05",
        "desc": "MISSILE_COERCION 策略 → 不應觸發『台北淪陷』",
        "cond": lambda r: r.get("strategy") == "MISSILE_COERCION",
        "expect_roc_win": None,
        "forbidden_reason_kw": "台北",
    },
    {
        "id":   "C06",
        "desc": "SEVERE 制裁 → PLA 補給極差，不應在短時間內（≤10天）獲勝",
        "cond": lambda r: str(r.get("sanctions")) == "SEVERE" and r.get("outcome") == "PLA_WIN",
        "expect_roc_win": None,
        "min_days": 11,   # 若 PLA 贏，至少要撐超過 10 天
    },
    {
        "id":   "C07",
        "desc": "ROC 彈藥極低(≤15天) + 未動員 → 應在彈藥耗盡前失守",
        "cond": lambda r: int(r.get("ammo_days", 99)) <= 15 and not r.get("reserve"),
        "expect_roc_win": False,   # 預期 PLA 勝
    },
    {
        "id":   "C08",
        "desc": "PLA 激進(AGGRESSIVE) + 高奇襲(HIGH) + ROC 軟弱(WEAK) + 無美援 → PLA 應強勢",
        "cond": lambda r: (str(r.get("pla_leadership")) == "AGGRESSIVE"
                           and str(r.get("surprise_level")) == "HIGH"
                           and str(r.get("roc_leadership")) == "WEAK"
                           and r.get("us_support") == "NONE"),
        "expect_roc_win": False,
    },
    {
        "id":   "C09",
        "desc": "PLA 保守(CONSERVATIVE) + ROC 強硬(STRONG) + 已動員 → ROC 應佔優",
        "cond": lambda r: (str(r.get("pla_leadership")) == "CONSERVATIVE"
                           and str(r.get("roc_leadership")) == "STRONG"
                           and r.get("reserve") == True),
        "expect_roc_win": True,
    },
    {
        "id":   "C10",
        "desc": "模擬天數異常短（≤3天）→ 可能有引擎 bug",
        "cond": lambda r: int(r.get("days", 99)) <= 3 and r.get("outcome") != "ERROR",
        "expect_roc_win": None,
        "flag_always": True,   # 不管勝負，一律標記
    },
]


def run_checks(results):
    """回傳每個情境的檢查結果 list"""
    check_results = []
    for row in results:
        flags = []
        for chk in CHECKS:
            try:
                if not chk["cond"](row):
                    continue
            except Exception:
                continue

            outcome = row.get("outcome", "")
            is_roc_win = (outcome == "ROC_WIN")
            end_reason = row.get("end_reason", "")
            days = int(row.get("days", 0))

            triggered = False

            if chk.get("flag_always"):
                triggered = True

            elif chk.get("expect_roc_win") is True and not is_roc_win:
                triggered = True

            elif chk.get("expect_roc_win") is False and is_roc_win:
                triggered = True

            elif chk.get("forbidden_reason_kw") and chk["forbidden_reason_kw"] in end_reason:
                triggered = True

            elif chk.get("min_days") and days < chk["min_days"]:
                triggered = True

            if triggered:
                flags.append(f"{chk['id']}: {chk['desc']}")

        check_results.append(flags)
    return check_results


# ═══════════════════════════════════════════════════════════════════════════
# 3. 輸出 CSV
# ═══════════════════════════════════════════════════════════════════════════

CSV_FIELDS = [
    "scenario_id", "scenario_name",
    "strategy", "campaign_plan", "pla_leadership", "surprise_level",
    "roc_leadership", "reserve", "ammo_days", "fuel_days",
    "season", "typhoon_prob", "us_support", "sanctions",
    "outcome", "end_reason", "days", "turns",
    "roc_strength", "pla_strength", "engagements", "flags",
]

def write_csv(results, check_results, out_path):
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row, flags in zip(results, check_results):
            r = dict(row)
            r["flags"] = " | ".join(flags) if flags else ""
            writer.writerow({k: r.get(k, "") for k in CSV_FIELDS})
    print(f"\n✅ CSV 已輸出：{out_path}")


# ═══════════════════════════════════════════════════════════════════════════
# 4. 輸出 HTML 報告
# ═══════════════════════════════════════════════════════════════════════════

def write_html(results, check_results, out_path):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total = len(results)
    roc_wins  = sum(1 for r in results if r.get("outcome") == "ROC_WIN")
    pla_wins  = sum(1 for r in results if r.get("outcome") == "PLA_WIN")
    errors    = sum(1 for r in results if r.get("outcome") == "ERROR")
    anomalies = sum(1 for f in check_results if f)

    rows_html = []
    for row, flags in zip(results, check_results):
        outcome = row.get("outcome", "")
        bg = ""
        if flags:                          bg = "background:#2a1a1a;"
        elif outcome == "ROC_WIN":         bg = "background:#0d1f12;"
        elif outcome == "PLA_WIN":         bg = "background:#1f0d0d;"

        outcome_chip = {
            "ROC_WIN":  '<span style="color:#3fb950;font-weight:600">● ROC 勝</span>',
            "PLA_WIN":  '<span style="color:#f85149;font-weight:600">● PLA 勝</span>',
            "STALEMATE":'<span style="color:#8b949e;font-weight:600">● 平局</span>',
            "ERROR":    '<span style="color:#d29922;font-weight:600">⚠ 錯誤</span>',
        }.get(outcome, outcome)

        flag_html = ""
        if flags:
            flag_html = "<br>".join(
                f'<span style="color:#f85149;font-size:11px">⚠ {html.escape(f)}</span>'
                for f in flags
            )
        else:
            flag_html = '<span style="color:#3fb950;font-size:11px">✓ 正常</span>'

        def e(k): return html.escape(str(row.get(k, "")))

        rows_html.append(f"""
<tr style="{bg}">
  <td style="font-size:11px;color:#8b949e">{e('scenario_id')}</td>
  <td>{e('scenario_name')}</td>
  <td><code>{e('strategy')}</code></td>
  <td><code>{e('pla_leadership')}</code></td>
  <td><code>{e('surprise_level')}</code></td>
  <td><code>{e('roc_leadership')}</code></td>
  <td>{'✓' if row.get('reserve') else '✗'}</td>
  <td>{e('ammo_days')}天</td>
  <td>{e('season')}</td>
  <td>{e('typhoon_prob')}</td>
  <td><code>{e('us_support')}</code></td>
  <td><code>{e('sanctions')}</code></td>
  <td>{outcome_chip}</td>
  <td style="font-size:11px;color:#8b949e">{e('end_reason')}</td>
  <td>{e('days')}天</td>
  <td>{flag_html}</td>
</tr>""")

    html_content = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<title>台海兵推 — 32情境合理性報告</title>
<style>
  body {{ background:#0d1117; color:#e6edf3; font-family:-apple-system,sans-serif; font-size:13px; padding:24px; }}
  h1 {{ color:#3fb950; font-size:1.4rem; margin-bottom:4px; }}
  .meta {{ color:#8b949e; font-size:12px; margin-bottom:20px; }}
  .stats {{ display:flex; gap:16px; margin-bottom:20px; flex-wrap:wrap; }}
  .stat {{ background:#161b22; border:1px solid #30363d; border-radius:8px; padding:10px 18px; }}
  .stat .n {{ font-size:1.8rem; font-weight:700; }}
  .stat .l {{ font-size:11px; color:#8b949e; }}
  .green {{ color:#3fb950; }} .red {{ color:#f85149; }} .yellow {{ color:#d29922; }}
  table {{ width:100%; border-collapse:collapse; font-size:12px; }}
  th {{ background:#161b22; color:#3fb950; padding:8px 10px; text-align:left; border-bottom:2px solid #30363d; white-space:nowrap; position:sticky; top:0; }}
  td {{ padding:7px 10px; border-bottom:1px solid #21262d; vertical-align:top; }}
  tr:hover td {{ background:rgba(255,255,255,0.03); }}
  code {{ background:#0d1117; padding:1px 5px; border-radius:4px; color:#79c0ff; font-size:11px; border:1px solid #30363d; }}
  .legend {{ display:flex; gap:16px; margin-bottom:12px; font-size:11px; color:#8b949e; }}
  .legend span {{ display:inline-block; width:12px; height:12px; border-radius:2px; margin-right:4px; vertical-align:middle; }}
</style>
</head>
<body>
<h1>🗺️ 台海兵推 — 32 情境合理性報告</h1>
<div class="meta">產生時間：{now} ｜ 固定種子：{SEED}</div>

<div class="stats">
  <div class="stat"><div class="n">{total}</div><div class="l">總情境數</div></div>
  <div class="stat"><div class="n green">{roc_wins}</div><div class="l">ROC 勝</div></div>
  <div class="stat"><div class="n red">{pla_wins}</div><div class="l">PLA 勝</div></div>
  <div class="stat"><div class="n yellow">{errors}</div><div class="l">執行錯誤</div></div>
  <div class="stat"><div class="n {'red' if anomalies else 'green'}">{anomalies}</div><div class="l">有異常標記</div></div>
</div>

<div class="legend">
  <div><span style="background:#2a1a1a"></span>有異常標記（需檢查）</div>
  <div><span style="background:#0d1f12"></span>ROC 勝</div>
  <div><span style="background:#1f0d0d"></span>PLA 勝</div>
</div>

<div style="overflow-x:auto">
<table>
<thead>
<tr>
  <th>情境 ID</th><th>情境名稱</th>
  <th>PLA 策略</th><th>PLA 領導</th><th>奇襲</th>
  <th>ROC 領導</th><th>動員</th><th>彈藥</th>
  <th>季節</th><th>颱風機率</th>
  <th>美援</th><th>制裁</th>
  <th>結果</th><th>原因</th><th>天數</th>
  <th>合理性檢查</th>
</tr>
</thead>
<tbody>
{"".join(rows_html)}
</tbody>
</table>
</div>

<div style="margin-top:24px; padding:16px; background:#161b22; border:1px solid #30363d; border-radius:8px;">
  <div style="color:#3fb950; font-size:12px; font-weight:600; margin-bottom:10px">檢查規則說明</div>
  {"".join(f'<div style="font-size:11px; color:#8b949e; margin-bottom:4px"><b style="color:#79c0ff">{c["id"]}</b>：{html.escape(c["desc"])}</div>' for c in CHECKS)}
</div>

</body>
</html>"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"✅ HTML 已輸出：{out_path}")


# ═══════════════════════════════════════════════════════════════════════════
# 5. 主程式
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    out_dir = ROOT / "backend" / "scripts" / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    results = run_all()
    check_results = run_checks(results)

    # 印出異常摘要
    print("\n" + "─" * 60)
    print("合理性檢查結果：")
    any_flag = False
    for row, flags in zip(results, check_results):
        if flags:
            any_flag = True
            print(f"\n  ⚠  {row['scenario_id']} ({row.get('outcome','')}, {row.get('days',0)}天)")
            for f in flags:
                print(f"     → {f}")
    if not any_flag:
        print("  ✅ 所有情境均通過合理性檢查")

    # 輸出檔案
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    write_csv(results, check_results, out_dir / f"sanity_{stamp}.csv")
    write_html(results, check_results, out_dir / f"sanity_{stamp}.html")
    print("\n完成。")
