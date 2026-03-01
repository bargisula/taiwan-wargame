"""Combat modifier system – chain of responsibility pattern."""
from __future__ import annotations
from abc import ABC, abstractmethod


class CombatModifier(ABC):
    """Base class for combat modifiers."""

    @abstractmethod
    def apply(self, damage: float, context: dict) -> float:
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...


class ModifierChain:
    """Ordered chain of modifiers applied sequentially."""

    def __init__(self):
        self.modifiers: list[CombatModifier] = []

    def add(self, modifier: CombatModifier) -> "ModifierChain":
        self.modifiers.append(modifier)
        return self

    def apply_all(self, base_damage: float, context: dict) -> float:
        damage = base_damage
        for mod in self.modifiers:
            damage = mod.apply(damage, context)
        return max(0.0, damage)

    def get_explanation(self, base_damage: float, context: dict) -> list[dict]:
        """Return per-modifier audit trail for AAR."""
        trail = []
        damage = base_damage
        for mod in self.modifiers:
            new_damage = mod.apply(damage, context)
            trail.append({
                "modifier_name": mod.name,
                "before": round(damage, 4),
                "after": round(new_damage, 4),
                "change": round(new_damage - damage, 4),
                "multiplier": round(new_damage / damage, 3) if damage > 0 else 1.0,
            })
            damage = new_damage
        return trail
