"""FastAPI routes for analysis: sensitivity, counterfactual, ML."""
from typing import Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.data import DEFAULT_DB_PATH
from backend.core.analysis.sensitivity_analyzer import SensitivityAnalyzer
from backend.core.analysis.counterfactual_analyzer import CounterfactualAnalyzer

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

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
