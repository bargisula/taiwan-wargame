"""Minefield management system – mines as terrain attributes."""
from __future__ import annotations
import random
from dataclasses import dataclass

from backend.core.combat.unit import Unit, UnitType


@dataclass
class Terrain:
    """Terrain cell with optional minefield."""
    location: str  # region name
    terrain_type: str = "PLAIN"  # URBAN/MOUNTAIN/PLAIN/BEACH/FOREST/COASTAL
    has_minefield: bool = False
    mine_density: int = 0          # 0-100, cumulative
    mine_type: str = "MIXED"       # ANTI_TANK / ANTI_PERSONNEL / MIXED


class MinefieldManager:
    """Manages mine deployment, triggering, and clearance."""

    # Fallback constants（當沒有傳入 config 時使用）
    TRIGGER_BASE_PROB = 0.003
    BEACH_TRIGGER_MULT = 1.67
    DAMAGE_RANGE = (0.10, 0.25)
    DAMAGE_RANGE_ANTI_TANK = (0.20, 0.40)
    MOVEMENT_PENALTY = 0.3
    CLEAR_RATE_PER_TURN = 10

    def __init__(self, config: dict | None = None):
        """初始化，優先從 combat_config.yaml 的 minefield 區段讀取參數。"""
        mf = (config or {}).get("minefield", {})
        self.TRIGGER_BASE_PROB    = mf.get("trigger_base_probability",  self.TRIGGER_BASE_PROB)
        self.BEACH_TRIGGER_MULT   = mf.get("beach_trigger_multiplier",  self.BEACH_TRIGGER_MULT)
        self.DAMAGE_RANGE         = tuple(mf.get("damage_range",         list(self.DAMAGE_RANGE)))
        self.DAMAGE_RANGE_ANTI_TANK = tuple(mf.get("damage_range_anti_tank", list(self.DAMAGE_RANGE_ANTI_TANK)))
        self.MOVEMENT_PENALTY     = mf.get("movement_penalty",          self.MOVEMENT_PENALTY)
        self.CLEAR_RATE_PER_TURN  = mf.get("clear_rate_per_turn",       self.CLEAR_RATE_PER_TURN)

    def deploy_mines(self, terrain: Terrain, density: int, mine_type: str = "MIXED"):
        """Deploy mines to a terrain cell."""
        terrain.has_minefield = True
        terrain.mine_density = min(100, terrain.mine_density + density)
        terrain.mine_type = mine_type

    def check_trigger(self, terrain: Terrain, unit: Unit) -> bool:
        """Check if a unit triggers a mine."""
        if not terrain.has_minefield or terrain.mine_density <= 0:
            return False

        prob = terrain.mine_density * self.TRIGGER_BASE_PROB

        # Beach landings have higher trigger rate
        if terrain.terrain_type == "BEACH":
            prob *= self.BEACH_TRIGGER_MULT

        # Armored vehicles more likely to trigger anti-tank mines
        if unit.unit_type == UnitType.ARMORED and terrain.mine_type in ("ANTI_TANK", "MIXED"):
            prob *= 1.3

        # Engineers reduce trigger probability
        if unit.unit_type == UnitType.ENGINEER:
            prob *= 0.4

        return random.random() < prob

    def trigger_mine(self, terrain: Terrain, unit: Unit) -> dict:
        """Calculate mine damage and effects."""
        # Determine damage range based on mine type vs unit type
        if terrain.mine_type in ("ANTI_TANK", "MIXED") and unit.unit_type == UnitType.ARMORED:
            damage = random.uniform(*self.DAMAGE_RANGE_ANTI_TANK)
        else:
            damage = random.uniform(*self.DAMAGE_RANGE)

        # Movement penalty
        original_speed = unit.movement_speed
        unit.movement_speed *= self.MOVEMENT_PENALTY

        # Morale shock
        morale_shock = damage * 0.4
        unit.morale = max(0, unit.morale - morale_shock)

        # Reduce mine density slightly (some mines consumed)
        terrain.mine_density = max(0, terrain.mine_density - 2)
        if terrain.mine_density == 0:
            terrain.has_minefield = False

        return {
            "damage": round(damage, 3),
            "morale_shock": round(morale_shock, 3),
            "movement_penalty": round(original_speed - unit.movement_speed, 3),
            "remaining_density": terrain.mine_density,
        }

    def clear_mines(self, terrain: Terrain, engineer_unit: Unit, turns: int = 1) -> dict:
        """Engineer unit clears mines over time."""
        if not terrain.has_minefield:
            return {"cleared": 0, "remaining": 0}

        # Clear rate depends on engineer effectiveness
        rate = self.CLEAR_RATE_PER_TURN * engineer_unit.effective_strength * turns
        cleared = min(terrain.mine_density, int(rate))
        terrain.mine_density = max(0, terrain.mine_density - cleared)

        if terrain.mine_density == 0:
            terrain.has_minefield = False

        return {
            "cleared": cleared,
            "remaining": terrain.mine_density,
            "minefield_active": terrain.has_minefield,
        }
