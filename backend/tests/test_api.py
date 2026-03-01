"""Integration tests for the FastAPI API endpoints."""
import os
import sys
import tempfile
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.main import app
from backend.data.database import init_db
from backend.api.scenarios import _manager, _repo


@pytest.fixture(autouse=True)
def setup_test_db():
    """Use a temp database for API tests."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    # Patch the repo's db_path
    _repo.db_path = path
    yield
    os.unlink(path)


@pytest.fixture
def client():
    return TestClient(app)


SAMPLE_SCENARIO = {
    "scenario_id": "api_test_001",
    "scenario_name": "API測試情境",
    "description": "整合測試用",
    "roc_preparation": {
        "mine_density": 50,
        "mine_type": "MIXED",
        "reserve_mobilized": False,
        "ammo_stockpile_days": 30,
        "fuel_reserve_days": 60,
        "intelligence": {
            "quality": 0.5,
            "sources": {"own_capability": 0.5, "us_satellite": False, "us_awacs": False}
        }
    },
    "pla_initial": {
        "strategy": "AMPHIBIOUS_ASSAULT",
        "campaign_plan": "DIRECT_NORTH",
        "intelligence": {
            "quality": 0.6,
            "sources": {"own_capability": 0.6, "cyber_warfare": False}
        }
    },
    "third_party": {
        "us_japan_support": {
            "level": "NONE",
            "intervention_day": None,
            "enabled_items": []
        }
    },
    "environment": {"weather_initial": "CLEAR", "season": "SPRING"},
    "events": {"random_events_enabled": True, "typhoon_probability": 0.15, "fifth_column_enabled": False},
}


class TestScenariosAPI:
    def test_root(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert r.json()["phase"] == 1

    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200

    def test_create_scenario(self, client):
        r = client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        assert r.status_code == 201
        assert r.json()["scenario_id"] == "api_test_001"

    def test_create_duplicate(self, client):
        client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        r = client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        assert r.status_code == 400

    def test_list_scenarios(self, client):
        client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        r = client.get("/api/scenarios")
        assert r.status_code == 200
        assert len(r.json()) == 1

    def test_get_scenario(self, client):
        client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        r = client.get("/api/scenarios/api_test_001")
        assert r.status_code == 200
        assert r.json()["scenario_name"] == "API測試情境"

    def test_get_not_found(self, client):
        r = client.get("/api/scenarios/nonexistent")
        assert r.status_code == 404

    def test_update_scenario(self, client):
        client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        r = client.put("/api/scenarios/api_test_001", json={"description": "已更新"})
        assert r.status_code == 200
        assert r.json()["description"] == "已更新"

    def test_delete_scenario(self, client):
        client.post("/api/scenarios", json=SAMPLE_SCENARIO)
        r = client.delete("/api/scenarios/api_test_001")
        assert r.status_code == 200
        r2 = client.get("/api/scenarios/api_test_001")
        assert r2.status_code == 404

    def test_get_support_items(self, client):
        r = client.get("/api/support-items")
        assert r.status_code == 200
        items = r.json()
        assert "satellite_intel" in items
        assert len(items) >= 10

    def test_calculate_effects(self, client):
        r = client.post(
            "/api/support-items/calculate-effects",
            json=["satellite_intel", "electronic_warfare"],
        )
        assert r.status_code == 200
        assert "roc_intelligence_quality" in r.json()

    def test_validate_scenario(self, client):
        r = client.post("/api/scenarios/validate", json=SAMPLE_SCENARIO)
        assert r.status_code == 200
        assert r.json()["valid"] is True
