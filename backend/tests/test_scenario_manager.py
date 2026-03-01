"""Tests for ScenarioManager and ScenarioRepository."""
import os
import sys
import tempfile
import pytest

# Ensure backend is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.data.database import init_db
from backend.data.models.scenario import (
    Scenario, ScenarioCreate, ScenarioUpdate,
    ROCPreparation, PLAInitial, ThirdParty, USJapanSupport,
    Environment, Events, Intelligence, IntelligenceSources,
)
from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.core.scenario_manager import ScenarioManager


@pytest.fixture
def tmp_db():
    """Create a temporary database for testing."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    yield path
    os.unlink(path)


@pytest.fixture
def repo(tmp_db):
    return ScenarioRepository(tmp_db)


@pytest.fixture
def manager(repo):
    return ScenarioManager(repo)


@pytest.fixture
def sample_create():
    return ScenarioCreate(
        scenario_id="test_001",
        scenario_name="測試情境",
        description="單元測試用",
        roc_preparation=ROCPreparation(mine_density=50, ammo_stockpile_days=30),
        pla_initial=PLAInitial(),
        third_party=ThirdParty(),
        environment=Environment(),
        events=Events(),
    )


# ── Repository Tests ───────────────────────────────────────────────────────

class TestScenarioRepository:
    def test_create_and_get(self, repo, sample_create):
        scenario = Scenario(**sample_create.model_dump())
        sid = repo.create(scenario)
        assert sid == "test_001"
        loaded = repo.get_by_id("test_001")
        assert loaded is not None
        assert loaded.scenario_name == "測試情境"
        assert loaded.roc_preparation.mine_density == 50

    def test_create_duplicate_raises(self, repo, sample_create):
        scenario = Scenario(**sample_create.model_dump())
        repo.create(scenario)
        with pytest.raises(ValueError, match="already exists"):
            repo.create(scenario)

    def test_list_all(self, repo):
        for i in range(3):
            s = Scenario(scenario_id=f"s{i}", scenario_name=f"情境{i}")
            repo.create(s)
        result = repo.list_all()
        assert len(result) == 3

    def test_update(self, repo, sample_create):
        scenario = Scenario(**sample_create.model_dump())
        repo.create(scenario)
        scenario_updated = scenario.model_copy(update={"description": "已更新"})
        assert repo.update(scenario_updated)
        loaded = repo.get_by_id("test_001")
        assert loaded.description == "已更新"

    def test_delete(self, repo, sample_create):
        scenario = Scenario(**sample_create.model_dump())
        repo.create(scenario)
        assert repo.delete("test_001")
        assert repo.get_by_id("test_001") is None

    def test_get_nonexistent(self, repo):
        assert repo.get_by_id("nope") is None

    def test_delete_nonexistent(self, repo):
        assert not repo.delete("nope")


# ── ScenarioManager Tests ─────────────────────────────────────────────────

class TestScenarioManager:
    def test_create_valid_scenario(self, manager, sample_create):
        result = manager.create_scenario(sample_create)
        assert result.scenario_id == "test_001"

    def test_create_invalid_scenario(self, manager):
        data = ScenarioCreate(
            scenario_id="bad",
            scenario_name="Bad",
            third_party=ThirdParty(
                us_japan_support=USJapanSupport(
                    level="NONE",
                    enabled_items=["satellite_intel"],
                )
            ),
        )
        with pytest.raises(ValueError, match="Validation failed"):
            manager.create_scenario(data)

    def test_validate_mine_density_warning(self, manager):
        scenario = Scenario(
            scenario_id="v1",
            scenario_name="驗證測試",
            roc_preparation=ROCPreparation(ammo_stockpile_days=3),
        )
        result = manager.validate(scenario)
        assert result.valid  # warnings don't block
        assert any("彈藥" in w for w in result.warnings)

    def test_validate_support_level_none_with_items(self, manager):
        scenario = Scenario(
            scenario_id="v2",
            scenario_name="驗證測試2",
            third_party=ThirdParty(
                us_japan_support=USJapanSupport(
                    level="NONE",
                    enabled_items=["satellite_intel"],
                )
            ),
        )
        result = manager.validate(scenario)
        assert not result.valid
        assert any("NONE" in e for e in result.errors)

    def test_validate_support_level_without_day(self, manager):
        scenario = Scenario(
            scenario_id="v3",
            scenario_name="驗證測試3",
            third_party=ThirdParty(
                us_japan_support=USJapanSupport(level="MEDIUM")
            ),
        )
        result = manager.validate(scenario)
        assert not result.valid
        assert any("介入天數" in e for e in result.errors)

    def test_calculate_support_effects(self, manager):
        effects = manager.calculate_support_effects(["satellite_intel", "electronic_warfare"])
        assert "roc_intelligence_quality" in effects
        assert "pla_radar_efficiency" in effects
        assert effects["roc_intelligence_quality"] == pytest.approx(0.15)
        assert effects["pla_radar_efficiency"] == pytest.approx(-0.30)

    def test_get_support_items(self, manager):
        items = manager.get_support_items()
        assert len(items) >= 10
        assert "satellite_intel" in items

    def test_update_scenario(self, manager, sample_create):
        manager.create_scenario(sample_create)
        update = ScenarioUpdate(description="更新後的描述")
        result = manager.update_scenario("test_001", update)
        assert result.description == "更新後的描述"

    def test_update_nonexistent(self, manager):
        update = ScenarioUpdate(description="nope")
        assert manager.update_scenario("nope", update) is None

    def test_list_scenarios(self, manager, sample_create):
        manager.create_scenario(sample_create)
        scenarios = manager.list_scenarios()
        assert len(scenarios) == 1

    def test_delete_scenario(self, manager, sample_create):
        manager.create_scenario(sample_create)
        assert manager.delete_scenario("test_001")
        assert manager.get_scenario("test_001") is None
