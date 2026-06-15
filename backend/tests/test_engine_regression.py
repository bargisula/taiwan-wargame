"""
test_engine_regression.py
─────────────────────────
台海引擎極端案例回歸（路 B：方向性 + 單調性）

跑在真正產出台海數字的 SimulationEngine 上，用程式造極端情境、每組跑多 seed，
對「勝率方向」與「參數單調性」下硬斷言。任一條失敗即非零退出，可進 CI gate。

設計要點：
- 不依賴 scenarios.db；情境用程式 build，零外部資料。
- 自行分類結局：封鎖贏=ECONOMIC_SURRENDER、斬首贏=POLITICAL_COLLAPSE，
  都不在字面 "PLA_WIN" 裡，故不可直接用 win_rates["PLA_WIN"]。
- 相對斷言 + Wilson CI 容差，避免因引擎調校（而非 bug）誤報。
- 關閉隨機事件，隔離單一參數效果。

用法：
    python -m pytest backend/tests/test_engine_regression.py -v
    # 或無 pytest 時直接執行：
    python -m backend.tests.test_engine_regression
"""
from __future__ import annotations
import os
import sys
import math
from pathlib import Path

# 確保 project root 在 sys.path（直接執行時）
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.data.models.scenario import (
    Scenario, ROCPreparation, PLAInitial, ThirdParty, USJapanSupport,
    Environment, Events,
    PLAStrategy, ROCLeadership, PLALeadership, SurpriseLevel,
    SupportLevel, InternationalSanctions, Season,
)
from backend.core.monte_carlo import MonteCarloExecutor

# ── 參數 ────────────────────────────────────────────────────────────────────
N_SEEDS = int(os.environ.get("REGRESSION_SEEDS", "20"))
BASE_SEED = 1000

# 結局分類：哪些結局對哪方有利（字面 PLA_WIN 不含封鎖/斬首勝）
PLA_FAVORABLE = {"PLA_WIN", "POLITICAL_COLLAPSE", "ECONOMIC_SURRENDER"}
ROC_FAVORABLE = {"ROC_WIN"}


# ── 工具 ────────────────────────────────────────────────────────────────────
def make_scenario(
    sid, *,
    strategy=PLAStrategy.AMPHIBIOUS_ASSAULT,
    us_support=SupportLevel.NONE, intervention_day=None,
    roc_leadership=ROCLeadership.MODERATE, reserve=False,
    ammo_days=30, fuel_days=60,
    pla_leadership=PLALeadership.CALCULATED, surprise=SurpriseLevel.NONE,
    sanctions=InternationalSanctions.NONE, season=Season.SPRING,
) -> Scenario:
    """以預設值 + 指定旋鈕造一個情境。隨機事件關閉以隔離參數效果。"""
    return Scenario(
        scenario_id=sid, scenario_name=sid,
        roc_preparation=ROCPreparation(
            reserve_mobilized=reserve, ammo_stockpile_days=ammo_days,
            fuel_reserve_days=fuel_days, leadership=roc_leadership,
        ),
        pla_initial=PLAInitial(
            strategy=strategy, surprise_level=surprise, leadership=pla_leadership,
        ),
        third_party=ThirdParty(
            us_japan_support=USJapanSupport(level=us_support, intervention_day=intervention_day),
            international_sanctions=sanctions,
        ),
        environment=Environment(season=season),
        events=Events(random_events_enabled=False, typhoon_probability=0.0),
    )


def rates(scenario, n=N_SEEDS):
    """跑 n 個 seed，回傳結局分類比率與存活天數摘要。"""
    mc = MonteCarloExecutor(scenario, num_runs=n, base_seed=BASE_SEED, max_workers=1)
    result = mc.run()
    outs = [r.outcome for r in result.runs]
    days = [r.survival_days for r in result.runs]
    reasons = [r.end_reason for r in result.runs]
    return {
        "pla": sum(o in PLA_FAVORABLE for o in outs) / n,
        "roc": sum(o in ROC_FAVORABLE for o in outs) / n,
        "min_days": min(days),
        "mean_days": sum(days) / n,
        "reasons": reasons,
        "outcomes": outs,
    }


def wilson_halfwidth(p, n, z=1.96):
    """Wilson 區間半寬（fraction），作單調性容差。"""
    denom = 1 + z * z / n
    spread = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return spread


def assert_non_decreasing(label, series):
    """series: [(name, rate), ...]。允許下降不超過兩端 Wilson 半寬之和。"""
    for (na, a), (nb, b) in zip(series, series[1:]):
        tol = wilson_halfwidth(a, N_SEEDS) + wilson_halfwidth(b, N_SEEDS)
        assert b >= a - tol, (
            f"[{label}] 單調性違反：{na}({a:.2f}) → {nb}({b:.2f})，"
            f"下降超過容差 {tol:.2f}"
        )


