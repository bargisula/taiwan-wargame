"""N-class: Naval Interdiction (v3.0 — 所有係數從 config 讀取).

ROC 海軍攔截 PLA 渡海船團。
- NAVAL：反艦飛彈
- SUBMARINE：魚雷（只攻 AT_SEA）
武器消耗使用 weapon_stocks + deplete_weapon。
"""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType, LandingPhase


class NavalInterdiction(CombatStrategy):
    combat_type = "NAVAL_INTERDICTION"
    description = "海軍攔截渡海船團"

    def _primary_weapon(self, attacker: Unit) -> str:
        return "anti_ship_missile" if attacker.unit_type == UnitType.NAVAL else "torpedo"

    def _has_weapon(self, attacker: Unit) -> bool:
        weapon = self._primary_weapon(attacker)
        return attacker.weapon_stocks.get(weapon, 0.0) > 0

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        if attacker.unit_type not in (UnitType.NAVAL, UnitType.SUBMARINE):
            return False
        if defender.landing_phase not in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT):
            return False
        if (attacker.unit_type == UnitType.SUBMARINE
                and defender.landing_phase != LandingPhase.AT_SEA):
            return False
        return self._has_weapon(attacker)

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        turn = context.get("turn", 0)
        weather = context.get("weather_mods", {})
        naval_eff = weather.get("naval_effectiveness", 1.0)
        hit_mult = weather.get("hit_rate_mult", 1.0)

        p = context.get("strategy_params", {}).get("naval", {})

        if not self._has_weapon(attacker):
            return CombatResult(
                combat_type=self.combat_type, turn=turn,
                attacker_id=attacker.unit_id, defender_id=defender.unit_id,
                summary=f"{attacker.name} 彈盡，無法攔截",
            )

        if attacker.unit_type == UnitType.NAVAL:
            coeff = p.get("missile_base_coeff", 0.20)
            max_dmg = p.get("missile_max_damage", 0.20)
            depletion = p.get("missile_depletion", 0.15)
            phase_mod = p.get("missile_beach_phase_mod", 0.6)

            attacker.deplete_weapon("anti_ship_missile", depletion)

            base = attacker.firepower * attacker.effective_strength * coeff * random.uniform(0.8, 1.3)
            pm = phase_mod if defender.landing_phase == LandingPhase.BEACH_ASSAULT else 1.0
            damage = min(base * pm * naval_eff * hit_mult, max_dmg)

            attacker.sync_ammo_from_stocks()

            return CombatResult(
                combat_type=self.combat_type, turn=turn,
                attacker_id=attacker.unit_id, defender_id=defender.unit_id,
                attacker_damage=0.0, defender_damage=damage, base_damage=base,
                summary=f"海軍攔截: {attacker.name} 反艦飛彈 → {defender.name} | 損傷 {damage:.1%}",
            )
        else:
            coeff = p.get("torpedo_base_coeff", 0.25)
            max_dmg = p.get("torpedo_max_damage", 0.40)
            depletion = p.get("torpedo_depletion", 0.10)

            attacker.deplete_weapon("torpedo", depletion)

            base = attacker.firepower * attacker.effective_strength * coeff * random.uniform(0.7, 1.4)
            damage = min(base * naval_eff * hit_mult, max_dmg)

            attacker.sync_ammo_from_stocks()

            return CombatResult(
                combat_type=self.combat_type, turn=turn,
                attacker_id=attacker.unit_id, defender_id=defender.unit_id,
                attacker_damage=0.0, defender_damage=damage, base_damage=base,
                special_effects={"torpedo_hit": True},
                summary=f"潛艦攻擊: {attacker.name} 魚雷 → {defender.name} | 損傷 {damage:.1%}",
            )
