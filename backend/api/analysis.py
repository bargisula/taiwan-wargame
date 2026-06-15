"""FastAPI routes for analysis: sensitivity, counterfactual, ML."""
from typing import Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from collections import Counter

from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.data import DEFAULT_DB_PATH
from backend.core.analysis.sensitivity_analyzer import SensitivityAnalyzer
from backend.core.analysis.counterfactual_analyzer import CounterfactualAnalyzer
from backend.core.monte_carlo import MonteCarloExecutor
from backend.data.models.scenario import (
    Scenario, ROCPreparation, PLAInitial, ThirdParty, USJapanSupport,
    Environment, Events, PLAStrategy, ROCLeadership, PLALeadership, SurpriseLevel,
    SupportLevel, InternationalSanctions, Season,
)

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

# 結局分類：封鎖贏=ECONOMIC_SURRENDER、斬首贏=POLITICAL_COLLAPSE，皆不在字面 PLA_WIN
_PLA_FAVORABLE = {"PLA_WIN", "POLITICAL_COLLAPSE", "ECONOMIC_SURRENDER"}
_COMPARE_STRATEGIES = ["BLOCKADE", "MISSILE_COERCION", "AMPHIBIOUS_ASSAULT", "HYBRID"]


def _demo_baseline() -> Scenario:
    """戰略對比示範基線：偏 PLA 設定，讓各戰略的勝利路徑差異最明顯。"""
    return Scenario(
        scenario_id="demo_baseline", scenario_name="戰略對比示範基線",
        roc_preparation=ROCPreparation(
            reserve_mobilized=False, ammo_stockpile_days=20, fuel_reserve_days=40,
            leadership=ROCLeadership.WEAK),
        pla_initial=PLAInitial(
            strategy=PLAStrategy.AMPHIBIOUS_ASSAULT, surprise_level=SurpriseLevel.HIGH,
            leadership=PLALeadership.AGGRESSIVE),
        third_party=ThirdParty(us_japan_support=USJapanSupport(level=SupportLevel.NONE)),
        environment=Environment(),
        events=Events(random_events_enabled=False, typhoon_probability=0.0),
    )

_repo = ScenarioRepository(DEFAULT_DB_PATH)


# ── Request models ─────────────────────────────────────────

class SensitivityRequest(BaseModel):
    scenario_id: str
    param_path: str = "roc_preparation.mine_density"
    param_values: list = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    mc_runs_per_point: int = Field(default=50, ge=10, le=500)
    seed: int = 42


class CounterfactualRequest(BaseModel):
    scenario_id: str
    modifications: list  # [{"name": "...", "changes": {"param.path": value}}]
    mc_runs: int = Field(default=100, ge=10, le=500)
    seed: int = 42


class MLAnalysisRequest(BaseModel):
    scenario_id: str
    mc_runs: int = Field(default=200, ge=50, le=1000)
    k_clusters: int = Field(default=3, ge=2, le=6)
    n_samples: int = Field(default=20, ge=10, le=100)
    seed: int = 42


# ── Endpoints ──────────────────────────────────────────────

@router.post("/sensitivity")
async def run_sensitivity(req: SensitivityRequest):
    """Run sensitivity analysis: sweep a single parameter."""
    scenario = _repo.get_by_id(req.scenario_id)
    if scenario is None:
        raise HTTPException(404, f"找不到情境 '{req.scenario_id}'")

    try:
        scenario_dict = scenario.model_dump(mode="python")
        sa = SensitivityAnalyzer()
        result = sa.run(
            scenario_dict=scenario_dict,
            param_path=req.param_path,
            param_values=req.param_values,
            mc_runs_per_point=req.mc_runs_per_point,
            seed=req.seed,
        )
        return result
    except Exception as e:
        raise HTTPException(500, f"敏感度分析錯誤: {str(e)}")


