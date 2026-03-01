"""K-class: Amphibious Landing 3-phase (v3.0 — 所有係數從 config 讀取)."""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType, LandingPhase


class AmphibiousLanding(CombatStrategy):
    combat_type = "AMPHIBIOUS_LANDING"
    description = "兩棲登陸作戰（三階段狀態機）"

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        return (
            attacker.unit_type == UnitType.AMPHIBIOUS
            and attacker.landing_phase not in (LandingPhase.NONE, LandingPhase.ESTABLISHED)
        )

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        phase = attacker.landing_phase
        if phase == LandingPhase.AT_SEA:
            return self._phase_at_sea(attacker, defender, context)
        elif phase == LandingPhase.BEACH_ASSAULT:
            return self._phase_beach(attacker, defender, context)
        elif phase == LandingPhase.CONSOLIDATING:
            return self._phase_consolidate(attacker, defender, context)
        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            summary="登陸階段異常",
        )

    def _phase_at_sea(self, attacker, defender, context):
        p = context.get("strategy_params", {}).get("amphibious", {})
        weather = context.get("weather_mods", {})
        landing_diff = weather.get("landing_difficulty", 1.0)

        anti_ship = p.get("at_sea_anti_ship_threat", 0.3) * landing_diff
        sub_threat = p.get("at_sea_submarine_threat", 0.2)
        as_dmg_range = p.get("at_sea_anti_ship_damage", [0.10, 0.25])
        sub_dmg_range = p.get("at_sea_submarine_damage", [0.15, 0.30])
        max_dmg = p.get("at_sea_max_damage", 0.5)

        damage = 0.0
        if random.random() < anti_ship:
            damage += random.uniform(*as_dmg_range)
        if random.random() < sub_threat:
            damage += random.uniform(*sub_dmg_range)
        damage = min(damage, max_dmg)

        phase_advance = attacker.strength - damage > 0.2

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=damage, defender_damage=0.0, base_damage=damage,
            special_effects={
                "phase": "AT_SEA", "phase_advance": phase_advance,
                "next_phase": "BEACH_ASSAULT" if phase_advance else "AT_SEA",
            },
            summary=f"海上航渡: {attacker.name} | 損失 {damage:.1%}{' → 搶灘' if phase_advance else ''}",
        )

    def _phase_beach(self, attacker, defender, context):
        p = context.get("strategy_params", {}).get("amphibious", {})
        weather = context.get("weather_mods", {})
        hit_mult = weather.get("hit_rate_mult", 1.0)

        beach_def_mult = p.get("beach_defense_mult", 0.3)
        mine_coeff = p.get("beach_mine_trigger_coeff", 0.005)
        mine_dmg_range = p.get("beach_mine_damage", [0.10, 0.25])
        def_fire_coeff = p.get("beach_defender_fire_coeff", 0.3)
        atk_fire_coeff = p.get("beach_attacker_fire_coeff", 0.15)
        max_atk_dmg = p.get("beach_max_attacker_damage", 0.5)
        max_def_dmg = p.get("beach_max_defender_damage", 0.15)

        mine_density = context.get("mine_density", 0)
        mine_damage = 0.0
        mine_triggered = False
        if mine_density > 0 and random.random() < mine_density * mine_coeff:
            mine_triggered = True
            mine_damage = random.uniform(*mine_dmg_range)

        defender_fire = defender.effective_strength * defender.firepower * def_fire_coeff
        beach_damage = defender_fire * random.uniform(0.8, 1.4) * defender.hit_rate * hit_mult
        total_to_attacker = min(max_atk_dmg, beach_damage + mine_damage)

        atk_eff = attacker.effective_strength * beach_def_mult
        atk_fire = atk_eff * attacker.firepower * atk_fire_coeff
        dmg_to_defender = min(max_def_dmg, atk_fire * random.uniform(0.6, 1.2) * attacker.hit_rate * hit_mult)

        phase_advance = attacker.strength - total_to_attacker > 0.15

        wc = context.get("weapon_consumption", {}).get("AMPHIBIOUS", {})
        for w, a in wc.items():
            attacker.deplete_weapon(w, a)
        attacker.sync_ammo_from_stocks()

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=total_to_attacker, defender_damage=dmg_to_defender,
            base_damage=total_to_attacker,
            special_effects={
                "phase": "BEACH_ASSAULT", "mine_triggered": mine_triggered,
                "phase_advance": phase_advance,
                "next_phase": "CONSOLIDATING" if phase_advance else "BEACH_ASSAULT",
            },
            summary=f"搶灘: {attacker.name} | 損失 {total_to_attacker:.1%}{' (觸雷!)' if mine_triggered else ''}{' → 建立灘頭' if phase_advance else ''}",
        )

    def _phase_consolidate(self, attacker, defender, context):
        p = context.get("strategy_params", {}).get("amphibious", {})
        weather = context.get("weather_mods", {})
        hit_mult = weather.get("hit_rate_mult", 1.0)

        recovery_rate = p.get("consolidation_recovery_rate", 0.15)
        fire_coeff = p.get("consolidation_fire_coeff", 0.2)
        max_atk_dmg = p.get("consolidation_max_attacker_damage", 0.3)
        max_def_dmg = p.get("consolidation_max_defender_damage", 0.25)
        turns_needed = p.get("consolidation_turns_needed", 3)

        consolidation_turns = context.get("consolidation_turns", 1)
        recovery = min(1.0, 0.5 + consolidation_turns * recovery_rate)
        atk_eff = attacker.effective_strength * recovery

        a_fire = atk_eff * attacker.firepower * fire_coeff
        d_fire = defender.effective_strength * defender.firepower * fire_coeff

        dmg_to_atk = min(max_atk_dmg, d_fire * random.uniform(0.7, 1.3) * defender.hit_rate * hit_mult)
        dmg_to_def = min(max_def_dmg, a_fire * random.uniform(0.7, 1.3) * attacker.hit_rate * hit_mult)

        phase_advance = consolidation_turns >= turns_needed

        return CombatResult(
            combat_type=self.combat_type, turn=context.get("turn", 0),
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=dmg_to_atk, defender_damage=dmg_to_def, base_damage=dmg_to_def,
            special_effects={
                "phase": "CONSOLIDATING", "recovery_factor": round(recovery, 2),
                "phase_advance": phase_advance,
                "next_phase": "ESTABLISHED" if phase_advance else "CONSOLIDATING",
            },
            summary=f"鞏固灘頭: {attacker.name} (回合{consolidation_turns}) | 恢復{recovery:.0%}{' → 確立' if phase_advance else ''}",
        )
