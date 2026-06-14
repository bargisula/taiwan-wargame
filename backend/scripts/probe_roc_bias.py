"""
probe_roc_bias.py
─────────────────
診斷：回歸測試發現「PLA 極優情境下 ROC 仍勝 ~90%」。
本探針縮放 OOB 兵力，看 ROC 勝率是否隨兵力比合理變化。

- 健康引擎：ROC 兵力越縮，ROC 勝率應單調下降，最終 PLA 勝。
- 真 bug：即使 ROC 兵力砍到 0.1/0.0，ROC 仍大勝 → 戰鬥對兵力比不敏感。

做法：monkeypatch 模組級 _load_yaml，於載入 oob_config 時縮放各方 strength/firepower/defense。
情境固定用 PLA 極優設定（無美援、ROC 軟弱、低彈藥、PLA 激進+高奇襲）。

用法：
    venv\\Scripts\\python.exe -m backend.scripts.probe_roc_bias
"""
from __future__ import annotations
import sys
import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from backend.core import simulation_engine as se
from backend.core.monte_carlo import MonteCarloExecutor
from backend.tests.test_engine_regression import (
    make_scenario, PLA_FAVORABLE, ROC_FAVORABLE,
    PLAStrategy, SupportLevel, ROCLeadership, PLALeadership, SurpriseLevel,
)

import os
N = int(os.environ.get("PROBE_SEEDS", "16"))
BASE_SEED = 2000
_SCALE_KEYS = ("strength", "firepower", "defense")
_orig_load = se._load_yaml


def install_scaler(roc_scale=1.0, pla_scale=1.0):
    def loader(filename):
        data = _orig_load(filename)
        if filename == "oob_config.yaml":
            data = copy.deepcopy(data)
            for side, sc in (("roc_forces", roc_scale), ("pla_forces", pla_scale)):
                if sc == 1.0:
                    continue
                for f in data.get(side, []):
                    for k in _SCALE_KEYS:
                        if isinstance(f.get(k), (int, float)):
                            f[k] = f[k] * sc
        return data
    se._load_yaml = loader


def restore():
    se._load_yaml = _orig_load


def pla_max_scenario(tag):
    return make_scenario(
        tag, strategy=PLAStrategy.AMPHIBIOUS_ASSAULT,
        us_support=SupportLevel.NONE,
        roc_leadership=ROCLeadership.WEAK, reserve=False, ammo_days=10, fuel_days=20,
        pla_leadership=PLALeadership.AGGRESSIVE, surprise=SurpriseLevel.HIGH,
    )


def measure(tag):
    mc = MonteCarloExecutor(pla_max_scenario(tag), num_runs=N, base_seed=BASE_SEED, max_workers=1)
    result = mc.run()
    outs = [r.outcome for r in result.runs]
    days = [r.survival_days for r in result.runs]
    roc = sum(o in ROC_FAVORABLE for o in outs) / N
    pla = sum(o in PLA_FAVORABLE for o in outs) / N
    return roc, pla, sum(days) / N


def sweep(label, **kw_factory):
    print(f"\n=== {label} (PLA 極優情境, N={N}) ===")
    print(f"{'scale':>6} | {'ROC勝率':>7} | {'PLA勝率':>7} | {'平均天數':>7}")
    print("-" * 40)
    for s in [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2]:
        install_scaler(**{kw_factory["key"]: s})
        try:
            roc, pla, mdays = measure(f"probe_{kw_factory['key']}_{s}")
        finally:
            restore()
        print(f"{s:>6.1f} | {roc:>7.0%} | {pla:>7.0%} | {mdays:>7.1f}")


if __name__ == "__main__":
    only = sys.argv[1] if len(sys.argv) > 1 else "both"
    if only in ("roc", "both"):
        sweep("縮放 ROC 兵力", key="roc_scale")
    if only in ("pla", "both"):
        sweep("縮放 PLA 兵力", key="pla_scale")
    print("\n判讀：非單調（減 ROC 反而 ROC 勝率升）→ 離散勝負門檻造成不連續。")
