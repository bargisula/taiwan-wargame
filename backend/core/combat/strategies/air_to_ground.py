"""B-class: Air-to-Ground Strike (v3.0 — 所有係數從 config 讀取)."""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType

_GROUND_TARGETS = {
    UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY,
    UnitType.ROCKET_ARTILLERY, UnitType.ENGINEER, UnitType.AMPHIBIOUS,
    UnitType.AIR_DEFENSE,   # 防空陣地可被空中打擊壓制
}


class AirToGroundCombat(CombatStrategy):
    combat_type = "AIR_TO_GROUND"
    description = "空對地打擊"

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        return attacker.unit_type == UnitType.AIR and defender.unit_type in _GROUND_TARGETS

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        weather = context.get("weather_mods", {})
        hit_mult = weather.get("hit_rate_mult", 1.0)
        air_sortie = weather.get("air_sortie_mult", 1.0)

        p = context.get("strategy_params", {}).get("air_to_ground", {})
        base_coeff = p.get("base_coeff", 0.25)
        ad_factor = p.get("ad_suppression_factor", 0.6)
        max_dmg = p.get("max_damage", 0.35)
        counter_base = p.get("counter_risk_base", 0.05)

        mm = context.get("matchup_matrix", {})
        mu = mm.get(f"AIR_vs_{defender.unit_type.value}", 1.0)

        # 天氣影響出擊率
        if air_sortie < random.random():
            return CombatResult(
                combat_type=self.combat_type, turn=context.get("turn", 0),
                attacker_id=attacker.unit_id, defender_id=defender.unit_id,
                summary=f"天候不佳，{attacker.name} 取消空對地出擊",
            )

        base = attacker.firepower * attacker.effective_strength * base_coeff
        ad_suppression = context.get("air_defense_suppression", 0.0)
        effectiveness = max(0.1, 1.0 - ad_suppression * ad_factor)

        dmg = base * effectiveness * random.uniform(0.7, 1.3) * attacker.hit_rate * hit_mult * mu
        dmg = min(dmg, max_dmg)

        counter_risk = counter_base * defender.effective_strength
        dmg_to_air = counter_risk * random.uniform(0.5, 1.5) if random.random() < 0.3 else 0.0

        wc = context.get("weapon_consumption", {}).get("AIR", {})
        for weapon, amount in wc.items():
            attacker.deplete_weapon(weapon, amount)
        attacker.sync_ammo_from_stocks()

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=dmg_to_air, defender_damage=dmg, base_damage=dmg,
            summary=f"空對地打擊: {attacker.name} → {defender.name} | 地面損失 {dmg:.1%}",
        )
