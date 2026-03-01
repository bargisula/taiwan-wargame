"""Phase 2 Tests – Combat Engine, Modifiers, Minefield, Intelligence, Simulation."""
import os
import sys
import random
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.core.combat.unit import Unit, UnitType, Side, Echelon, LandingPhase
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.combat_resolver import CombatResolver
from backend.core.combat.strategies import (
    AttritionCombat, AirToGroundCombat, AirDefenseCombat,
    PrecisionStrike, RocketArtillery, AmphibiousLanding,
)
from backend.core.combat.modifiers.modifier import ModifierChain
from backend.core.combat.modifiers.concrete import (
    WeatherModifier, TerrainModifier, MoraleModifier, SupplyModifier,
)
from backend.core.terrain.minefield import Terrain, MinefieldManager
from backend.core.intelligence.intelligence_system import IntelligenceSystem


@pytest.fixture(autouse=True)
def fixed_seed():
    random.seed(42)


def make_unit(side=Side.ROC, utype=UnitType.GROUND, **kwargs):
    defaults = dict(name="Test", echelon=Echelon.BATTALION, strength=1.0,
                    firepower=0.7, hit_rate=0.5, defense=0.5, morale=0.8, ammo=1.0)
    defaults.update(kwargs)
    return Unit(side=side, unit_type=utype, **defaults)


# ── Unit Tests ─────────────────────────────────────────────────────────────
class TestUnit:
    def test_effective_strength(self):
        u = make_unit(strength=0.8, morale=0.5, ammo=0.6)
        assert u.effective_strength == pytest.approx(0.8 * 0.5 * 0.6, abs=0.01)

    def test_take_damage(self):
        u = make_unit(strength=1.0)
        actual = u.take_damage(0.3)
        assert actual == pytest.approx(0.3, abs=0.01)
        assert u.strength == pytest.approx(0.7, abs=0.01)

    def test_is_destroyed(self):
        u = make_unit(strength=0.04)
        assert u.is_destroyed

    def test_consume_ammo(self):
        u = make_unit(ammo=0.5)
        u.consume_ammo(0.2)
        assert u.ammo == pytest.approx(0.3, abs=0.01)


# ── Strategy Tests ─────────────────────────────────────────────────────────
class TestStrategies:
    def test_attrition_can_handle(self):
        s = AttritionCombat()
        a = make_unit(utype=UnitType.GROUND)
        d = make_unit(utype=UnitType.GROUND, side=Side.PLA)
        assert s.can_handle(a, d)

    def test_attrition_execute(self):
        s = AttritionCombat()
        a = make_unit(utype=UnitType.GROUND)
        d = make_unit(utype=UnitType.GROUND, side=Side.PLA)
        result = s.execute(a, d, {"turn": 1})
        assert isinstance(result, CombatResult)
        assert result.combat_type == "ATTRITION"
        assert result.attacker_damage >= 0
        assert result.defender_damage >= 0

    def test_air_to_ground(self):
        s = AirToGroundCombat()
        a = make_unit(utype=UnitType.AIR)
        d = make_unit(utype=UnitType.GROUND, side=Side.PLA)
        assert s.can_handle(a, d)
        result = s.execute(a, d, {"turn": 1})
        assert result.defender_damage > 0

    def test_air_defense(self):
        s = AirDefenseCombat()
        a = make_unit(utype=UnitType.AIR_DEFENSE)
        d = make_unit(utype=UnitType.AIR, side=Side.PLA)
        assert s.can_handle(a, d)
        result = s.execute(a, d, {"turn": 1})
        assert result.combat_type == "AIR_DEFENSE"

    def test_precision_strike(self):
        s = PrecisionStrike()
        a = make_unit(utype=UnitType.MISSILE, side=Side.PLA)
        d = make_unit(utype=UnitType.AIR_DEFENSE)
        assert s.can_handle(a, d)
        result = s.execute(a, d, {"turn": 1, "target_facility": "RADAR"})
        assert "salvo_size" in result.special_effects

    def test_rocket_artillery(self):
        s = RocketArtillery()
        a = make_unit(utype=UnitType.ROCKET_ARTILLERY, side=Side.PLA)
        d = make_unit(utype=UnitType.GROUND)
        assert s.can_handle(a, d)
        result = s.execute(a, d, {"turn": 1})
        assert result.defender_damage > 0

    def test_amphibious_at_sea(self):
        s = AmphibiousLanding()
        a = make_unit(utype=UnitType.AMPHIBIOUS, side=Side.PLA, landing_phase=LandingPhase.AT_SEA)
        d = make_unit(utype=UnitType.GROUND)
        assert s.can_handle(a, d)
        result = s.execute(a, d, {"turn": 1, "anti_ship_threat": 0.3, "submarine_threat": 0.2})
        assert result.special_effects["phase"] == "AT_SEA"

    def test_amphibious_beach(self):
        s = AmphibiousLanding()
        a = make_unit(utype=UnitType.AMPHIBIOUS, side=Side.PLA, landing_phase=LandingPhase.BEACH_ASSAULT)
        d = make_unit(utype=UnitType.GROUND)
        result = s.execute(a, d, {"turn": 2, "mine_density": 50})
        assert result.special_effects["phase"] == "BEACH_ASSAULT"
        assert result.attacker_damage > 0  # Beach is deadly


