"""Simulation Engine v3.0 – behavior_config, naval_phase, all params from YAML."""
from __future__ import annotations
import random
from typing import Optional

import yaml
from pathlib import Path

from backend.data.models.scenario import Scenario
from backend.core.combat.unit import Unit, UnitType, Side, Echelon, LandingPhase
from backend.core.combat.combat_resolver import CombatResolver
from backend.core.combat.combat_result import CombatResult
from backend.core.combat.target_selector import select_target
from backend.core.terrain.minefield import Terrain, MinefieldManager
from backend.core.intelligence.intelligence_system import IntelligenceSystem
from backend.core.combat.modifiers.concrete import USSupportModifier

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def _load_yaml(filename: str) -> dict:
    path = CONFIG_DIR / filename
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


class SimulationEngine:
    """Runs a complete simulation from scenario to outcome.

    All numerical parameters loaded from YAML configs:
    - combat_config.yaml:   combat params, strategy coefficients, matchup matrix, weather
    - behavior_config.yaml: target selection weights, retreat thresholds, command styles
    - oob_config.yaml:      unit definitions (order of battle)
    - terrain_config.yaml:  terrain definitions
    - victory_config.yaml:  victory condition thresholds
    """

    def __init__(self, scenario: Scenario, seed: Optional[int] = None):
        self.scenario = scenario
        self.seed = seed or random.randint(0, 2**32)
        random.seed(self.seed)

        # Load all configs
        self.config = _load_yaml("combat_config.yaml")
        self.oob_config = _load_yaml("oob_config.yaml")
        self.terrain_config = _load_yaml("terrain_config.yaml")
        self.victory_config = _load_yaml("victory_config.yaml")
        self.behavior_config = _load_yaml("behavior_config.yaml")

        sim_cfg = self.config.get("simulation", {})
        self.max_turns = sim_cfg.get("max_turns", 60)
        self.turns_per_day = sim_cfg.get("turns_per_day", 2)

        self.ammo_rates = self.config.get("ammo_consumption", {})
        self.passive_drain = self.config.get("passive_ammo_drain", 0.002)
        self.missile_cfg = self.config.get("missile", {})
        self.air_cfg = self.config.get("air", {})
        self.airborne_cfg = self.config.get("airborne", {})
        self.amphi_cfg = self.config.get("amphibious", {})
        self.strategy_params = self.config.get("strategy_params", {})
        self.matchup_matrix = self.config.get("matchup_matrix", {})
        self.weather_modifiers = self.config.get("weather_modifiers", {})
        self.weapon_consumption = self.config.get("weapon_consumption", {})
        self.weapon_stocks_default = self.config.get("weapon_stocks_default", {})

        self.turn = 0
        self.day = 0
        self.current_weather = "CLEAR"

        # Subsystems
        self.resolver = CombatResolver()
        self.minefield_mgr = MinefieldManager()
        self.intel = IntelligenceSystem(
            roc_quality=scenario.roc_preparation.intelligence.quality,
            pla_quality=scenario.pla_initial.intelligence.quality,
        )
        self._apply_support_effects()

        # State
        self.roc_units: list[Unit] = []
        self.pla_units: list[Unit] = []
        self.terrains: dict[str, Terrain] = {}
        self.combat_log: list[dict] = []
        self.events: list[dict] = []
        self.units_in_combat_this_turn: set[str] = set()
        self.transport_queue: list[Unit] = []

        self._init_terrain()
        self._init_forces()

    # ── Init helpers ───────────────────────────────────────────────────────

    def _apply_support_effects(self):
        from backend.core.scenario_manager import ScenarioManager
        from backend.data.repositories.scenario_repository import ScenarioRepository
        from backend.data import DEFAULT_DB_PATH
        repo = ScenarioRepository(DEFAULT_DB_PATH)
        mgr = ScenarioManager(repo)
        effects = mgr.calculate_support_effects(
            self.scenario.third_party.us_japan_support.enabled_items
        )
        for mod in self.resolver.modifier_chain.modifiers:
            if isinstance(mod, USSupportModifier):
                mod.set_effects(effects)

    def _init_terrain(self):
        regions = self.terrain_config.get("regions", {})
        for region_name, rcfg in regions.items():
            self.terrains[region_name] = Terrain(
                location=region_name,
                terrain_type=rcfg.get("terrain_type", "PLAIN"),
            )
            if rcfg.get("beach_landing_zones", False):
                beach_key = f"{region_name}_BEACH"
                self.terrains[beach_key] = Terrain(
                    location=beach_key,
                    terrain_type="BEACH",
                )

        mine_density = self.scenario.roc_preparation.mine_density
        mine_type = self.scenario.roc_preparation.mine_type.value
        if mine_density > 0:
            for region_name, rcfg in regions.items():
                if rcfg.get("beach_landing_zones", False):
                    beach_key = f"{region_name}_BEACH"
                    if beach_key in self.terrains:
                        self.minefield_mgr.deploy_mines(
                            self.terrains[beach_key], mine_density, mine_type
                        )

    def _init_forces(self):
        # ROC
        for cfg in self.oob_config.get("roc_forces", []):
            u = Unit(
                name=cfg["name"],
                side=Side.ROC,
                unit_type=UnitType(cfg["unit_type"]),
                echelon=Echelon(cfg["echelon"]),
                region=cfg.get("region", "NORTH"),
                strength=cfg.get("strength", 0.8),
                firepower=cfg.get("firepower", 0.5),
                defense=cfg.get("defense", 0.5),
                hit_rate=self.intel.apply_intel_bonus(0.5, "ROC"),
                morale=0.9 if self.scenario.roc_preparation.reserve_mobilized else 0.75,
                ammo=min(1.0, self.scenario.roc_preparation.ammo_stockpile_days / 60),
                latitude=cfg.get("latitude", 0),
                longitude=cfg.get("longitude", 0),
            )
            # Initialize weapon stocks from config
            stocks = self.weapon_stocks_default.get(cfg["unit_type"], {})
            u.weapon_stocks = {k: v for k, v in stocks.items()}
            self.roc_units.append(u)

        # PLA
        for cfg in self.oob_config.get("pla_forces", []):
            phase_str = cfg.get("landing_phase", "NONE")
            u = Unit(
                name=cfg["name"],
                side=Side.PLA,
                unit_type=UnitType(cfg["unit_type"]),
                echelon=Echelon(cfg["echelon"]),
                region=cfg.get("region", "NORTH"),
                strength=cfg.get("strength", 0.9),
                firepower=cfg.get("firepower", 0.7),
                defense=cfg.get("defense", 0.5),
                hit_rate=self.intel.apply_intel_bonus(0.5, "PLA"),
                morale=0.9,
                ammo=1.0,
                latitude=cfg.get("latitude", 0),
                longitude=cfg.get("longitude", 0),
                landing_phase=LandingPhase(phase_str),
            )
            stocks = self.weapon_stocks_default.get(cfg["unit_type"], {})
            u.weapon_stocks = {k: v for k, v in stocks.items()}
            if cfg.get("requires_transport", False):
                self.transport_queue.append(u)
            self.pla_units.append(u)

    # ── Helpers ────────────────────────────────────────────────────────────

    def _consume_ammo(self, unit: Unit):
        rate = self.ammo_rates.get(unit.unit_type.value, 0.03)
        unit.consume_ammo(rate)
        self.units_in_combat_this_turn.add(unit.unit_id)

    def _is_on_island(self, unit: Unit) -> bool:
        if unit.side == Side.ROC:
            return True
        oob = self.oob_config.get("pla_forces", [])
        for cfg in oob:
            if cfg["name"] == unit.name and cfg.get("is_mainland", False):
                return False
        return unit.landing_phase in (LandingPhase.NONE, LandingPhase.ESTABLISHED, LandingPhase.CONSOLIDATING)

    def _get_pla_unit_config(self, unit: Unit) -> dict:
        for cfg in self.oob_config.get("pla_forces", []):
            if cfg["name"] == unit.name:
                return cfg
        return {}

    def _select_target(self, attacker: Unit, candidates: list[Unit]) -> Optional[Unit]:
        """Use behavior_config for weighted target selection."""
        return select_target(
            attacker, candidates,
            self.behavior_config, self.matchup_matrix,
        )

    def _build_context(self, base_context: dict) -> dict:
        """Build full context with strategy_params, matchup_matrix, weather_mods, weapon_consumption."""
        weather_key = self.current_weather.upper()
        weather_mods = self.weather_modifiers.get(weather_key,
                       self.weather_modifiers.get("CLEAR", {}))
        return {
            **base_context,
            "strategy_params": self.strategy_params,
            "matchup_matrix": self.matchup_matrix,
            "weather_mods": weather_mods,
            "weapon_consumption": self.weapon_consumption,
        }

    # ── Main Loop ──────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.events.append({
            "turn": 0, "type": "INIT",
            "message": f"模擬開始: {self.scenario.scenario_name} (seed={self.seed})"
        })

        while self.turn < self.max_turns:
            self.turn += 1
            self.day = (self.turn - 1) // self.turns_per_day + 1
            self.units_in_combat_this_turn.clear()

            self._execute_turn()

            outcome = self._check_outcome()
            if outcome:
                self.events.append({
                    "turn": self.turn, "type": "END",
                    "message": f"戰爭結束: {outcome['outcome']} - {outcome['reason']}"
                })
                return self._build_result(outcome)

        return self._build_result({
            "outcome": "STALEMATE",
            "reason": f"達到最大回合數 ({self.max_turns})"
        })

    def _execute_turn(self):
        self.current_weather = self._resolve_weather()

        us_support = self.scenario.third_party.us_japan_support
        us_active = (
            us_support.level.value != "NONE"
            and us_support.intervention_day is not None
            and self.day >= us_support.intervention_day
        )
        if us_active and self.day == us_support.intervention_day and self.turn % self.turns_per_day == 1:
            self.events.append({
                "turn": self.turn, "type": "INTERVENTION",
                "message": f"美日介入! 等級: {us_support.level.value}"
            })

        base_context = {
            "turn": self.turn, "day": self.day,
            "weather": self.current_weather, "combat_config": self.config,
            "us_active": us_active,
        }
        context = self._build_context(base_context)

        # Phase execution order
        self._execute_missile_phase(context)      # 1. PLA 飛彈打擊
        self._execute_naval_phase(context)         # 2. ROC 海軍攔截渡海船團 [NEW]
        self._execute_airborne_phase(context)      # 3. PLA 空降
        self._execute_air_phase(context)           # 4. 空戰
        self._execute_transport_phase(context)     # 5. PLA 海運
        self._execute_amphibious_phase(context)    # 6. 兩棲登陸
        self._execute_ground_phase(context)        # 7. 地面戰
        self._execute_mine_checks(context)         # 8. 地雷
        self._advance_transported_units()          # 9. 登陸階段推進
        self._end_of_turn_upkeep()                 # 10. 回合結算

    # ── Phase implementations ──────────────────────────────────────────────

    def _execute_missile_phase(self, context: dict):
        ammo_cost = self.missile_cfg.get("ammo_per_strike", 0.20)

        for pla_unit in self.pla_units:
            if pla_unit.unit_type != UnitType.MISSILE or not pla_unit.is_combat_effective:
                continue
            if pla_unit.ammo < ammo_cost:
                continue

            targets = [u for u in self.roc_units
                       if u.unit_type == UnitType.AIR_DEFENSE and u.is_active]
            if not targets:
                targets = [u for u in self.roc_units if u.is_active]
            if not targets:
                continue

            target = self._select_target(pla_unit, targets) or random.choice(targets)
            ctx = {**context, "target_facility": "RADAR", "missile_intercept_rate": 0.35}
            result = self.resolver.resolve(pla_unit, target, ctx)
            self.combat_log.append(result.to_dict())
            pla_unit.consume_ammo(ammo_cost)
            self.units_in_combat_this_turn.add(pla_unit.unit_id)

    def _execute_naval_phase(self, context: dict):
        """ROC 海軍攔截 PLA 渡海船團。[NEW in v3.0]

        NAVAL: 反艦飛彈攻擊 AT_SEA + BEACH_ASSAULT
        SUBMARINE: 魚雷攻擊 AT_SEA
        NAVAL_MINELAYER: 提升灘頭 mine_density（間接效果）
        """
        weather_mods = context.get("weather_mods", {})
        naval_eff = weather_mods.get("naval_effectiveness", 1.0)

        # Skip if typhoon
        if naval_eff <= 0.2:
            return

        # PLA targets at sea or on beach
        pla_sea_targets = [u for u in self.pla_units
                          if u.is_active
                          and u.landing_phase in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT)]
        if not pla_sea_targets:
            return

        # ROC naval units attack
        for roc_naval in self.roc_units:
            if roc_naval.unit_type not in (UnitType.NAVAL, UnitType.SUBMARINE):
                continue
            if not roc_naval.is_combat_effective:
                continue
            if roc_naval.primary_weapon_depleted:
                continue

            # Filter valid targets for this unit type
            if roc_naval.unit_type == UnitType.SUBMARINE:
                valid = [u for u in pla_sea_targets if u.landing_phase == LandingPhase.AT_SEA]
            else:
                valid = pla_sea_targets

            if not valid:
                continue

            target = self._select_target(roc_naval, valid) or random.choice(valid)
            result = self.resolver.resolve(roc_naval, target, context)
            self.combat_log.append(result.to_dict())
            self.units_in_combat_this_turn.add(roc_naval.unit_id)

        # NAVAL_MINELAYER: enhance mine density on beaches each turn
        for roc_ml in self.roc_units:
            if roc_ml.unit_type != UnitType.NAVAL_MINELAYER or not roc_ml.is_combat_effective:
                continue
            if roc_ml.primary_weapon_depleted:
                continue
            # Deploy additional mines
            roc_ml.deplete_weapon("mines", 0.05)
            roc_ml.sync_ammo_from_stocks()
            for key, terrain in self.terrains.items():
                if terrain.terrain_type == "BEACH":
                    terrain.mine_density = min(100, terrain.mine_density + 2)

    def _execute_airborne_phase(self, context: dict):
        drop_rate = self.airborne_cfg.get("drop_success_rate", 0.70)
        scatter_dmg = self.airborne_cfg.get("drop_scatter_damage", 0.10)
        ad_bonus = self.airborne_cfg.get("ad_interception_bonus", 0.20)

        weather_mods = context.get("weather_mods", {})
        air_sortie = weather_mods.get("air_sortie_mult", 1.0)

        for pla_unit in self.pla_units:
            cfg = self._get_pla_unit_config(pla_unit)
            if not cfg.get("is_airborne", False):
                continue
            if pla_unit.landing_phase != LandingPhase.AT_SEA:
                continue
            if not pla_unit.is_active:
                continue

            # Weather affects airborne ops
            if air_sortie < 0.3:
                continue  # Too bad to drop

            ad_count = sum(1 for u in self.roc_units
                          if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective)
            effective_rate = max(0.1, drop_rate - ad_count * ad_bonus)

            if random.random() < effective_rate:
                pla_unit.take_damage(scatter_dmg * random.uniform(0.5, 1.5))
                pla_unit.landing_phase = LandingPhase.ESTABLISHED
                self.events.append({
                    "turn": self.turn, "type": "AIRBORNE",
                    "message": f"{pla_unit.name} 空降成功! (成功率 {effective_rate:.0%})"
                })
            else:
                pla_unit.take_damage(0.3 + random.uniform(0, 0.2))
                pla_unit.landing_phase = LandingPhase.ESTABLISHED
                self.events.append({
                    "turn": self.turn, "type": "AIRBORNE",
                    "message": f"{pla_unit.name} 空降遭攔截! 重大損失 (成功率 {effective_rate:.0%})"
                })

    def _execute_air_phase(self, context: dict):
        sortie_rate = self.air_cfg.get("sortie_rate", 0.6)
        weather_mods = context.get("weather_mods", {})
        air_sortie_mult = weather_mods.get("air_sortie_mult", 1.0)

        # ROC air defense vs PLA air
        for roc_ad in [u for u in self.roc_units
                       if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective]:
            pla_air = [u for u in self.pla_units
                       if u.unit_type == UnitType.AIR and u.is_combat_effective]
            if pla_air:
                target = self._select_target(roc_ad, pla_air) or random.choice(pla_air)
                result = self.resolver.resolve(roc_ad, target, context)
                self.combat_log.append(result.to_dict())
                self._consume_ammo(roc_ad)

        # PLA air-to-ground strikes
        for pla_air in [u for u in self.pla_units
                        if u.unit_type == UnitType.AIR and u.is_combat_effective]:
            if random.random() > sortie_rate * air_sortie_mult:
                continue
            roc_ground = [u for u in self.roc_units
                          if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY,
                                             UnitType.NAVAL, UnitType.AIR_DEFENSE)
                          and u.is_combat_effective]
            if not roc_ground:
                continue
            target = self._select_target(pla_air, roc_ground) or random.choice(roc_ground)
            ad_suppression = sum(1 for u in self.roc_units
                                if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective) * 0.15
            ctx = {**context, "air_defense_suppression": min(0.8, ad_suppression)}
            result = self.resolver.resolve(pla_air, target, ctx)
            self.combat_log.append(result.to_dict())
            self._consume_ammo(pla_air)

    def _execute_transport_phase(self, context: dict):
        capacity = self.amphi_cfg.get("transport_capacity_per_turn", 2)
        transported = 0

        amph_progress = any(
            u.landing_phase in (LandingPhase.CONSOLIDATING, LandingPhase.ESTABLISHED)
            for u in self.pla_units if u.unit_type == UnitType.AMPHIBIOUS
        )
        if not amph_progress:
            return

        for pla_unit in self.transport_queue[:]:
            if transported >= capacity:
                break
            if not pla_unit.is_active or pla_unit.landing_phase != LandingPhase.AT_SEA:
                continue

            pla_unit.landing_phase = LandingPhase.BEACH_ASSAULT
            transported += 1
            self.transport_queue.remove(pla_unit)
            self.events.append({
                "turn": self.turn, "type": "TRANSPORT",
                "message": f"{pla_unit.name} 開始登島搶灘"
            })

    def _execute_amphibious_phase(self, context: dict):
        for pla_amph in [u for u in self.pla_units
                         if u.unit_type == UnitType.AMPHIBIOUS and u.is_combat_effective]:
            if pla_amph.landing_phase == LandingPhase.NONE:
                continue

            defenders = [u for u in self.roc_units
                         if u.region == pla_amph.region and u.is_combat_effective]
            defender = defenders[0] if defenders else None
            if not defender:
                active_roc = [u for u in self.roc_units if u.is_active]
                defender = self._select_target(pla_amph, active_roc) if active_roc else None
            if not defender:
                continue

            beach_terrain = self.terrains.get(f"{pla_amph.region}_BEACH")
            ctx = {
                **context,
                "mine_density": beach_terrain.mine_density if beach_terrain else 0,
                "consolidation_turns": pla_amph.turns_in_combat,
            }
            result = self.resolver.resolve(pla_amph, defender, ctx)
            self.combat_log.append(result.to_dict())
            self._consume_ammo(pla_amph)
            self._consume_ammo(defender)

            effects = result.special_effects or {}
            if effects.get("phase_advance"):
                next_phase = effects.get("next_phase", "")
                if next_phase and hasattr(LandingPhase, next_phase):
                    pla_amph.landing_phase = LandingPhase(next_phase)
                    self.events.append({
                        "turn": self.turn, "type": "PHASE_CHANGE",
                        "message": f"{pla_amph.name} 進入 {next_phase} 階段"
                    })

    def _execute_ground_phase(self, context: dict):
        """Ground combat. AMPHIBIOUS (ESTABLISHED) now participates."""
        roc_ground = [u for u in self.roc_units
                      if u.unit_type in (UnitType.GROUND, UnitType.ARMORED) and u.is_combat_effective]

        # FIX: Include AMPHIBIOUS in ground combat after ESTABLISHED
        pla_ground = [u for u in self.pla_units
                      if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS)
                      and u.is_combat_effective
                      and self._is_on_island(u)]

        for pla_unit in pla_ground:
            matched = [u for u in roc_ground if u.region == pla_unit.region]
            if not matched:
                # Try nearby regions
                matched = [u for u in roc_ground if u.is_combat_effective]
            if not matched:
                continue
            defender = self._select_target(pla_unit, matched) or random.choice(matched)
            terrain = self.terrains.get(pla_unit.region)
            t_cfg = self.terrain_config.get("regions", {}).get(pla_unit.region, {})
            ctx = {
                **context,
                "terrain_type": terrain.terrain_type if terrain else "PLAIN",
                "terrain_defense": t_cfg.get("defense_multiplier", 1.0),
            }
            result = self.resolver.resolve(pla_unit, defender, ctx)
            self.combat_log.append(result.to_dict())
            self._consume_ammo(pla_unit)
            self._consume_ammo(defender)

        # ROC artillery bombardment
        for roc_arty in [u for u in self.roc_units
                         if u.unit_type == UnitType.ARTILLERY and u.is_combat_effective]:
            pla_targets = [u for u in self.pla_units
                           if u.is_combat_effective and self._is_on_island(u)
                           and u.unit_type != UnitType.MISSILE]
            if pla_targets:
                target = self._select_target(roc_arty, pla_targets) or random.choice(pla_targets)
                result = self.resolver.resolve(roc_arty, target, context)
                self.combat_log.append(result.to_dict())
                self._consume_ammo(roc_arty)

    def _execute_mine_checks(self, context: dict):
        for pla_unit in self.pla_units:
            if not pla_unit.is_active:
                continue
            if pla_unit.landing_phase != LandingPhase.BEACH_ASSAULT:
                continue
            beach_key = f"{pla_unit.region}_BEACH"
            terrain = self.terrains.get(beach_key)
            if terrain and self.minefield_mgr.check_trigger(terrain, pla_unit):
                mine_result = self.minefield_mgr.trigger_mine(terrain, pla_unit)
                pla_unit.take_damage(mine_result["damage"])
                self.events.append({
                    "turn": self.turn, "type": "MINE",
                    "message": f"{pla_unit.name} 觸雷! 損傷 {mine_result['damage']:.1%}"
                })

    def _advance_transported_units(self):
        consol_turns = self.strategy_params.get("amphibious", {}).get(
            "consolidation_turns_needed",
            self.amphi_cfg.get("consolidation_turns_needed", 3)
        )
        for pla_unit in self.pla_units:
            if not pla_unit.is_active:
                continue
            cfg = self._get_pla_unit_config(pla_unit)
            if not cfg.get("requires_transport", False) and not cfg.get("is_airborne", False):
                continue
            if pla_unit.landing_phase == LandingPhase.BEACH_ASSAULT:
                pla_unit.turns_in_combat += 1
                if pla_unit.turns_in_combat >= 2:
                    pla_unit.landing_phase = LandingPhase.CONSOLIDATING
                    pla_unit.turns_in_combat = 0
            elif pla_unit.landing_phase == LandingPhase.CONSOLIDATING:
                pla_unit.turns_in_combat += 1
                if pla_unit.turns_in_combat >= consol_turns:
                    pla_unit.landing_phase = LandingPhase.ESTABLISHED
                    pla_unit.turns_in_combat = 0
                    self.events.append({
                        "turn": self.turn, "type": "PHASE_CHANGE",
                        "message": f"{pla_unit.name} 灘頭鞏固完成，進入 ESTABLISHED"
                    })

    def _end_of_turn_upkeep(self):
        for u in self.roc_units + self.pla_units:
            if not u.is_active or u.is_destroyed:
                continue
            if u.unit_id not in self.units_in_combat_this_turn:
                u.ammo = max(0, u.ammo - self.passive_drain)
                u.recover_morale()
            if u.is_destroyed and u.is_active:
                u.is_active = False
                self.events.append({
                    "turn": self.turn, "type": "DESTROYED",
                    "message": f"{u.name} ({u.side.value}) 被殲滅"
                })

    # ── Weather ────────────────────────────────────────────────────────────

    def _resolve_weather(self) -> str:
        weather = self.scenario.environment.weather_initial.value
        if self.turn > 1 and random.random() < 0.1:
            weather = random.choice(["CLEAR", "CLOUDY", "RAIN", "CLEAR", "CLEAR"])
        if (self.scenario.events.typhoon_probability > 0
                and random.random() < self.scenario.events.typhoon_probability * 0.05):
            weather = "TYPHOON"
            self.events.append({
                "turn": self.turn, "type": "WEATHER",
                "message": "颱風來襲! 所有空中與海上作業暫停"
            })
        return weather

    # ── Victory check ──────────────────────────────────────────────────────

    def _check_outcome(self) -> Optional[dict]:
        conditions = self.victory_config.get("conditions", {})

        roc_alive = [u for u in self.roc_units if u.is_active and not u.is_destroyed]
        pla_alive = [u for u in self.pla_units if u.is_active and not u.is_destroyed]

        roc_total_str = sum(u.effective_strength for u in roc_alive)
        pla_total_str = sum(u.effective_strength for u in pla_alive)

        ann = conditions.get("annihilation", {})
        if ann.get("enabled", True):
            threshold = ann.get("threshold", 0.10)
            if pla_total_str < threshold:
                return {"outcome": "ROC_WIN", "reason": "PLA 兵力殲滅"}
            if roc_total_str < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 兵力殲滅"}

        mc = conditions.get("morale_collapse", {})
        if mc.get("enabled", True) and roc_alive:
            threshold = mc.get("threshold", 0.15)
            avg_morale = sum(u.morale for u in roc_alive) / len(roc_alive)
            if avg_morale < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 士氣崩潰"}

        sc = conditions.get("supply_collapse", {})
        if sc.get("enabled", True) and roc_alive:
            threshold = sc.get("threshold", 0.05)
            avg_ammo = sum(u.ammo for u in roc_alive) / len(roc_alive)
            if avg_ammo < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 補給崩潰"}

        te = conditions.get("time_exhaustion", {})
        if te.get("enabled", True):
            max_days = te.get("max_days", 30)
            ratio = te.get("roc_advantage_ratio", 0.5)
            if self.day >= max_days and roc_total_str > pla_total_str * ratio:
                return {"outcome": "ROC_WIN", "reason": f"成功防禦 {self.day} 天"}

        return None

    # ── Build result ───────────────────────────────────────────────────────

    def _build_result(self, outcome: dict) -> dict:
        roc_alive = [u for u in self.roc_units if u.is_active]
        pla_alive = [u for u in self.pla_units if u.is_active]

        return {
            "scenario_id": self.scenario.scenario_id,
            "random_seed": self.seed,
            "outcome": outcome["outcome"],
            "end_reason": outcome["reason"],
            "survival_days": self.day,
            "total_turns": self.turn,
            "roc_units_remaining": len(roc_alive),
            "pla_units_remaining": len(pla_alive),
            "roc_total_strength": round(sum(u.strength for u in roc_alive), 3),
            "pla_total_strength": round(sum(u.strength for u in pla_alive), 3),
            "combat_engagements": len(self.combat_log),
            "events": self.events,
            "combat_log": self.combat_log,
            "roc_units": [u.to_dict() for u in self.roc_units],
            "pla_units": [u.to_dict() for u in self.pla_units],
        }
