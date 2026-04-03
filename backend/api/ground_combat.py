"""ground_combat.py – FastAPI 路由
地面戰鬥引擎 API
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core.ground_combat import (
    DEFAULT_SCENARIOS,
    DOCTRINE_NAMES,
    GroundCombatEngine,
    run_ground_monte_carlo,
)

router = APIRouter(prefix="/api/ground-combat", tags=["ground-combat"])


# ─── 請求模型 ─────────────────────────────────────────────────────────────────

class RunRequest(BaseModel):
    scenario_id: Optional[str] = "GC_NORTH_RUSH"
    seed: Optional[int] = None
    overrides: Optional[Dict[str, Any]] = None


class MonteCarloRequest(BaseModel):
    scenario_id: Optional[str] = "GC_NORTH_RUSH"
    n: int = 50
    overrides: Optional[Dict[str, Any]] = None


# ─── 工具函數 ─────────────────────────────────────────────────────────────────

ALLOWED_OVERRIDES = {
    "advance_doctrine", "initial_landing_strength", "defender_strength_mult",
    "reinforcement_rate", "ground_max_turns", "landing_beaches",
}


def _build_scenario(scenario_id: str, overrides: Optional[dict]) -> dict:
    if scenario_id not in DEFAULT_SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found")
    scenario = dict(DEFAULT_SCENARIOS[scenario_id])
    scenario["scenario_id"] = scenario_id
    if overrides:
        for k, v in overrides.items():
            if k in ALLOWED_OVERRIDES:
                scenario[k] = v
    return scenario


# ─── 路由 ─────────────────────────────────────────────────────────────────────

@router.get("/scenarios")
def list_scenarios():
    """列出所有預設地面作戰情景"""
    return {
        "scenarios": [
            {
                "id": sid,
                "name": s["name"],
                "doctrine": s["advance_doctrine"],
                "doctrine_name": DOCTRINE_NAMES.get(s["advance_doctrine"], s["advance_doctrine"]),
                "landing_beaches": s["landing_beaches"],
                "params": {
                    k: v for k, v in s.items()
                    if k not in ("name", "scenario_id")
                },
            }
            for sid, s in DEFAULT_SCENARIOS.items()
        ],
        "doctrines": [
            {"id": k, "name": v} for k, v in DOCTRINE_NAMES.items()
        ],
    }


@router.post("/run")
def run_ground_combat(req: RunRequest):
    """執行單次地面戰模擬"""
    scenario = _build_scenario(req.scenario_id, req.overrides)
    engine = GroundCombatEngine(scenario, seed=req.seed)
    result = engine.run()
    # 附加 adjacency 供前端地圖畫連線
    result["adjacency"] = engine.adjacency
    return result


@router.post("/monte-carlo")
def ground_monte_carlo(req: MonteCarloRequest):
    """地面戰蒙地卡羅分析"""
    if req.n < 10 or req.n > 500:
        raise HTTPException(status_code=400, detail="n 必須在 10~500 之間")
    scenario = _build_scenario(req.scenario_id, req.overrides)
    result = run_ground_monte_carlo(scenario, n=req.n)
    return result


@router.post("/compare-doctrines")
def compare_doctrines(scenario_id: str = "GC_NORTH_RUSH", n: int = 50):
    """比較同一登陸點下四種 doctrine 的結果分佈"""
    if scenario_id not in DEFAULT_SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found")
    base = dict(DEFAULT_SCENARIOS[scenario_id])
    base["scenario_id"] = scenario_id

    results = {}
    for doctrine in DOCTRINE_NAMES.keys():
        scenario = {**base, "advance_doctrine": doctrine}
        results[doctrine] = run_ground_monte_carlo(scenario, n=n)

    return {
        "scenario_id": scenario_id,
        "n_per_doctrine": n,
        "doctrines": results,
    }
