"""
verify_phase_a.py
─────────────────
台海引擎可信度地基 — Phase A 驗收腳本。
一條命令跑出所有可信度證據，供使用者自行查驗（不必信我的口頭結論）。

    venv\\Scripts\\python.exe -m backend.scripts.verify_phase_a

每個數字都可改 seed/參數重跑核對。
"""
from __future__ import annotations
import sys, os
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("REGRESSION_SEEDS", "12")  # 驗收用較少 seed 換速度
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from backend.core.monte_carlo import MonteCarloExecutor
from backend.tests import test_engine_regression as reg
from backend.tests.test_engine_regression import (
    make_scenario, PLAStrategy, SupportLevel, ROCLeadership, PLALeadership, SurpriseLevel,
)

N = 30


def section(t):
    print("\n" + "=" * 66 + f"\n  {t}\n" + "=" * 66)


def outcomes(tag, **kw):
    sc = make_scenario(tag, **kw)
    r = MonteCarloExecutor(sc, num_runs=N, base_seed=2000, max_workers=1).run()
    oc = Counter(x.outcome for x in r.runs)
    return oc, round(sum(x.survival_days for x in r.runs) / N, 1)


def main():
    # ── 1. 回歸：11 條硬斷言 ───────────────────────────────────────────────
    section("1. 可信度回歸 — 11 條硬斷言（任一失敗 = 引擎退步）")
    tests = [v for k, v in sorted(vars(reg).items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"   [PASS] {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"   [FAIL] {t.__name__}: {e}")
    print(f"   → {'全部通過 ✓' if not failed else f'{failed} 條失敗 ✗'}")

    # ── 2. 戰略分化 ───────────────────────────────────────────────────────
    section("2. 戰略走對路（強 PLA：無美援 / 弱 ROC / 激進 / 高奇襲）")
    strong = dict(us_support=SupportLevel.NONE, roc_leadership=ROCLeadership.WEAK,
                  pla_leadership=PLALeadership.AGGRESSIVE, surprise=SurpriseLevel.HIGH,
                  ammo_days=10, fuel_days=20)
    for name, strat, expect in [
        ("封鎖",     PLAStrategy.BLOCKADE,           "PLA 走能源絞殺贏 (ECONOMIC_SURRENDER)"),
        ("飛彈脅迫", PLAStrategy.MISSILE_COERCION,   "逼不出決定，ROC 守住"),
        ("兩棲突擊", PLAStrategy.AMPHIBIOUS_ASSAULT, "公認極難，苦戰僵局"),
    ]:
        oc, days = outcomes(f"v_{strat.value}", strategy=strat, **strong)
        print(f"   {name:8} {dict(oc)}  avg={days}天")
        print(f"            ↳ 預期：{expect}")

    # ── 3. 封鎖對美援梯度 ─────────────────────────────────────────────────
    section("3. 封鎖對美援呈梯度（能源耗盡日越拉越晚 = 可辯護的 CSIS 式結論）")
    for lvl in [SupportLevel.NONE, SupportLevel.MEDIUM, SupportLevel.HEAVY, SupportLevel.DIRECT]:
        oc, days = outcomes(f"v_blk_{lvl.value}", strategy=PLAStrategy.BLOCKADE,
                            us_support=lvl, intervention_day=3, ammo_days=30, fuel_days=60)
        pla = sum(c for o, c in oc.items()
                  if o in ("ECONOMIC_SURRENDER", "PLA_WIN", "POLITICAL_COLLAPSE"))
        print(f"   美援 {lvl.value:8} PLA勝率={pla / N:.0%}  能源耗盡平均={days}天")

    print("\n驗收完成。改 seed（base_seed）或參數重跑，數字應穩定且方向一致。")


if __name__ == "__main__":
    main()
