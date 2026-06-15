"""Monte Carlo batch simulation executor with statistical + spatial analysis."""
from __future__ import annotations
import random
import time
import math
from typing import Optional
from dataclasses import dataclass, field, asdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from collections import Counter

from backend.data.models.scenario import Scenario
from backend.core.simulation_engine import SimulationEngine


@dataclass
class RunSummary:
    """Lightweight summary of a single simulation run."""
    run_index: int
    seed: int
    outcome: str
    end_reason: str
    survival_days: int
    total_turns: int
    roc_units_remaining: int
    pla_units_remaining: int
    roc_total_strength: float
    pla_total_strength: float
    combat_engagements: int
    # Spatial data (new)
    region_combats: dict  # {"NORTH": 12, "CENTRAL": 5, ...}
    beach_breached: dict  # {"NORTH": true, "SOUTH": false, ...}
    unit_final: list      # [{"name": ..., "side": ..., "strength": ..., "region": ..., "lat": ..., "lon": ...}]


@dataclass
class MonteCarloResult:
    """Aggregated results from a batch of simulations."""
    job_id: str
    scenario_id: str
    num_runs: int
    elapsed_seconds: float
    runs: list[RunSummary]
    stats: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "scenario_id": self.scenario_id,
            "num_runs": self.num_runs,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "stats": self.stats,
            "runs": [asdict(r) for r in self.runs],
        }


def _run_single(scenario_dict: dict, seed: int, run_index: int,
                oob_override: Optional[dict] = None) -> dict:
    """Run a single simulation, return summary + spatial data."""
    from backend.data.models.scenario import Scenario
    scenario = Scenario(**scenario_dict)
    engine = SimulationEngine(scenario, seed=seed, oob_override=oob_override)
    result = engine.run()

    # Build unit_id → region lookup from final unit states
    id_to_region = {}
    for u in result.get("roc_units", []) + result.get("pla_units", []):
        id_to_region[u["unit_id"]] = u["region"]

    # Extract spatial: region combat counts
    region_combats = Counter()
    for log in result.get("combat_log", []):
        # Use defender region (where combat happens on island)
        defender_id = log.get("defender_id", "")
        region = id_to_region.get(defender_id, "UNKNOWN")
        region_combats[region] += 1

    # Extract spatial: which beaches were breached
    beach_breached = {}
    for event in result.get("events", []):
        msg = event.get("message", "")
        if "ESTABLISHED" in msg or "灘頭鞏固完成" in msg:
            for u in result.get("pla_units", []):
                if u["name"] in msg:
                    beach_breached[u["region"]] = True

    # Extract: unit final states
    unit_final = []
    for u in result.get("roc_units", []) + result.get("pla_units", []):
        unit_final.append({
            "name": u["name"],
            "side": u["side"],
            "unit_type": u["unit_type"],
            "strength": u["strength"],
            "region": u["region"],
            "lat": u.get("latitude", 0),
            "lon": u.get("longitude", 0),
            "is_active": u.get("is_active", False),
        })

    return {
        "run_index": run_index,
        "seed": seed,
        "outcome": result["outcome"],
        "end_reason": result["end_reason"],
        "survival_days": result["survival_days"],
        "total_turns": result["total_turns"],
        "roc_units_remaining": result["roc_units_remaining"],
        "pla_units_remaining": result["pla_units_remaining"],
        "roc_total_strength": result["roc_total_strength"],
        "pla_total_strength": result["pla_total_strength"],
        "combat_engagements": result["combat_engagements"],
        "region_combats": dict(region_combats),
        "beach_breached": beach_breached,
        "unit_final": unit_final,
    }


