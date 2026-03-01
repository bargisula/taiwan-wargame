"""C-class: Air Defense Interception (v3.0 — 所有係數從 config 讀取)."""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType


class AirDefenseCombat(CombatStrategy):
    combat_type = "AIR_DEFENSE"
    description = "防空攔截"

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        return attacker.unit_type == UnitType.AIR_DEFENSE and defender.unit_type == UnitType.AIR

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        weather = context.get("weather_mods", {})
        hit_mult = weather.get("hit_rate_mult", 1.0)

        p = context.get("strategy_params", {}).get("air_defense", {})
        p_detect = min(0.95, p.get("p_detect_base", 0.6) + attacker.effective_strength * p.get("p_detect_strength_bonus", 0.3))
        p_lock = min(0.90, p.get("p_lock_base", 0.5) + attacker.firepower * p.get("p_lock_firepower_bonus", 0.35))
        p_hit = min(0.85, attacker.hit_rate * p.get("p_hit_mult", 1.2) * hit_mult)

        ew_penalty = context.get("ew_penalty", 0.0)
        p_detect *= max(0.2, 1.0 - ew_penalty)
        p_kill = p_detect * p_lock * p_hit

        attempts = {"COMPANY": 1, "BATTALION": 2, "BRIGADE": 3}.get(attacker.echelon.value, 2)

        dmg_min = p.get("damage_per_hit_min", 0.15)
        dmg_max = p.get("damage_per_hit_max", 0.30)
        max_total = p.get("max_total_damage", 0.6)

        total_damage = 0.0
        for _ in range(attempts):
            if random.random() < p_kill:
                total_damage += random.uniform(dmg_min, dmg_max)
        total_damage = min(total_damage, max_total)

        sead_risk = context.get("sead_threat", 0.0)
        dmg_to_ad = sead_risk * random.uniform(0.05, 0.15) if random.random() < sead_risk else 0.0

        ammo_per = p.get("ammo_per_attempt", 0.06)
        wc = context.get("weapon_consumption", {}).get("AIR_DEFENSE", {})
        for weapon, amount in wc.items():
            attacker.deplete_weapon(weapon, amount * attempts)
        attacker.sync_ammo_from_stocks()

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=dmg_to_ad, defender_damage=total_damage, base_damage=total_damage,
            special_effects={"p_kill": round(p_kill, 3), "attempts": attempts},
            summary=f"防空攔截: {attacker.name} 攔截 {defender.name} | P(kill)={p_kill:.1%} 損傷 {total_damage:.1%}",
        )