def assert_non_increasing(label, series):
    assert_non_decreasing(label, [(n, 1 - r) for n, r in series])


# ── ① 方向性斷言 ─────────────────────────────────────────────────────────────
def test_roc_advantage_ordering():
    """ROC 極優設定相對 PLA 極優設定，應更偏向 ROC（方向性不變量）。

    註：本斷言刻意只比『相對』方向，不斷言 PLA 極優就會 PLA 勝——因為 v1 只能
    用 Scenario 準備旋鈕，動不了 OOB 兵力балance，實測顯示即使 PLA 極優設定下
    ROC 仍大幅佔優（OOB 主導）。絕對邊界（防禦歸零等）留待能 override OOB 的後續。
    """
    roc_max = rates(make_scenario(
        "reg_roc_max", us_support=SupportLevel.DIRECT, intervention_day=1,
        roc_leadership=ROCLeadership.STRONG, reserve=True, ammo_days=120, fuel_days=180,
        pla_leadership=PLALeadership.CONSERVATIVE, sanctions=InternationalSanctions.SEVERE,
    ))
    pla_max = rates(make_scenario(
        "reg_pla_max", us_support=SupportLevel.NONE,
        roc_leadership=ROCLeadership.WEAK, reserve=False, ammo_days=10, fuel_days=20,
        pla_leadership=PLALeadership.AGGRESSIVE, surprise=SurpriseLevel.HIGH,
    ))
    tol = wilson_halfwidth(roc_max["roc"], N_SEEDS) + wilson_halfwidth(pla_max["roc"], N_SEEDS)
    assert roc_max["roc"] >= pla_max["roc"] - tol, (
        f"ROC 極優設定的 ROC 勝率({roc_max['roc']:.2f}) 竟低於 PLA 極優設定({pla_max['roc']:.2f})")
    assert pla_max["pla"] >= roc_max["pla"] - tol, (
        f"PLA 極優設定的 PLA 勝率({pla_max['pla']:.2f}) 竟低於 ROC 極優設定({roc_max['pla']:.2f})")


def test_blockade_no_capital_fall():
    """封鎖無登陸，不應觸發『台北淪陷』類結束原因。"""
    r = rates(make_scenario("reg_blockade", strategy=PLAStrategy.BLOCKADE))
    bad = [x for x in r["reasons"] if "台北" in x]
    assert not bad, f"BLOCKADE 觸發了登陸式結束：{set(bad)}"


def test_missile_coercion_no_capital_fall():
    """飛彈脅迫無登陸，不應觸發『台北淪陷』。"""
    r = rates(make_scenario("reg_missile", strategy=PLAStrategy.MISSILE_COERCION))
    bad = [x for x in r["reasons"] if "台北" in x]
    assert not bad, f"MISSILE_COERCION 觸發了登陸式結束：{set(bad)}"


def test_blockade_has_win_path():
    """封鎖（強 PLA、無美援）→ PLA 應能走能源絞殺贏（economic_surrender）。

    鎖住輕量 Campaign Phase：封鎖不登陸、跑長視窗，讓能源絞殺成為 PLA 的勝利路徑。
    """
    r = rates(make_scenario(
        "reg_blk_win", strategy=PLAStrategy.BLOCKADE, us_support=SupportLevel.NONE,
        roc_leadership=ROCLeadership.WEAK, pla_leadership=PLALeadership.AGGRESSIVE,
        surprise=SurpriseLevel.HIGH, ammo_days=30, fuel_days=60))
    assert r["pla"] >= 0.6, (
        f"封鎖強 PLA 無美援，PLA 勝率僅 {r['pla']:.2f}（能源絞殺路徑失效？）")


def test_capability_override_helps_or_neutral():
    """能力層：加 ROC 海軍/岸置反艦能力，封鎖威脅下防禦成功率不應下降（容量級反事實的基本正確性）。"""
    sc = make_scenario("reg_cap", strategy=PLAStrategy.BLOCKADE, us_support=SupportLevel.NONE,
                       roc_leadership=ROCLeadership.WEAK, surprise=SurpriseLevel.HIGH,
                       ammo_days=30, fuel_days=60)

    def defense_rate(override):
        mc = MonteCarloExecutor(sc, num_runs=N_SEEDS, base_seed=BASE_SEED, max_workers=1, oob_override=override)
        outs = [r.outcome for r in mc.run().runs]
        nn = len(outs) or 1
        return 1 - sum(o in PLA_FAVORABLE for o in outs) / nn

    base = defense_rate(None)
    boosted = defense_rate({"strength_add": {"NAVAL": 0.4, "COASTAL_MISSILE": 0.4}})
    tol = wilson_halfwidth(base, N_SEEDS) + wilson_halfwidth(boosted, N_SEEDS)
    assert boosted >= base - tol, (
        f"加 ROC 海軍/反艦反而降低防禦成功率：base={base:.2f} boosted={boosted:.2f}")


