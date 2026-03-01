"""Combat result data structure."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CombatResult:
    """Result of a single combat engagement."""

    combat_type: str
    turn: int

    attacker_id: str
    defender_id: str

    # Damage
    attacker_damage: float = 0.0   # damage TO attacker
    defender_damage: float = 0.0   # damage TO defender
    base_damage: float = 0.0       # pre-modifier damage

    # Modifier audit trail (for AAR)
    modifier_explanations: list[dict] = field(default_factory=list)

    # Special effects
    special_effects: dict = field(default_factory=dict)

    # Text summary
    summary: str = ""

    def to_dict(self) -> dict:
        return {
            "combat_type": self.combat_type,
            "turn": self.turn,
            "attacker_id": self.attacker_id,
            "defender_id": self.defender_id,
            "attacker_damage": round(self.attacker_damage, 4),
            "defender_damage": round(self.defender_damage, 4),
            "modifier_explanations": self.modifier_explanations,
            "special_effects": self.special_effects,
            "summary": self.summary,
        }
