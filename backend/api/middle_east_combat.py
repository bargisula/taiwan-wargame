"""FastAPI routes for Middle East combat simulation.

完全獨立 router，不依賴台海 simulation_engine。
"""
from typing import Optional

from pydantic import BaseModel
from fastapi import APIRouter, HTTPException

from backend.core.me_combat import MECombatEngine, SCENARIO_DEFS, UNIT_CATALOG

router = APIRouter(prefix="/api/me-combat", tags=["middle-east-combat"])

# In-memory engine instance（單人使用，無需持久化）
_engine = MECombatEngine()


class StrikeRequest(BaseModel):
    target_id:   str
    attacker_id: str
    seed:        Optional[int] = None


@router.get("/state")
async def get_state():
    """取得目前戰況。"""
    return _engine.get_state()


@router.post("/reset")
async def reset():
    """重置為初始狀態。"""
    return _engine.reset()


@router.post("/us-strike")
async def us_strike(req: StrikeRequest):
    """美軍發動一次精確打擊。"""
    result = _engine.us_strike(req.target_id, req.attacker_id, req.seed)
    if "error" in result and "state" not in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/end-turn")
async def end_turn():
    """結束美軍回合 → 伊朗自動反擊 → 進入下一回合。"""
    result = _engine.end_turn()
    if "error" in result and "state" not in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


class UnitOverride(BaseModel):
    unit_id:  str
    region:   Optional[str]  = None   # 覆蓋部署地點
    strength: Optional[float] = None  # 覆蓋初始戰力（0.0-1.0）


class ForceOverrides(BaseModel):
    add_units:    list[UnitOverride] = []   # 新增單位（從 UNIT_CATALOG 選）
    remove_units: list[str]          = []   # 停用單位 ID
    relocate:     dict[str, str]     = {}   # {unit_id: new_region}
    strength:     dict[str, float]   = {}   # {unit_id: 0.0-1.0}


class AutoRunRequest(BaseModel):
    scenario_id:     str
    seed:            Optional[int]          = None
    force_overrides: Optional[ForceOverrides] = None  # 可選兵力調整


@router.get("/default-forces")
async def get_default_forces():
    """回傳預設美軍兵力清單（供前端兵力調整面板顯示與 remove/relocate 使用）。"""
    return _engine.get_default_units()


@router.get("/scenarios")
async def list_scenarios():
    """列出所有可用的中東情景。"""
    return [
        {"scenario_id": sid, "scenario_name": spec["name"], "description": spec["description"]}
        for sid, spec in SCENARIO_DEFS.items()
    ]


@router.get("/unit-catalog")
async def get_unit_catalog():
    """列出可供新增的單位目錄（force_overrides.add_units 使用）。"""
    return [
        {
            "unit_id":          uid,
            "display_name":     entry["display_name"],
            "category":         entry["category"],
            "default_region":   entry["default_region"],
            "available_regions": entry["available_regions"],
            "unit_type":        entry["unit"]["unit_type"],
            "strength":         entry["unit"]["strength"],
            "notes":            entry["unit"].get("notes", ""),
        }
        for uid, entry in UNIT_CATALOG.items()
    ]


@router.post("/auto-run")
async def auto_run(req: AutoRunRequest):
    """選擇情景，自動跑完全部回合，回傳結果（格式對齊台海模擬）。"""
    overrides = req.force_overrides.model_dump() if req.force_overrides else None
    result = _engine.auto_run(req.scenario_id, req.seed, overrides)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result