def test_blockade_us_support_helps_roc():
    """封鎖下，重度美援應降低 PLA 勝率（解封鎖 / 延後能源耗盡）。"""
    none = rates(make_scenario("reg_blk_none", strategy=PLAStrategy.BLOCKADE,
                               us_support=SupportLevel.NONE, intervention_day=3,
                               ammo_days=30, fuel_days=60))
    heavy = rates(make_scenario("reg_blk_heavy", strategy=PLAStrategy.BLOCKADE,
                                us_support=SupportLevel.HEAVY, intervention_day=3,
                                ammo_days=30, fuel_days=60))
    assert heavy["pla"] <= none["pla"], (
        f"重度美援未降低封鎖 PLA 勝率：none={none['pla']:.2f} heavy={heavy['pla']:.2f}")


# ── ② 單調性斷言 ─────────────────────────────────────────────────────────────
def test_us_support_monotonic_helps_roc():
    """美援越強 ⇒ ROC 勝率單調不減。"""
    series = []
    for lvl in [SupportLevel.NONE, SupportLevel.LIGHT, SupportLevel.MEDIUM,
                SupportLevel.HEAVY, SupportLevel.DIRECT]:
        r = rates(make_scenario(f"reg_us_{lvl.value}", us_support=lvl, intervention_day=2))
        series.append((lvl.value, r["roc"]))
    assert_non_decreasing("美援→ROC勝率", series)


def test_more_ammo_longer_survival():
    """彈藥越多 ⇒ 平均存活天數不減。"""
    series = []
    for ammo in [5, 15, 30, 60, 120]:
        r = rates(make_scenario(f"reg_ammo_{ammo}", ammo_days=ammo))
        # 借用 non_decreasing：把天數正規化到 0-1（除以 max_days 上限 30）
        series.append((str(ammo), min(1.0, r["mean_days"] / 30.0)))
    assert_non_decreasing("彈藥→存活天數", series)


def test_pla_leadership_monotonic():
    """PLA 領導越激進 ⇒ ROC 勝率不增。"""
    series = []
    for ld in [PLALeadership.CONSERVATIVE, PLALeadership.CALCULATED, PLALeadership.AGGRESSIVE]:
        r = rates(make_scenario(f"reg_plald_{ld.value}", pla_leadership=ld))
        series.append((ld.value, r["roc"]))
    assert_non_increasing("PLA激進→ROC勝率", series)


def test_sanctions_help_roc():
    """制裁越重 ⇒ PLA 勝率不增。"""
    series = []
    for s in [InternationalSanctions.NONE, InternationalSanctions.MODERATE, InternationalSanctions.SEVERE]:
        r = rates(make_scenario(f"reg_sanc_{s.value}", sanctions=s))
        series.append((s.value, r["pla"]))
    assert_non_increasing("制裁→PLA勝率", series)


# ── ③ 反 bug 護欄 ────────────────────────────────────────────────────────────
def test_no_instant_end():
    """正常情境不應 ≤1 天就結束（引擎 bug 訊號）。"""
    r = rates(make_scenario("reg_baseline"))
    assert r["min_days"] >= 2, f"出現 {r['min_days']} 天即結束的模擬，疑似引擎 bug"


def test_determinism():
    """同 base_seed 重跑，結局序列應完全一致。"""
    sc = make_scenario("reg_determinism")
    a = rates(sc)["outcomes"]
    b = rates(sc)["outcomes"]
    assert a == b, "同 seed 兩次結果不一致，引擎有隱性非決定性"


# ── 純 script 執行（無 pytest 時）────────────────────────────────────────────
def _main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows cp950 console 友善
    except Exception:
        pass
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    print(f"台海引擎回歸測試 · N_SEEDS={N_SEEDS} · {len(tests)} 條\n")
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  [PASS] {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  [FAIL] {t.__name__}\n         {e}")
        except Exception as e:
            failed += 1
            print(f"  [ERR ] {t.__name__}: {e}")
    print(f"\n{'全部通過' if failed == 0 else f'{failed} 條失敗'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(_main())
