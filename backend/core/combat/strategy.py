"""Abstract base class for combat strategies."""
from abc import ABC, abstractmethod
from backend.core.combat.unit import Unit
from backend.core.combat.combat_result import CombatResult


class CombatStrategy(ABC):
    """Base class for all combat strategies (Strategy Pattern)."""

    @abstractmethod
    def can_handle(self, attacker: Unit, defender: Unit) -> bool:
        """Whether this strategy applies to the given matchup."""
        ...

    @abstractmethod
    def execute(self, attacker: Unit, defender: Unit, context: dict) -> CombatResult:
        """Execute combat calculation, returning base result before modifiers."""
        ...

    @property
    @abstractmethod
    def combat_type(self) -> str:
        ...

    @property
    def description(self) -> str:
        return ""
