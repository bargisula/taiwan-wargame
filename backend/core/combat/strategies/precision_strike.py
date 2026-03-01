"""E-class: Precision Strike (v3.0 — 所有係數從 config 讀取)."""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType


class PrecisionStrike(CombatStrategy):
    combat_type = "PRECISION_STRIKE"
    description = "精準打擊設施"

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        return attacker.unit_type == UnitType.MISSILE

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        p = context.get("strategy_params", {}).get("precision_strike", {})
        dmg_min = p.get("damage_per_missile_min", 0.08)
        dmg_max = p.get("damage_per_missile_max", 0.15)
        max_facility = p.get("max_facility_damage", 0.8)
        personnel_ratio = p.get("personnel_damage_ratio", 0.1)

        salvo_size = max(1, int(attacker.firepower * 10))
        intercept_rate = context.get("missile_intercept_rate", 0.3)

        missiles_through = sum(1 for _ in range(salvo_size) if random.random() > intercept_rate)
        facility_damage = min(max_facility, missiles_through * random.uniform(dmg_min, dmg_max))

        target_type = context.get("target_facility", "GENERIC")
        facility_effects = {}
        if target_type == "RADAR":
            facility_effects["radar_degradation"] = facility_damage
        elif target_type == "PORT":
            facility_effects["port_capacity_loss"] = facility_damage
        elif target_type == "AIRFIELD":
            facility_effects["airfield_capacity_loss"] = facility_damage
        elif target_type == "POWER_GRID":
            facility_effects["power_grid_loss"] = facility_damage
        else:
            facility_effects["general_infrastructure_loss"] = facility_damage

        personnel_damage = facility_damage * personnel_ratio

        wc = context.get("weapon_consumption", {}).get("MISSILE", {})
        for weapon, amount in wc.items():
            attacker.deplete_weapon(weapon, amount)
        attacker.sync_ammo_from_stocks()

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=0.0, defender_damage=personnel_damage,
            base_damage=facility_damage,
            special_effects={
                "salvo_size": salvo_size, "missiles_through": missiles_through,
                "facility_damage": round(facility_damage, 3), "facility_effects": facility_effects,
            },
            summary=f"精準打擊: {attacker.name} → {target_type} | 發射{salvo_size}枚 命中{missiles_through}枚 設施損傷{facility_damage:.1%}",
        )