@router.post("/counterfactual")
async def run_counterfactual(req: CounterfactualRequest):
    """Run counterfactual analysis: compare baseline vs modifications."""
    scenario = _repo.get_by_id(req.scenario_id)
    if scenario is None:
        raise HTTPException(404, f"找不到情境 '{req.scenario_id}'")

    try:
        scenario_dict = scenario.model_dump(mode="python")
        ca = CounterfactualAnalyzer()
        result = ca.run(
            scenario_dict=scenario_dict,
            modifications=req.modifications,
            mc_runs=req.mc_runs,
            seed=req.seed,
        )
        return result
    except Exception as e:
        raise HTTPException(500, f"反事實分析錯誤: {str(e)}")


@router.post("/ml")
async def run_ml_analysis(req: MLAnalysisRequest):
    """Run ML analysis: K-Means clustering + Random Forest feature importance."""
    scenario = _repo.get_by_id(req.scenario_id)
    if scenario is None:
        raise HTTPException(404, f"找不到情境 '{req.scenario_id}'")

    try:
        # Need sklearn - import here to give clear error if missing
        from backend.core.analysis.ml_analyzer import MLAnalyzer
    except ImportError as e:
        raise HTTPException(500,
            "ML 分析需要 scikit-learn。請執行: pip install scikit-learn numpy")

    try:
        scenario_dict = scenario.model_dump(mode="python")

        # Run MC first to get data for clustering
        from backend.core.analysis.mc_adapter import MCRunner
        mc_result = MCRunner.run(scenario_dict, num_runs=req.mc_runs, seed=req.seed)

        ml = MLAnalyzer()
        result = ml.run_full_ml_analysis(
            scenario_dict=scenario_dict,
            mc_result=mc_result,
        )
        return result
    except Exception as e:
        raise HTTPException(500, f"ML 分析錯誤: {str(e)}")


# ── Strategy comparison ────────────────────────────────────

class StrategyComparisonRequest(BaseModel):
    scenario_id: Optional[str] = None          # 不給則用示範基線
    num_runs: int = Field(default=16, ge=5, le=100)
    strategies: Optional[list[str]] = None      # 不給則比較四種主戰略
    base_seed: int = 2000


@router.post("/strategy-comparison")
async def strategy_comparison(req: StrategyComparisonRequest):
    """同一基線下比較各 PLA 戰略的結局分布，呈現戰略分化（封鎖→能源投降、兩棲→僵局…）。"""
    if req.scenario_id:
        base = _repo.get_by_id(req.scenario_id)
        if base is None:
            raise HTTPException(404, f"找不到情境 '{req.scenario_id}'")
    else:
        base = _demo_baseline()

    strategies = req.strategies or _COMPARE_STRATEGIES
    results = []
    try:
        for s in strategies:
            sc = base.model_copy(deep=True)
            sc.pla_initial.strategy = PLAStrategy(s)
            sc.scenario_id = f"{base.scenario_id}__{s}"
            mc = MonteCarloExecutor(sc, num_runs=req.num_runs,
                                    base_seed=req.base_seed, max_workers=1)
            r = mc.run()
            outs = [run.outcome for run in r.runs]
            n = len(outs) or 1
            days = [run.survival_days for run in r.runs]
            results.append({
                "strategy": s,
                "outcomes": dict(Counter(outs)),
                "pla_win_rate": round(sum(o in _PLA_FAVORABLE for o in outs) / n, 3),
                "roc_win_rate": round(sum(o == "ROC_WIN" for o in outs) / n, 3),
                "mean_days": round(sum(days) / n, 1),
            })
    except Exception as e:
        raise HTTPException(500, f"戰略對比錯誤: {str(e)}")

    return {
        "base_scenario_id": base.scenario_id,
        "base_scenario_name": base.scenario_name,
        "num_runs": req.num_runs,
        "baseline": {
            "roc_leadership": base.roc_preparation.leadership.value,
            "reserve_mobilized": base.roc_preparation.reserve_mobilized,
            "ammo_days": base.roc_preparation.ammo_stockpile_days,
            "fuel_days": base.roc_preparation.fuel_reserve_days,
            "us_support": base.third_party.us_japan_support.level.value,
            "pla_surprise": base.pla_initial.surprise_level.value,
            "pla_leadership": base.pla_initial.leadership.value,
            "season": base.environment.season.value,
        },
        "results": results,
    }


