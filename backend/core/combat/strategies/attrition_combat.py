"""A-class: Attrition Combat (v3.0 — 所有係數從 config 讀取)."""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType


_GROUND_TYPES = {
    UnitType.GROUND, UnitType.ARMORED, UnitType.ENGINEER, UnitType.AMPHIBIOUS,
}


class AttritionCombat(CombatStrategy):
    combat_type = "ATTRITION"
    description = "雙向地面消耗戰"

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        return attacker.unit_type in _GROUND_TYPES and defender.unit_type in _GROUND_TYPES

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        turn = context.get("turn", 0)
        terrain_defense = context.get("terrain_defense", 1.0)
        weather = context.get("weather_mods", {})
        hit_mult = weather.get("hit_rate_mult", 1.0)

        p = context.get("strategy_params", {}).get("attrition", {})
        atk_coeff = p.get("attacker_damage_coeff", 0.12)
        def_coeff = p.get("defender_damage_coeff", 0.08)
        max_atk = p.get("max_attacker_damage", 0.30)
        max_def = p.get("max_defender_damage", 0.40)

        mm = context.get("matchup_matrix", {})
        atk_mu = mm.get(f"{attacker.unit_type.value}_vs_{defender.unit_type.value}", 1.0)
        def_mu = mm.get(f"{defender.unit_type.value}_vs_{attacker.unit_type.value}", 1.0)

        # 攻→守
        base_def = attacker.firepower * attacker.effective_strength * atk_coeff
        def_dmg = base_def * random.uniform(0.8, 1.2) / max(terrain_defense, 0.01)
        def_dmg *= attacker.hit_rate * hit_mult * atk_mu
        def_dmg = max(0.0, min(def_dmg, max_def))

        # 守→攻
        base_atk = defender.firepower * defender.effective_strength * def_coeff
        atk_dmg = base_atk * random.uniform(0.8, 1.2) * terrain_defense
        atk_dmg *= defender.hit_rate * hit_mult * def_mu
        atk_dmg = max(0.0, min(atk_dmg, max_atk))

        # 武器消耗
        wc = context.get("weapon_consumption", {})
        atk_wc = wc.get(attacker.unit_type.value, {})
        def_wc = wc.get(defender.unit_type.value, {})
        for weapon, amount in atk_wc.items():
            attacker.deplete_weapon(weapon, amount)
        for weapon, amount in def_wc.items():
            defender.deplete_weapon(weapon, amount)
        attacker.sync_ammo_from_stocks()
        defender.sync_ammo_from_stocks()

        return CombatResult(
            combat_type=self.combat_type, turn=turn,
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=atk_dmg, defender_damage=def_dmg,
            base_damage=base_def,
            modifier_explanations=[
                {"type": "terrain_defense", "value": round(terrain_defense, 2)},
                {"type": "matchup_atk", "value": round(atk_mu, 2)},
            ],
            summary=f"地面消耗戰: {attacker.name} vs {defender.name} | 攻損 {atk_dmg:.1%}, 守損 {def_dmg:.1%}",
        )
