"""Game State – manages the runtime state of a simulation (Phase 2 stub)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from backend.data.models.scenario import Scenario


@dataclass
class GameState:
    """Runtime state for a single simulation run."""

    scenario: Scenario
    turn: int = 0
    day: int = 0
    phase: str = "SETUP"  # SETUP | COMBAT | RESOLVED

    # Aggregated stats (to be expanded in Phase 2)
    roc_morale: float = 1.0
    pla_morale: float = 1.0
    roc_casualties: int = 0
    pla_casualties: int = 0
    supply_status: float = 1.0

    # Support effects applied
    support_effects: dict = field(default_factory=dict)

    # Event log
    events: list[dict] = field(default_factory=list)

    def apply_scenario_effects(self, support_effects: dict) -> None:
        """Apply initial scenario parameters and support effects to game state."""
        self.support_effects = support_effects

        roc = self.scenario.roc_preparation
        self.supply_status = min(
            roc.ammo_stockpile_days / 60.0,
            roc.fuel_reserve_days / 90.0,
        )

        # Intelligence quality boost from support
        intel_boost = support_effects.get("roc_intelligence_quality", 0.0)
        effective_intel = min(1.0, roc.intelligence.quality + intel_boost)

        self.events.append({
            "turn": 0,
            "type": "INIT",
            "message": f"遊戲初始化完成 - 情報品質: {effective_intel:.2f}, "
                       f"補給狀態: {self.supply_status:.2f}",
        })

    def advance_turn(self) -> None:
        """Advance to the next turn (Phase 2 implementation)."""
        self.turn += 1
        self.day += 1
        # Phase 2: combat resolution, event processing, etc.

    def to_dict(self) -> dict:
        """Serialize state for storage/API response."""
        return {
            "scenario_id": self.scenario.scenario_id,
            "turn": self.turn,
            "day": self.day,
            "phase": self.phase,
            "roc_morale": self.roc_morale,
            "pla_morale": self.pla_morale,
            "roc_casualties": self.roc_casualties,
            "pla_casualties": self.pla_casualties,
            "supply_status": self.supply_status,
            "support_effects": self.support_effects,
            "events": self.events,
        }
