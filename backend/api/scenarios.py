"""FastAPI routes for scenario management."""
from fastapi import APIRouter, HTTPException

from backend.core.scenario_manager import ScenarioManager
from backend.data.models.scenario import (
    Scenario,
    ScenarioCreate,
    ScenarioUpdate,
    SupportItem,
    ValidationResult,
)
from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.data import DEFAULT_DB_PATH

router = APIRouter(prefix="/api", tags=["scenarios"])

# ── Dependency (simple singleton for Phase 1) ──────────────────────────────
_repo = ScenarioRepository(DEFAULT_DB_PATH)
_manager = ScenarioManager(_repo)


def get_manager() -> ScenarioManager:
    return _manager


# ── Scenario CRUD ──────────────────────────────────────────────────────────

@router.post("/scenarios", response_model=Scenario, status_code=201)
async def create_scenario(data: ScenarioCreate):
    """Create a new scenario."""
    try:
        return get_manager().create_scenario(data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/scenarios", response_model=list[Scenario])
async def list_scenarios():
    """List all scenarios."""
    return get_manager().list_scenarios()


@router.get("/scenarios/{scenario_id}", response_model=Scenario)
async def get_scenario(scenario_id: str):
    """Get a specific scenario by ID."""
    scenario = get_manager().get_scenario(scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found")
    return scenario


@router.put("/scenarios/{scenario_id}", response_model=Scenario)
async def update_scenario(scenario_id: str, data: ScenarioUpdate):
    """Update an existing scenario."""
    try:
        result = get_manager().update_scenario(scenario_id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if result is None:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found")
    return result


@router.delete("/scenarios/{scenario_id}")
async def delete_scenario(scenario_id: str):
    """Delete a scenario."""
    if not get_manager().delete_scenario(scenario_id):
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found")
    return {"message": f"Scenario '{scenario_id}' deleted"}


# ── Support Items ──────────────────────────────────────────────────────────

@router.get("/support-items", response_model=dict[str, SupportItem])
async def get_support_items():
    """Get the support items library."""
    return get_manager().get_support_items()


@router.post("/support-items/calculate-effects")
async def calculate_effects(enabled_items: list[str]):
    """Calculate cumulative effects of selected support items."""
    return get_manager().calculate_support_effects(enabled_items)


# ── Validation ─────────────────────────────────────────────────────────────

@router.post("/scenarios/validate", response_model=ValidationResult)
async def validate_scenario(data: ScenarioCreate):
    """Validate a scenario without saving."""
    scenario = Scenario(**data.model_dump())
    return get_manager().validate(scenario)


# ── Import ─────────────────────────────────────────────────────────────────

@router.post("/scenarios/import-yaml")
async def import_yaml_scenarios():
    """Import all YAML scenario files into the database."""
    imported = get_manager().import_yaml_scenarios()
    return {"imported": imported, "count": len(imported)}
