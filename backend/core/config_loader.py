"""Configuration loader for YAML scenario files and support item library."""
import os
from pathlib import Path
from typing import Optional

import yaml

from backend.data.models.scenario import Scenario, SupportItem

SCENARIOS_DIR = Path(__file__).resolve().parent.parent / "scenarios"


def load_yaml(filepath: str | Path) -> dict:
    """Load a YAML file and return as dict."""
    with open(filepath, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_scenario_from_yaml(filepath: str | Path) -> Scenario:
    """Load a scenario from a YAML file."""
    data = load_yaml(filepath)
    return Scenario(**data)


def load_support_items_library(
    filepath: Optional[str | Path] = None,
) -> dict[str, SupportItem]:
    """Load the support items library from YAML."""
    if filepath is None:
        filepath = SCENARIOS_DIR / "support_items_library.yaml"
    data = load_yaml(filepath)
    items = {}
    for item_id, item_data in data.get("support_items", {}).items():
        items[item_id] = SupportItem(item_id=item_id, **item_data)
    return items


def list_scenario_files(directory: Optional[str | Path] = None) -> list[Path]:
    """List all YAML scenario files (excluding library files)."""
    if directory is None:
        directory = SCENARIOS_DIR
    directory = Path(directory)
    excludes = {"support_items_library.yaml"}
    return [
        f
        for f in sorted(directory.glob("*.yaml"))
        if f.name not in excludes
    ]