# ── Modifier Tests ─────────────────────────────────────────────────────────
class TestModifiers:
    def test_weather_storm_blocks_air(self):
        mod = WeatherModifier()
        air_unit = make_unit(utype=UnitType.AIR)
        result = mod.apply(1.0, {"weather": "STORM", "attacker": air_unit})
        assert result == 0.0

    def test_weather_clear_no_change(self):
        mod = WeatherModifier()
        unit = make_unit()
        result = mod.apply(1.0, {"weather": "CLEAR", "attacker": unit})
        assert result == 1.0

    def test_morale_low_reduces_damage(self):
        mod = MoraleModifier()
        unit = make_unit(morale=0.2)
        result = mod.apply(1.0, {"attacker": unit})
        assert result == 0.5

    def test_supply_empty_zero_damage(self):
        mod = SupplyModifier()
        unit = make_unit(ammo=0.0)
        result = mod.apply(1.0, {"attacker": unit})
        assert result == 0.0

    def test_modifier_chain(self):
        chain = ModifierChain()
        chain.add(MoraleModifier())
        chain.add(SupplyModifier())
        unit = make_unit(morale=0.5, ammo=0.3)
        result = chain.apply_all(1.0, {"attacker": unit})
        assert result == pytest.approx(0.75 * 0.7, abs=0.01)  # low morale × low supply

    def test_modifier_explanation(self):
        chain = ModifierChain()
        chain.add(WeatherModifier())
        chain.add(MoraleModifier())
        unit = make_unit(morale=0.5)
        trail = chain.get_explanation(1.0, {"weather": "CLEAR", "attacker": unit})
        assert len(trail) == 2
        assert trail[0]["modifier_name"] == "天氣"
        assert trail[1]["modifier_name"] == "士氣"


# ── Minefield Tests ────────────────────────────────────────────────────────
class TestMinefield:
    def test_deploy_mines(self):
        mgr = MinefieldManager()
        t = Terrain(location="NORTH_BEACH", terrain_type="BEACH")
        mgr.deploy_mines(t, 60, "MIXED")
        assert t.has_minefield
        assert t.mine_density == 60

    def test_trigger_probability(self):
        mgr = MinefieldManager()
        t = Terrain(location="NORTH_BEACH", terrain_type="BEACH", has_minefield=True, mine_density=80)
        unit = make_unit(utype=UnitType.ARMORED, side=Side.PLA)
        # Run many checks to verify probabilistic trigger
        triggers = sum(1 for _ in range(1000) if mgr.check_trigger(t, unit))
        assert triggers > 50  # should trigger frequently at density 80

    def test_clear_mines(self):
        mgr = MinefieldManager()
        t = Terrain(location="TEST", has_minefield=True, mine_density=30)
        eng = make_unit(utype=UnitType.ENGINEER)
        result = mgr.clear_mines(t, eng, turns=3)
        assert result["remaining"] < 30

    def test_no_trigger_without_minefield(self):
        mgr = MinefieldManager()
        t = Terrain(location="SAFE")
        unit = make_unit()
        assert not mgr.check_trigger(t, unit)


