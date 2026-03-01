"""Combat Resolver – selects strategy and applies modifier chain."""
from __future__ import annotations
from typing import Optional

from backend.core.combat.strategy import CombatStrategy
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.unit import Unit
from backend.core.combat.modifiers.modifier import CombatModifier, ModifierChain


class CombatResolver:
    """Resolves combat engagements via Strategy + Modifier Chain patterns."""

    def __init__(
        self,
        strategies: list[CombatStrategy] | None = None,
        modifiers: list[CombatModifier] | None = None,
    ):
        from backend.core.combat.strategies import ALL_STRATEGIES
        from backend.core.combat.modifiers import ALL_MODIFIERS

        self.strategies = strategies or list(ALL_STRATEGIES)
        self.modifier_chain = ModifierChain()
        for mod in (modifiers or ALL_MODIFIERS):
            self.modifier_chain.add(mod)
        self._log: list[dict] = []

    # ── Main Entry ─────────────────────────────────────────────────────────
    def resolve(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        """Select strategy, execute combat, apply modifiers, log result."""
        strategy = self._select_strategy(attacker, defender)
        if strategy is None:
            return CombatResult(
                combat_type="NONE",
                turn=context.get("turn", 0),
                attacker_id=attacker.unit_id,
                defender_id=defender.unit_id,
                summary=f"無適用戰鬥策略: {attacker.unit_type.value} vs {defender.unit_type.value}",
            )

        # Execute base combat
        result = strategy.execute(attacker, defender, context)

        # Apply modifiers to attacker damage
        atk_ctx = {**context, "attacker": defender, "unit": defender, "side": "ATTACKER"}
        result.attacker_damage = self.modifier_chain.apply_all(result.attacker_damage, atk_ctx)

        # Apply modifiers to defender damage
        def_ctx = {**context, "attacker": attacker, "unit": attacker, "side": "DEFENDER"}
        mod_def_dmg = self.modifier_chain.apply_all(result.defender_damage, def_ctx)

        # Audit trail
        result.modifier_explanations = self.modifier_chain.get_explanation(
            result.base_damage, def_ctx
        )
        result.defender_damage = mod_def_dmg

        # Apply damage to units
        attacker.take_damage(result.attacker_damage)
        defender.take_damage(result.defender_damage)

        # Track combat turns
        attacker.turns_in_combat += 1
        defender.turns_in_combat += 1

        # Log
        self._log.append(result.to_dict())

        return result

    # ── Strategy Selection ─────────────────────────────────────────────────
    def _select_strategy(self, attacker: Unit, defender: Unit) -> Optional[CombatStrategy]:
        for s in self.strategies:
            if s.can_handle(attacker, defender):
                return s
        return None

    @property
    def combat_log(self) -> list[dict]:
        return list(self._log)

    def clear_log(self):
        self._log.clear()