class MonteCarloExecutor:
    """Execute N simulations and produce statistical + spatial analysis."""

    def __init__(self, scenario: Scenario, num_runs: int = 100,
                 base_seed: Optional[int] = None, max_workers: int = 4,
                 oob_override: Optional[dict] = None):
        self.scenario = scenario
        self.num_runs = num_runs
        self.base_seed = base_seed or random.randint(0, 2**32)
        self.max_workers = max_workers
        self.oob_override = oob_override   # 能力層：OOB 增減（採購反事實）
        self.progress = 0
        self.status = "PENDING"

    def run(self, on_progress=None) -> MonteCarloResult:
        self.status = "RUNNING"
        self.progress = 0
        start = time.time()

        seeds = [self.base_seed + i for i in range(self.num_runs)]
        scenario_dict = self.scenario.model_dump(mode="python")

        if self.num_runs >= 10 and self.max_workers > 1:
            runs = self._run_parallel(scenario_dict, seeds, on_progress)
        else:
            runs = self._run_sequential(scenario_dict, seeds, on_progress)

        elapsed = time.time() - start
        self.status = "COMPLETED"
        self.progress = self.num_runs

        job_id = f"mc_{int(time.time())}_{self.scenario.scenario_id}"

        result = MonteCarloResult(
            job_id=job_id,
            scenario_id=self.scenario.scenario_id,
            num_runs=self.num_runs,
            elapsed_seconds=elapsed,
            runs=runs,
        )

        result.stats = StatisticalAnalyzer.analyze(runs)
        return result

    def _run_sequential(self, scenario_dict, seeds, on_progress=None):
        runs = []
        for i, seed in enumerate(seeds):
            raw = _run_single(scenario_dict, seed, i, self.oob_override)
            runs.append(RunSummary(**raw))
            self.progress = i + 1
            if on_progress:
                on_progress(i + 1, self.num_runs)
        return runs

    def _run_parallel(self, scenario_dict, seeds, on_progress=None):
        runs = []
        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(_run_single, scenario_dict, seed, i, self.oob_override): i
                for i, seed in enumerate(seeds)
            }
            completed = 0
            for future in as_completed(futures):
                raw = future.result()
                runs.append(RunSummary(**raw))
                completed += 1
                self.progress = completed
                if on_progress:
                    on_progress(completed, self.num_runs)
        runs.sort(key=lambda r: r.run_index)
        return runs


