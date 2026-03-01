"""NavalSurfaceCombat – 海面艦艇對戰（雙向，涵蓋所有新艦型）。

適用場景：
  - PLA NAVAL_STRIKE vs ROC NAVAL/SUBMARINE/COASTAL_MISSILE
  - ROC NAVAL/SUBMARINE vs PLA NAVAL_STRIKE/CARRIER_GROUP/NAVAL_SUPPORT
  - PLA SUBMARINE vs ROC NAVAL/SUBMARINE
  - ROC COASTAL_MISSILE vs PLA 任何艦型

NavalInterdiction（優先順序更高）已處理：
  ROC NAVAL/SUBMARINE → PLA AT_SEA/BEACH_ASSAULT（運輸群攔截）
本 strategy 接手其餘所有海面交戰。
"""
import random

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit, UnitType

# 可參與海面交戰的艦型（攻擊方 & 防禦方）
_NAVAL_TYPES = frozenset({
    UnitType.NAVAL, UnitType.SUBMARINE, UnitType.NAVAL_STRIKE,
    UnitType.CARRIER_GROUP, UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO,
    UnitType.NAVAL_SUPPORT, UnitType.MINESWEEPER, UnitType.COASTAL_MISSILE,
})

# 攻擊方主武器（無武器則不能攻擊）
_PRIMARY_WEAPON: dict[UnitType, str | None] = {
    UnitType.NAVAL:           "anti_ship_missile",
    UnitType.SUBMARINE:       "torpedo",
    UnitType.NAVAL_STRIKE:    "anti_ship_missile",
    UnitType.COASTAL_MISSILE: "anti_ship_missile",
    UnitType.NAVAL_SUPPORT:   "anti_ship_missile",
    UnitType.CARRIER_GROUP:   "anti_ship_missile",
    UnitType.MINESWEEPER:     None,   # 掃雷艦不直接攻擊
    UnitType.TRANSPORT_HEAVY: None,   # 運輸群無武裝
    UnitType.TRANSPORT_RORO:  None,
}


class NavalSurfaceCombat(CombatStrategy):
    combat_type = "NAVAL_SURFACE"
    description = "海面艦艇對戰（雙向）"

    def _primary_weapon(self, attacker: Unit) -> str | None:
        return _PRIMARY_WEAPON.get(attacker.unit_type)

    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        if attacker.unit_type not in _NAVAL_TYPES:
            return False
        if defender.unit_type not in _NAVAL_TYPES:
            return False
        weapon = self._primary_weapon(attacker)
        if weapon is None:
            return False
        return attacker.weapon_stocks.get(weapon, 0.0) > 0

    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        turn = context.get("turn", 0)
        weather = context.get("weather_mods", {})
        naval_eff = weather.get("naval_effectiveness", 1.0)
        hit_mult = weather.get("hit_rate_mult", 1.0)

        # matchup_matrix 取損傷乘數
        matchup_matrix = context.get("matchup_matrix", {})
        key = f"{attacker.unit_type.value}_vs_{defender.unit_type.value}"
        matchup = matchup_matrix.get(key, 1.0)

        # 參數（可由 strategy_params.naval_surface 調整，否則用預設）
        sp = context.get("strategy_params", {}).get("naval_surface", {})
        base_coeff = sp.get("base_coeff", 0.14)
        max_dmg    = sp.get("max_damage", 0.28)

        weapon = self._primary_weapon(attacker)
        if not attacker.weapon_stocks.get(weapon, 0.0) > 0:
            return CombatResult(
                combat_type=self.combat_type, turn=turn,
                attacker_id=attacker.unit_id, defender_id=defender.unit_id,
                summary=f"{attacker.name} 彈盡，無法攻擊",
            )

        # 消耗武器
        attacker.deplete_weapon(weapon)
        attacker.sync_ammo_from_stocks()

        # 傷害：攻擊力 × 戰力 × 基礎係數 × matchup × 天氣
        base = (attacker.firepower * attacker.effective_strength
                * base_coeff * matchup * random.uniform(0.7, 1.3))
        # 防禦折減（護航艦、防禦力高的目標更難打傷）
        defense_factor = max(0.35, 1.0 - defender.defense * 0.45)
        damage = min(base * naval_eff * hit_mult * defense_factor, max_dmg)

        weapon_label = {
            "anti_ship_missile": "反艦飛彈",
            "torpedo": "魚雷",
        }.get(weapon, weapon)

        return CombatResult(
            combat_type=self.combat_type, turn=turn,
            attacker_id=attacker.unit_id, defender_id=defender.unit_id,
            attacker_damage=0.0,
            defender_damage=damage,
            base_damage=base,
            summary=(
                f"海面交戰: {attacker.name} {weapon_label}"
                f" → {defender.name} | 損傷 {damage:.1%}"
            ),
        )
