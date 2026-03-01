"""Intelligence system – detection, feint analysis, hit-rate bonuses."""
from __future__ import annotations
import random


class IntelligenceSystem:
    """Models intelligence quality effects on combat outcomes."""

    def __init__(self, roc_quality: float = 0.5, pla_quality: float = 0.6):
        self.roc_quality = max(0.0, min(1.0, roc_quality))
        self.pla_quality = max(0.0, min(1.0, pla_quality))

    def detect_feint(self, pla_plan: dict) -> dict:
        """ROC attempts to determine PLA's real main attack direction."""
        roll = random.random()
        if roll < self.roc_quality:
            return {
                "success": True,
                "assessed_main_attack": pla_plan.get("main_attack", "NORTH"),
                "confidence": "HIGH",
            }
        elif roll < self.roc_quality + 0.2:
            return {
                "success": False,
                "assessed_main_attack": pla_plan.get("main_attack", "NORTH"),
                "confidence": "MEDIUM",
            }
        else:
            return {
                "success": False,
                "assessed_main_attack": pla_plan.get("feint_direction", "SOUTH"),
                "confidence": "LOW",
            }

    def apply_intel_bonus(self, base_hit_rate: float, side: str) -> float:
        """Apply intelligence quality bonus to hit rate."""
        quality = self.roc_quality if side == "ROC" else self.pla_quality
        bonus = quality * 0.3
        return min(0.95, base_hit_rate * (1.0 + bonus))

    def detect_submarine(self, base_prob: float = 0.3) -> bool:
        """ROC attempts to detect PLA submarine."""
        effective = base_prob * (1.0 + self.roc_quality * 0.5)
        return random.random() < effective

    def cyber_disruption(self) -> dict:
        """PLA cyber warfare disruption attempt."""
        if random.random() < self.pla_quality * 0.4:
            severity = random.choice(["MINOR", "MODERATE", "SEVERE"])
            effects = {
                "MINOR": {"comm_penalty": 0.1, "radar_penalty": 0.05},
                "MODERATE": {"comm_penalty": 0.25, "radar_penalty": 0.15},
                "SEVERE": {"comm_penalty": 0.5, "radar_penalty": 0.3},
            }
            return {"disrupted": True, "severity": severity, **effects[severity]}
        return {"disrupted": False}