class StatisticalAnalyzer:
    """Compute statistics + spatial analysis from Monte Carlo results."""

    @staticmethod
    def analyze(runs: list[RunSummary]) -> dict:
        n = len(runs)
        if n == 0:
            return {}

        outcomes = [r.outcome for r in runs]
        days = [r.survival_days for r in runs]
        reasons = [r.end_reason for r in runs]

        # ── Win rates ──────────────────────────────────────────────
        roc_wins = outcomes.count("ROC_WIN")
        pla_wins = outcomes.count("PLA_WIN")
        stalemates = outcomes.count("STALEMATE")

        # ── Outcome distribution（所有結局類型動態收集）────────────────
        outcome_counts = Counter(outcomes)

        # ── Survival days ──────────────────────────────────────────
        avg_days = sum(days) / n
        sorted_days = sorted(days)
        median_days = sorted_days[n // 2] if n % 2 == 1 else (sorted_days[n // 2 - 1] + sorted_days[n // 2]) / 2
        variance = sum((d - avg_days) ** 2 for d in days) / max(1, n - 1)
        std_days = math.sqrt(variance)
        days_margin = 1.96 * std_days / math.sqrt(n) if n > 1 else 0

        # ── End reasons ────────────────────────────────────────────
        reason_counts = {}
        for r in reasons:
            reason_counts[r] = reason_counts.get(r, 0) + 1
        reason_dist = {k: {"count": v, "percentage": round(v / n * 100, 1)}
                       for k, v in sorted(reason_counts.items(), key=lambda x: -x[1])}

        # ── Engagements ────────────────────────────────────────────
        engagements = [r.combat_engagements for r in runs]

        # ── Spatial: Region combat heatmap ─────────────────────────
        region_totals = Counter()
        for r in runs:
            for region, count in r.region_combats.items():
                region_totals[region] += count
        region_avg = {k: round(v / n, 1) for k, v in region_totals.items()}
        region_max = max(region_avg.values()) if region_avg else 1

        region_heatmap = {}
        for k, v in region_avg.items():
            region_heatmap[k] = {
                "avg_combats": v,
                "intensity": round(v / region_max, 3) if region_max > 0 else 0,
            }

        # ── Spatial: Beach breach rates ────────────────────────────
        beach_counts = Counter()
        for r in runs:
            for region, breached in r.beach_breached.items():
                if breached:
                    beach_counts[region] += 1
        beach_threat = {}
        for region in ["NORTH", "CENTRAL", "SOUTH", "EAST"]:
            count = beach_counts.get(region, 0)
            beach_threat[region] = {
                "breach_count": count,
                "breach_rate": round(count / n * 100, 1),
            }

        # ── Spatial: Unit survival shadows ─────────────────────────
        unit_agg: dict[str, dict] = {}
        for r in runs:
            for u in r.unit_final:
                name = u["name"]
                if name not in unit_agg:
                    unit_agg[name] = {
                        "name": name,
                        "side": u["side"],
                        "unit_type": u["unit_type"],
                        "region": u["region"],
                        "lat": u["lat"],
                        "lon": u["lon"],
                        "total_strength": 0.0,
                        "alive_count": 0,
                        "run_count": 0,
                    }
                unit_agg[name]["total_strength"] += u["strength"]
                unit_agg[name]["run_count"] += 1
                if u["is_active"] and u["strength"] > 0.05:
                    unit_agg[name]["alive_count"] += 1

        unit_shadows = []
        for ua in unit_agg.values():
            rc = ua["run_count"]
            unit_shadows.append({
                "name": ua["name"],
                "side": ua["side"],
                "unit_type": ua["unit_type"],
                "region": ua["region"],
                "lat": ua["lat"],
                "lon": ua["lon"],
                "avg_strength": round(ua["total_strength"] / rc, 3) if rc > 0 else 0,
                "survival_rate": round(ua["alive_count"] / rc * 100, 1) if rc > 0 else 0,
            })

        # 主要三個結局附 CI，其餘只輸出 count/rate
        _ci_outcomes = {"ROC_WIN", "PLA_WIN", "STALEMATE"}
        outcome_distribution = {}
        for oc, cnt in sorted(outcome_counts.items(), key=lambda x: -x[1]):
            entry: dict = {
                "count": cnt,
                "rate": round(cnt / n * 100, 1),
            }
            if oc in _ci_outcomes:
                entry["ci_95"] = StatisticalAnalyzer._wilson_ci(cnt, n)
            outcome_distribution[oc] = entry

        return {
            "win_rates": {
                "ROC_WIN": {"count": roc_wins, "rate": round(roc_wins / n * 100, 1),
                            "ci_95": StatisticalAnalyzer._wilson_ci(roc_wins, n)},
                "PLA_WIN": {"count": pla_wins, "rate": round(pla_wins / n * 100, 1),
                            "ci_95": StatisticalAnalyzer._wilson_ci(pla_wins, n)},
                "STALEMATE": {"count": stalemates, "rate": round(stalemates / n * 100, 1),
                              "ci_95": StatisticalAnalyzer._wilson_ci(stalemates, n)},
            },
            "outcome_distribution": outcome_distribution,
            "survival_days": {
                "mean": round(avg_days, 1),
                "median": round(median_days, 1),
                "std": round(std_days, 1),
                "min": min(days),
                "max": max(days),
                "ci_95": (round(avg_days - days_margin, 1), round(avg_days + days_margin, 1)),
            },
            "end_reasons": reason_dist,
            "combat_engagements": {
                "mean": round(sum(engagements) / n, 1),
                "min": min(engagements),
                "max": max(engagements),
            },
            "total_runs": n,
            # Spatial stats (new)
            "region_heatmap": region_heatmap,
            "beach_threat": beach_threat,
            "unit_shadows": unit_shadows,
        }

    @staticmethod
    def _wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple:
        if n == 0:
            return (0, 0)
        p = successes / n
        denom = 1 + z * z / n
        center = (p + z * z / (2 * n)) / denom
        spread = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
        lo = max(0, center - spread)
        hi = min(1, center + spread)
        return (round(lo * 100, 1), round(hi * 100, 1))
