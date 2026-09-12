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

    # ── 跨引擎共用狀態（三引擎皆可讀，由各引擎寫入自己負責的部分）────────────

    # 地面戰節點控制快照：節點 ID → "ATTACKER" | "DEFENDER" | "NEUTRAL"
    # 由 ground_combat.py 每回合更新
    node_controls: dict[str, str] = field(default_factory=dict)

    # 節點補給線通斷：節點 ID → True(有補給) | False(斷糧)
    node_supply_status: dict[str, bool] = field(default_factory=dict)

    # 本回合地面戰引擎產生的事件（供 RL 觀測與日誌用）
    ground_events: list[dict] = field(default_factory=list)

    # 戰力快照（由 simulation_engine 每回合更新，供 RL observation 用）
    pla_island_strength: float = 0.0   # PLA 島上 ESTABLISHED 地面部隊合計
    roc_total_strength: float = 0.0    # ROC 全體殘存部隊合計

    # 情報品質（由 intelligence_system 更新，供地面戰引擎與 RL 讀取）
    intel_quality: float = 1.0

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
            "node_controls": self.node_controls,
            "node_supply_status": self.node_supply_status,
            "pla_island_strength": self.pla_island_strength,
            "roc_total_strength": self.roc_total_strength,
            "intel_quality": self.intel_quality,
        }
