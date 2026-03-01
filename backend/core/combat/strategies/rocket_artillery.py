"""J-class: Rocket Artillery Saturation (v3.0 — 所有係數從 config 讀取)."""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType


class RocketArtillery(CombatStrategy):
    combat_type = "ROCKET_ARTILLERY"
    description = "火箭炮區域飽和打擊"

    _ARTILLERY_TYPES = {UnitType.ARTILLERY, UnitType.ROCKET_ARTILLERY}

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        return attacker.unit_type in self._ARTILLERY_TYPES

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        weather = context.get("weather_mods", {})
        hit_mult = weather.get("hit_rate_mult", 1.0)

        p = context.get("strategy_params", {}).get("rocket_artillery", {})
        base_coeff = p.get("base_coeff", 0.20)
        max_dmg = p.get("max_damage", 0.35)
        cb_base = p.get("counter_battery_base", 0.1)
        cb_dmg_min = p.get("counter_battery_damage_min", 0.05)
        cb_dmg_max = p.get("counter_battery_damage_max", 0.15)
        morale_ratio = p.get("morale_shock_ratio", 0.5)
        fort_reduction = p.get("fortification_reduction", 0.4)

        mm = context.get("matchup_matrix", {})
        mu = mm.get(f"{attacker.unit_type.value}_vs_{defender.unit_type.value}", 1.0)

        base = attacker.firepower * attacker.effective_strength * base_coeff
        target_density = context.get("target_density", 1.0)
        concentration_mult = 1.0 + (target_density - 1.0) * 0.5
        range_factor = context.get("range_factor", 1.0)

        raw = base * concentration_mult * range_factor * random.uniform(0.7, 1.3) * hit_mult * mu
        fortification = context.get("fortification_level", 0.0)
        raw *= (1.0 - fortification * fort_reduction)
        raw = min(raw, max_dmg)

        counter_battery = context.get("counter_battery_threat", cb_base)
        dmg_to_arty = random.uniform(cb_dmg_min, cb_dmg_max) if random.random() < counter_battery else 0.0
        morale_shock = raw * morale_ratio

        wc = context.get("weapon_consumption", {}).get(attacker.unit_type.value, {})
        for weapon, amount in wc.items():
            attacker.deplete_weapon(weapon, amount)
        attacker.sync_ammo_from_stocks()

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=dmg_to_arty, defender_damage=raw, base_damage=raw,
            special_effects={"morale_shock": round(morale_shock, 3), "counter_battery_hit": dmg_to_arty > 0},
            summary=f"火箭炮飽和打擊: {attacker.name} → {defender.name} | 損傷 {raw:.1%}",
        )