# ── Quick assess：inline 變數 → 結果分布 + 戰鬥熱力 ──────────

class QuickAssessRequest(BaseModel):
    num_runs: int = Field(default=40, ge=10, le=300)
    base_seed: int = 1
    # ROC 準備度
    roc_leadership: str = "MODERATE"
    reserve_mobilized: bool = True
    ammo_days: int = Field(default=30, ge=0, le=365)
    fuel_days: int = Field(default=60, ge=0, le=365)
    mine_density: int = Field(default=40, ge=0, le=100)
    # PLA
    pla_strategy: str = "AMPHIBIOUS_ASSAULT"
    pla_leadership: str = "CALCULATED"
    surprise: str = "NONE"
    # 第三方 / 環境
    us_support: str = "NONE"
    intervention_day: Optional[int] = 3
    sanctions: str = "NONE"
    season: str = "SPRING"
    typhoon_prob: float = Field(default=0.15, ge=0.0, le=1.0)


@router.post("/quick-assess")
async def quick_assess(req: QuickAssessRequest):
    """以 inline 變數建情境 → 跑蒙地卡羅 → 回傳結果分布 + 空間熱力（供地圖）。"""
    try:
        sc = Scenario(
            scenario_id="quick_assess", scenario_name="現況評估",
            roc_preparation=ROCPreparation(
                leadership=ROCLeadership(req.roc_leadership),
                reserve_mobilized=req.reserve_mobilized,
                ammo_stockpile_days=req.ammo_days, fuel_reserve_days=req.fuel_days,
                mine_density=req.mine_density),
            pla_initial=PLAInitial(
                strategy=PLAStrategy(req.pla_strategy),
                leadership=PLALeadership(req.pla_leadership),
                surprise_level=SurpriseLevel(req.surprise)),
            third_party=ThirdParty(
                us_japan_support=USJapanSupport(
                    level=SupportLevel(req.us_support), intervention_day=req.intervention_day),
                international_sanctions=InternationalSanctions(req.sanctions)),
            environment=Environment(season=Season(req.season)),
            events=Events(random_events_enabled=True, typhoon_probability=req.typhoon_prob),
        )
        mc = MonteCarloExecutor(sc, num_runs=req.num_runs, base_seed=req.base_seed, max_workers=1)
        result = mc.run()
        resp = result.to_dict()
        for run in resp.get("runs", []):       # 卸掉重的逐場空間資料（已聚合進 stats）
            run.pop("unit_final", None)
            run.pop("region_combats", None)
            run.pop("beach_breached", None)
        return resp
    except Exception as e:
        raise HTTPException(500, f"現況評估錯誤: {str(e)}")


# ── Available parameters endpoint ──────────────────────────

@router.get("/params")
async def list_analysis_params():
    """List all sweepable parameters with their metadata."""
    return {
        "params": [
            {"path": "roc_preparation.mine_density", "name": "佈雷密度",
             "min": 0, "max": 100, "step": 10, "default": 40},
            {"path": "roc_preparation.ammo_stockpile_days", "name": "彈藥庫存天數",
             "min": 0, "max": 120, "step": 10, "default": 30},
            {"path": "roc_preparation.fuel_reserve_days", "name": "燃料儲備天數",
             "min": 0, "max": 120, "step": 10, "default": 60},
            {"path": "roc_preparation.intelligence.quality", "name": "ROC情報品質",
             "min": 0, "max": 1, "step": 0.1, "default": 0.5},
            {"path": "pla_initial.intelligence.quality", "name": "PLA情報品質",
             "min": 0, "max": 1, "step": 0.1, "default": 0.6},
            {"path": "events.typhoon_probability", "name": "颱風機率",
             "min": 0, "max": 1, "step": 0.1, "default": 0.15},
        ]
    }
