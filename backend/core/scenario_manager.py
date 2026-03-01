"""Scenario Manager – core business logic for scenario CRUD and validation."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from backend.core.config_loader import (
    load_scenario_from_yaml,
    load_support_items_library,
    list_scenario_files,
)
from backend.data.models.scenario import (
    Scenario,
    ScenarioCreate,
    ScenarioUpdate,
    SupportItem,
    ValidationResult,
)
from backend.data.repositories.scenario_repository import ScenarioRepository


class ScenarioManager:
    """High-level facade for scenario operations."""

    def __init__(self, repo: ScenarioRepository, support_items_path: Optional[str] = None):
        self.repo = repo
        self._support_items = load_support_items_library(support_items_path)

    # ── CRUD ───────────────────────────────────────────────────────────────
    def create_scenario(self, data: ScenarioCreate) -> Scenario:
        """Validate and persist a new scenario."""
        scenario = Scenario(**data.model_dump())
        result = self.validate(scenario)
        if not result.valid:
            raise ValueError(f"Validation failed: {'; '.join(result.errors)}")
        self.repo.create(scenario)
        return self.repo.get_by_id(scenario.scenario_id)

    def get_scenario(self, scenario_id: str) -> Optional[Scenario]:
        return self.repo.get_by_id(scenario_id)

    def list_scenarios(self) -> list[Scenario]:
        return self.repo.list_all()

    def update_scenario(self, scenario_id: str, data: ScenarioUpdate) -> Optional[Scenario]:
        existing = self.repo.get_by_id(scenario_id)
        if existing is None:
            return None
        update_dict = data.model_dump(exclude_none=True)
        merged = existing.model_copy(update=update_dict)
        result = self.validate(merged)
        if not result.valid:
            raise ValueError(f"Validation failed: {'; '.join(result.errors)}")
        self.repo.update(merged)
        return self.repo.get_by_id(scenario_id)

    def delete_scenario(self, scenario_id: str) -> bool:
        return self.repo.delete(scenario_id)

    # ── Validation ─────────────────────────────────────────────────────────
    def validate(self, scenario: Scenario) -> ValidationResult:
        """Validate scenario parameters for logical consistency."""
        errors: list[str] = []
        warnings: list[str] = []

        roc = scenario.roc_preparation
        pla = scenario.pla_initial
        tp = scenario.third_party.us_japan_support
        env = scenario.environment
        events = scenario.events

        # ROC preparation checks
        if not 0 <= roc.mine_density <= 100:
            errors.append("佈雷密度必須在 0-100 之間")
        if roc.ammo_stockpile_days < 7:
            warnings.append("彈藥儲備不足 7 天，極端不利")
        if roc.fuel_reserve_days < 14:
            warnings.append("燃料儲備不足 14 天，後勤風險極高")

        # Third-party consistency
        if tp.level == "NONE" and tp.enabled_items:
            errors.append("支援等級為 NONE 時不應有啟用項目")
        if tp.level != "NONE" and tp.intervention_day is None:
            errors.append("有支援等級時必須設定介入天數")
        if tp.intervention_day is not None and tp.intervention_day < 1:
            errors.append("介入天數必須 >= 1")

        # Validate enabled items exist in library
        for item_id in tp.enabled_items:
            if item_id not in self._support_items:
                errors.append(f"未知的支援項目: {item_id}")

        # Intelligence consistency
        if roc.intelligence.sources.us_satellite and tp.level == "NONE":
            warnings.append("支援等級為 NONE 但啟用了美軍衛星情報")
        if roc.intelligence.sources.us_awacs and tp.level == "NONE":
            warnings.append("支援等級為 NONE 但啟用了美軍空中預警")

        # Event checks
        if events.typhoon_probability > 0.5:
            warnings.append("颱風機率超過 50%，可能不切實際")

        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    # ── Support Items ──────────────────────────────────────────────────────
    def get_support_items(self) -> dict[str, SupportItem]:
        """Return the full support item library."""
        return self._support_items

    def calculate_support_effects(self, enabled_items: list[str]) -> dict[str, float]:
        """Calculate the cumulative effect of selected support items."""
        cumulative: dict[str, float] = {}
        for item_id in enabled_items:
            item = self._support_items.get(item_id)
            if item is None:
                continue
            for key, value in item.effects.items():
                cumulative[key] = cumulative.get(key, 0.0) + value
        return cumulative

    # ── Bulk Import from YAML ──────────────────────────────────────────────
    def import_yaml_scenarios(self, directory: Optional[str] = None) -> list[str]:
        """Import all YAML scenario files into the database."""
        imported = []
        for filepath in list_scenario_files(directory):
            scenario = load_scenario_from_yaml(filepath)
            try:
                self.repo.create(scenario)
                imported.append(scenario.scenario_id)
            except ValueError:
                pass  # Already exists
        return imported