# ── Intelligence Tests ─────────────────────────────────────────────────────
class TestIntelligence:
    def test_detect_feint_high_quality(self):
        intel = IntelligenceSystem(roc_quality=0.95, pla_quality=0.5)
        plan = {"main_attack": "NORTH", "feint_direction": "SOUTH"}
        results = [intel.detect_feint(plan) for _ in range(100)]
        success_count = sum(1 for r in results if r["success"])
        assert success_count > 80  # high quality should mostly succeed

    def test_intel_bonus(self):
        intel = IntelligenceSystem(roc_quality=0.8, pla_quality=0.5)
        boosted = intel.apply_intel_bonus(0.5, "ROC")
        assert boosted > 0.5

    def test_cyber_disruption(self):
        intel = IntelligenceSystem(roc_quality=0.5, pla_quality=0.9)
        results = [intel.cyber_disruption() for _ in range(100)]
        disrupted = sum(1 for r in results if r["disrupted"])
        assert disrupted > 20  # high PLA quality → frequent disruption


# ── Combat Resolver Integration ────────────────────────────────────────────
class TestCombatResolver:
    def test_resolve_ground_combat(self):
        resolver = CombatResolver()
        a = make_unit(utype=UnitType.GROUND, side=Side.PLA)
        d = make_unit(utype=UnitType.GROUND)
        result = resolver.resolve(a, d, {"turn": 1, "weather": "CLEAR"})
        assert result.combat_type == "ATTRITION"
        assert len(result.modifier_explanations) > 0

    def test_resolve_no_strategy(self):
        resolver = CombatResolver()
        a = make_unit(utype=UnitType.NAVAL, side=Side.PLA)
        d = make_unit(utype=UnitType.NAVAL)
        result = resolver.resolve(a, d, {"turn": 1})
        assert result.combat_type == "NONE"

    def test_combat_log_recorded(self):
        resolver = CombatResolver()
        a = make_unit(utype=UnitType.GROUND, side=Side.PLA)
        d = make_unit(utype=UnitType.GROUND)
        resolver.resolve(a, d, {"turn": 1, "weather": "CLEAR"})
        assert len(resolver.combat_log) == 1


# ── Simulation Engine Integration ──────────────────────────────────────────
class TestSimulationEngine:
    @pytest.fixture
    def scenario(self):
        from backend.data.models.scenario import Scenario
        return Scenario(
            scenario_id="test_sim",
            scenario_name="Test Simulation",
            roc_preparation={"mine_density": 50, "ammo_stockpile_days": 30, "fuel_reserve_days": 60},
            pla_initial={"strategy": "AMPHIBIOUS_ASSAULT", "campaign_plan": "DIRECT_NORTH"},
            third_party={"us_japan_support": {"level": "NONE", "enabled_items": []}},
            environment={"weather_initial": "CLEAR", "season": "SPRING"},
            events={"random_events_enabled": False, "typhoon_probability": 0.0},
        )

    def test_simulation_runs(self, scenario, tmp_db):
        from backend.core.simulation_engine import SimulationEngine
        engine = SimulationEngine(scenario, seed=42)
        result = engine.run()
        assert result["outcome"] in ("ROC_WIN", "PLA_WIN", "STALEMATE")
        assert result["survival_days"] >= 1
        assert result["combat_engagements"] > 0
        assert len(result["events"]) > 0

    def test_simulation_deterministic(self, scenario, tmp_db):
        from backend.core.simulation_engine import SimulationEngine
        r1 = SimulationEngine(scenario, seed=123).run()
        r2 = SimulationEngine(scenario, seed=123).run()
        assert r1["outcome"] == r2["outcome"]
        assert r1["survival_days"] == r2["survival_days"]

    @pytest.fixture
    def tmp_db(self):
        from backend.data.database import init_db
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        init_db(path)
        yield path
        os.unlink(path)
