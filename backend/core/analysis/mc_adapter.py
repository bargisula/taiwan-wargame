"""
MC Adapter — 統一介面，讓分析模組無需知道背後是 MockMC 還是真實引擎。
分析模組 import 這個，不直接 import MonteCarloExecutor。
"""
from __future__ import annotations
from dataclasses import asdict

from backend.data.models.scenario import Scenario
from backend.core.monte_carlo import MonteCarloExecutor


class MCRunner:
    """Drop-in replacement for MockMC, same .run() interface."""

    @staticmethod
    def run(scenario_dict: dict, num_runs: int = 100, seed: int = None) -> dict:
        """
        Run Monte Carlo with the real engine.

        Parameters / Returns match MockMC.run() exactly so analysis modules
        need zero code changes.
        """
        # Convert dict → Scenario model
        scenario = Scenario(**scenario_dict)

        mc = MonteCarloExecutor(
            scenario=scenario,
            num_runs=num_runs,
            base_seed=seed,
            max_workers=1,  # sequential for deterministic results with seed
        )
        result = mc.run()

        # Convert to dict format matching MockMC output
        response = result.to_dict()

        # Strip heavy spatial data (same as API endpoint does)
        for run in response.get("runs", []):
            run.pop("unit_final", None)
            run.pop("region_combats", None)
            run.pop("beach_breached", None)

        return response

    @staticmethod
    def get_baseline_scenario() -> dict:
        """Return a baseline scenario dict for testing."""
        return {
            "scenario_id": "baseline_2026",
            "scenario_name": "2026年基準情境",
            "description": "中度準備狀態，無外部介入",
            "roc_preparation": {
                "mine_density": 40,
                "mine_type": "MIXED",
                "reserve_mobilized": False,
                "ammo_stockpile_days": 30,
                "fuel_reserve_days": 60,
                "intelligence": {
                    "quality": 0.5,
                    "sources": {
                        "own_capability": 0.5,
                        "us_satellite": False,
                        "us_awacs": False,
                    }
                }
            },
            "pla_initial": {
                "strategy": "AMPHIBIOUS_ASSAULT",
                "campaign_plan": "DIRECT_NORTH",
                "intelligence": {
                    "quality": 0.6,
                    "sources": {
                        "own_capability": 0.6,
                        "cyber_warfare": False,
                    }
                }
            },
            "third_party": {
                "us_japan_support": {
                    "level": "NONE",
                    "intervention_day": None,
                    "enabled_items": [],
                }
            },
            "environment": {
                "weather_initial": "CLEAR",
                "season": "SPRING",
            },
            "events": {
                "random_events_enabled": True,
                "typhoon_probability": 0.15,
                "fifth_column_enabled": False,
            },
            "extensions": {},
        }
