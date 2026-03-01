"""FastAPI routes for simulation execution and Monte Carlo."""
from typing import Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, BackgroundTasks

from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.data import DEFAULT_DB_PATH
from backend.core.simulation_engine import SimulationEngine
from backend.core.monte_carlo import MonteCarloExecutor, MonteCarloResult

router = APIRouter(prefix="/api", tags=["simulation"])

_repo = ScenarioRepository(DEFAULT_DB_PATH)

# In-memory store for MC jobs (MVP - no persistence needed for running jobs)
_mc_jobs: dict[str, dict] = {}


class SimulationRequest(BaseModel):
    scenario_id: str
    random_seed: Optional[int] = None


class MonteCarloRequest(BaseModel):
    scenario_id: str
    num_runs: int = Field(default=100, ge=10, le=2000)
    base_seed: Optional[int] = None
    max_workers: int = Field(default=1, ge=1, le=8)


@router.post("/simulations/run")
async def run_simulation(req: SimulationRequest):
    """Run a single simulation and return results."""
    scenario = _repo.get_by_id(req.scenario_id)
    if scenario is None:
        all_ids = [s.scenario_id for s in _repo.list_all()]
        raise HTTPException(
            404,
            f"找不到情境 '{req.scenario_id}'。目前 DB 有 {len(all_ids)} 個情境: {all_ids}"
        )

    try:
        engine = SimulationEngine(scenario, seed=req.random_seed)
        result = engine.run()
        return result
    except Exception as e:
        raise HTTPException(500, f"模擬執行錯誤: {str(e)}")


@router.post("/simulations/quick-run")
async def quick_run(req: SimulationRequest):
    """Run simulation and return summary only (no combat log)."""
    scenario = _repo.get_by_id(req.scenario_id)
    if scenario is None:
        raise HTTPException(404, f"Scenario '{req.scenario_id}' not found")

    engine = SimulationEngine(scenario, seed=req.random_seed)
    result = engine.run()

    return {
        "scenario_id": result["scenario_id"],
        "outcome": result["outcome"],
        "end_reason": result["end_reason"],
        "survival_days": result["survival_days"],
        "total_turns": result["total_turns"],
        "roc_units_remaining": result["roc_units_remaining"],
        "pla_units_remaining": result["pla_units_remaining"],
        "roc_total_strength": result["roc_total_strength"],
        "pla_total_strength": result["pla_total_strength"],
        "combat_engagements": result["combat_engagements"],
        "events_count": len(result["events"]),
    }


# ── Monte Carlo endpoints ─────────────────────────────────────────────────

@router.post("/monte-carlo/run")
async def run_monte_carlo(req: MonteCarloRequest):
    """Run Monte Carlo batch simulation (synchronous for MVP).

    For num_runs <= 200, runs synchronously and returns results immediately.
    """
    scenario = _repo.get_by_id(req.scenario_id)
    if scenario is None:
        raise HTTPException(404, f"找不到情境 '{req.scenario_id}'")

    try:
        mc = MonteCarloExecutor(
            scenario=scenario,
            num_runs=req.num_runs,
            base_seed=req.base_seed,
            max_workers=req.max_workers,
        )
        result = mc.run()

        # Build response: strip heavy per-run spatial data for API
        response = result.to_dict()
        for run in response.get("runs", []):
            run.pop("unit_final", None)     # aggregated in stats.unit_shadows
            run.pop("region_combats", None) # aggregated in stats.region_heatmap
            run.pop("beach_breached", None) # aggregated in stats.beach_threat

        # Store in memory for later retrieval
        _mc_jobs[result.job_id] = response

        return response
    except Exception as e:
        raise HTTPException(500, f"Monte Carlo 執行錯誤: {str(e)}")


@router.get("/monte-carlo/jobs")
async def list_mc_jobs():
    """List all Monte Carlo job summaries."""
    summaries = []
    for job_id, data in _mc_jobs.items():
        summaries.append({
            "job_id": data["job_id"],
            "scenario_id": data["scenario_id"],
            "num_runs": data["num_runs"],
            "elapsed_seconds": data["elapsed_seconds"],
            "stats": data["stats"],
        })
    return summaries


@router.get("/monte-carlo/{job_id}")
async def get_mc_result(job_id: str):
    """Get full Monte Carlo result by job ID."""
    if job_id not in _mc_jobs:
        raise HTTPException(404, f"Job '{job_id}' not found")
    return _mc_jobs[job_id]
