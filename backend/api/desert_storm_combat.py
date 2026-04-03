"""Desert Storm Combat API — /api/ds-combat/"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict, Any

from backend.core.ds_combat import DSCombatEngine, SCENARIO_DEFS, FACILITY_DATA

router = APIRouter(prefix="/api/ds-combat", tags=["desert-storm"])


class AutoRunRequest(BaseModel):
    scenario_id: str
    seed: Optional[int] = None
    overrides: Optional[Dict[str, Any]] = None   # 自定參數覆蓋


class MonteCarloRequest(BaseModel):
    scenario_id: str
    n: int = 50
    overrides: Optional[Dict[str, Any]] = None


@router.get("/scenarios")
def get_scenarios():
    return [
        {"id": k, "name": v["name"], "desc": v["desc"],
         "params": {kk: vv for kk, vv in v.items() if kk not in ("name", "desc")}}
        for k, v in SCENARIO_DEFS.items()
    ]


@router.get("/facilities")
def get_facilities():
    return [
        {"id": k, "name": v["name"], "priority": v["priority"],
         "region": v["region"], "hardness": v["hardness"]}
        for k, v in FACILITY_DATA.items()
    ]


def _apply_overrides(scenario_id: str, overrides: Optional[Dict[str, Any]]) -> dict:
    """取得基準情景並套用覆蓋參數"""
    base = dict(SCENARIO_DEFS.get(scenario_id, SCENARIO_DEFS["DS_HISTORICAL"]))
    if overrides:
        # 只允許已知鍵
        ALLOWED = {
            "strikes_per_turn_air", "strikes_per_turn_ground",
            "iraq_ad_mult", "coastal_feint",
            "dp_scud_priority", "dp_flanking_speed", "dp_ceasefire",
        }
        for k, v in overrides.items():
            if k in ALLOWED:
                base[k] = v
    return base


@router.post("/auto-run")
def auto_run(req: AutoRunRequest):
    scenario = _apply_overrides(req.scenario_id, req.overrides)
    engine = DSCombatEngine(seed=req.seed)
    result = engine.auto_run_with_scenario(scenario, seed=req.seed)
    return result


@router.post("/monte-carlo")
def monte_carlo(req: MonteCarloRequest):
    scenario = _apply_overrides(req.scenario_id, req.overrides)
    engine = DSCombatEngine()
    result = engine.run_monte_carlo_with_scenario(scenario, n=req.n)
    return result
