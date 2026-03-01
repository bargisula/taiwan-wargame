"""Simulation Engine v2.1 – weapon_stocks, naval phase, AMPHIBIOUS fix."""
from __future__ import annotations
import random
from typing import Optional

import yaml
from pathlib import Path

from backend.data.models.scenario import Scenario
from backend.core.combat.unit import Unit, UnitType, Side, Echelon, LandingPhase
from backend.core.combat.combat_resolver import CombatResolver
from backend.core.combat.combat_result import CombatResult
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

    v2.1 changes:
    - weapon_stocks initialized per UnitType from combat_config.yaml
    - _execute_naval_phase added (ROC navy intercepts PLA sea transport)
    - _execute_ground_phase includes AMPHIBIOUS ESTABLISHED
    - _end_of_turn_upkeep tracks primary_weapon_depleted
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

        sim_cfg = self.config.get("simulation", {})
        self.max_turns = sim_cfg.get("max_turns", 60)
        self.turns_per_day = sim_cfg.get("turns_per_day", 2)

        self.ammo_rates = self.config.get("ammo_consumption", {})
        self.passive_drain = self.config.get("passive_ammo_drain", 0.002)
        self.missile_cfg = self.config.get("missile", {})
        self.air_cfg = self.config.get("air", {})
        self.airborne_cfg = self.config.get("airborne", {})
        self.amphi_cfg = self.config.get("amphibious", {})
        self.weapon_stocks_default = self.config.get("weapon_stocks_default", {})
        self.weapon_consumption = self.config.get("weapon_consumption", {})

        self.turn = 0
        self.day = 0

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

        # Track transport queue for PLA ground units needing sea transport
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
        """Set up terrain from terrain_config.yaml."""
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

        # Deploy mines from scenario setting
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

        # NAVAL_MINELAYER 加成：ROC 佈雷艦提高 beach mine_density
        # 每艘有效佈雷艦額外增加 10 密度（上限 100）
        minelayer_count = 0  # 在 _init_forces 之前，先記錄，forces 完成後再套用
        self._pending_minelayer_bonus = 0  # 暫存，等 _init_forces 後呼叫

    def _apply_minelayer_bonus(self):
        """套用 NAVAL_MINELAYER 的佈雷加成到各 beach terrain。"""
        minelayers = [
            u for u in self.roc_units
            if u.unit_type == UnitType.NAVAL_MINELAYER and u.is_active
        ]
        if not minelayers:
            return

        bonus_per_layer = 10  # 每艘佈雷艦 +10 mine_density
        total_bonus = sum(
            int(u.effective_strength * bonus_per_layer) for u in minelayers
        )

        for terrain in self.terrains.values():
            if terrain.terrain_type == "BEACH":
                terrain.mine_density = min(100, terrain.mine_density + total_bonus)

        self.events.append({
            "turn": 0, "type": "MINELAYER",
            "message": f"ROC 佈雷艦部署完成，各灘頭 mine_density +{total_bonus}"
        })

    def _init_weapon_stocks(self, unit: Unit):
        """從 combat_config.yaml weapon_stocks_default 初始化 unit.weapon_stocks。"""
        defaults = self.weapon_stocks_default.get(unit.unit_type.value, {})
        unit.weapon_stocks = dict(defaults)  # 複製，避免共用參考

    def _init_forces(self):
        """Create units from oob_config.yaml, initialize weapon_stocks."""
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
            self._init_weapon_stocks(u)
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
            self._init_weapon_stocks(u)
            if cfg.get("requires_transport", False):
                self.transport_queue.append(u)
            self.pla_units.append(u)

        # 佈雷艦加成（forces 初始化完才能跑）
        self._apply_minelayer_bonus()

    # ── Helpers ────────────────────────────────────────────────────────────

    def _consume_ammo(self, unit: Unit):
        """Consume ammo based on unit type from config (舊介面，向後相容)。"""
        rate = self.ammo_rates.get(unit.unit_type.value, 0.03)
        unit.consume_ammo(rate)
        self.units_in_combat_this_turn.add(unit.unit_id)

    def _consume_weapon(self, unit: Unit, weapon: str):
        """消耗 weapon_stocks 指定武器，同步到 ammo，標記 unit 為已戰鬥。"""
        consumption = self.weapon_consumption.get(unit.unit_type.value, {})
        amount = consumption.get(weapon, 0.05)
        unit.deplete_weapon(weapon, amount)
        unit.sync_ammo_from_stocks()
        self.units_in_combat_this_turn.add(unit.unit_id)

    def _is_on_island(self, unit: Unit) -> bool:
        """Check if a PLA unit has landed on Taiwan."""
        if unit.side == Side.ROC:
            return True
        oob = self.oob_config.get("pla_forces", [])
        for cfg in oob:
            if cfg["name"] == unit.name and cfg.get("is_mainland", False):
                return False
        return unit.landing_phase in (
            LandingPhase.NONE, LandingPhase.ESTABLISHED, LandingPhase.CONSOLIDATING
        )

    def _get_pla_unit_config(self, unit: Unit) -> dict:
        for cfg in self.oob_config.get("pla_forces", []):
            if cfg["name"] == unit.name:
                return cfg
        return {}

    def _is_sea_target(self, unit: Unit) -> bool:
        """判斷是否為海上/灘頭目標（ROC 海軍可攻擊）。"""
        return unit.landing_phase in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT)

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
        weather = self._resolve_weather()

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

        context = {
            "turn": self.turn, "day": self.day,
            "weather": weather, "combat_config": self.config,
            "us_active": us_active,
        }

        # Phase 1: Missile strikes
        self._execute_missile_phase(context)
        # Phase 2: Naval interdiction（新增：ROC 海軍攔截 PLA 渡海）
        self._execute_naval_phase(context)
        # Phase 3: Airborne drop
        self._execute_airborne_phase(context)
        # Phase 4: Air combat
        self._execute_air_phase(context)
        # Phase 5: Sea transport
        self._execute_transport_phase(context)
        # Phase 6: Amphibious landing
        self._execute_amphibious_phase(context)
        # Phase 7: Ground combat
        self._execute_ground_phase(context)
        # Phase 8: Mine checks
        self._execute_mine_checks(context)
        # Phase 9: Advance transported units
        self._advance_transported_units()
        # Phase 10: End of turn upkeep
        self._end_of_turn_upkeep()

    # ── Phase implementations ──────────────────────────────────────────────

    def _execute_missile_phase(self, context: dict):
        """PLA missile strikes，消耗 ballistic_missile。"""
        ammo_cost = self.missile_cfg.get("ammo_per_strike", 0.20)

        for pla_unit in self.pla_units:
            if pla_unit.unit_type != UnitType.MISSILE or not pla_unit.is_combat_effective:
                continue
            missile_stock = pla_unit.weapon_stocks.get("ballistic_missile", 0)
            if missile_stock <= 0:
                continue

            targets = [u for u in self.roc_units
                       if u.unit_type == UnitType.AIR_DEFENSE and u.is_active]
            if not targets:
                targets = [u for u in self.roc_units if u.is_active]
            if not targets:
                continue

            target = random.choice(targets)
            ctx = {**context, "target_facility": "RADAR", "missile_intercept_rate": 0.35}
            result = self.resolver.resolve(pla_unit, target, ctx)
            self.combat_log.append(result.to_dict())

            self._consume_weapon(pla_unit, "ballistic_missile")

    def _execute_naval_phase(self, context: dict):
        """ROC 海軍攔截 PLA 渡海船團（AT_SEA / BEACH_ASSAULT）。
        
        - NAVAL：反艦飛彈，消耗 anti_ship_missile
        - SUBMARINE：魚雷，消耗 torpedo，只攻擊 AT_SEA
        - 武器耗盡則跳過，記錄 primary_weapon_depleted 事件
        """
        # 惡劣天氣降低海軍作戰效率
        weather = context.get("weather", "CLEAR")
        if weather == "TYPHOON":
            return  # 颱風：海軍停止作戰

        weather_penalty = 0.5 if weather in ("RAIN", "STORM") else 0.0

        # PLA 海上目標
        pla_sea_targets = [
            u for u in self.pla_units
            if u.is_active and self._is_sea_target(u)
        ]
        if not pla_sea_targets:
            return

        for roc_naval in self.roc_units:
            if not roc_naval.is_active:
                continue
            if roc_naval.unit_type not in (UnitType.NAVAL, UnitType.SUBMARINE):
                continue

            # 確認武器
            if roc_naval.unit_type == UnitType.NAVAL:
                weapon = "anti_ship_missile"
                valid_targets = pla_sea_targets  # NAVAL 可打 AT_SEA 和 BEACH_ASSAULT
            else:
                weapon = "torpedo"
                valid_targets = [u for u in pla_sea_targets
                                 if u.landing_phase == LandingPhase.AT_SEA]  # 潛艦只打 AT_SEA

            if not valid_targets:
                continue

            stock = roc_naval.weapon_stocks.get(weapon, 0)
            if stock <= 0:
                # 彈盡，若尚未記錄則記錄事件
                if not roc_naval.primary_weapon_depleted:
                    roc_naval.primary_weapon_depleted = True
                    self.events.append({
                        "turn": self.turn, "type": "WEAPON_DEPLETED",
                        "message": f"{roc_naval.name} {weapon} 耗盡（彈盡待命）"
                    })
                continue

            target = random.choice(valid_targets)

            # 天氣懲罰：命中率下降
            ctx = {
                **context,
                "weather_penalty": weather_penalty,
            }

            result = self.resolver.resolve(roc_naval, target, ctx)
            self.combat_log.append(result.to_dict())

            self._consume_weapon(roc_naval, weapon)

            # 若目標因傷害被殲滅，記錄事件
            if target.is_destroyed:
                target.is_active = False
                self.events.append({
                    "turn": self.turn, "type": "DESTROYED",
                    "message": f"{target.name} 被 {roc_naval.name} 擊沉"
                })

    def _execute_airborne_phase(self, context: dict):
        """PLA airborne drop."""
        drop_rate = self.airborne_cfg.get("drop_success_rate", 0.70)
        scatter_dmg = self.airborne_cfg.get("drop_scatter_damage", 0.10)
        ad_bonus = self.airborne_cfg.get("ad_interception_bonus", 0.20)

        for pla_unit in self.pla_units:
            cfg = self._get_pla_unit_config(pla_unit)
            if not cfg.get("is_airborne", False):
                continue
            if pla_unit.landing_phase != LandingPhase.AT_SEA:
                continue
            if not pla_unit.is_active:
                continue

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

        # ROC air defense vs PLA air
        for roc_ad in [u for u in self.roc_units
                       if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective]:
            sam_stock = roc_ad.weapon_stocks.get("sam_ammo", 0)
            if sam_stock <= 0:
                continue
            pla_air = [u for u in self.pla_units
                       if u.unit_type == UnitType.AIR and u.is_combat_effective]
            if pla_air:
                target = random.choice(pla_air)
                result = self.resolver.resolve(roc_ad, target, context)
                self.combat_log.append(result.to_dict())
                self._consume_weapon(roc_ad, "sam_ammo")

        # PLA air-to-ground strikes
        for pla_air in [u for u in self.pla_units
                        if u.unit_type == UnitType.AIR and u.is_combat_effective]:
            atg_stock = pla_air.weapon_stocks.get("air_to_ground", 0)
            if atg_stock <= 0:
                continue
            if random.random() > sortie_rate:
                continue
            roc_ground = [u for u in self.roc_units
                          if u.unit_type in (UnitType.GROUND, UnitType.ARMORED)
                          and u.is_combat_effective]
            if not roc_ground:
                continue
            target = random.choice(roc_ground)
            ad_suppression = sum(
                1 for u in self.roc_units
                if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective
            ) * 0.15
            ctx = {**context, "air_defense_suppression": min(0.8, ad_suppression)}
            result = self.resolver.resolve(pla_air, target, ctx)
            self.combat_log.append(result.to_dict())
            self._consume_weapon(pla_air, "air_to_ground")

    def _execute_transport_phase(self, context: dict):
        """Move PLA ground units from AT_SEA to BEACH_ASSAULT via transport."""
        capacity = self.amphi_cfg.get("transport_capacity_per_turn", 1)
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
                defender = active_roc[0] if active_roc else None
            if not defender:
                continue

            beach_terrain = self.terrains.get(f"{pla_amph.region}_BEACH")
            ctx = {
                **context,
                "mine_density": beach_terrain.mine_density if beach_terrain else 0,
                "anti_ship_threat": 0.25,
                "submarine_threat": 0.15,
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
        """Ground combat.
        
        FIX v2.1：AMPHIBIOUS ESTABLISHED 現在加入地面戰。
        """
        roc_ground = [u for u in self.roc_units
                      if u.unit_type in (UnitType.GROUND, UnitType.ARMORED)
                      and u.is_combat_effective]

        # PLA 地面部隊：已上島的 GROUND/ARMORED + ESTABLISHED 的 AMPHIBIOUS
        pla_ground = [
            u for u in self.pla_units
            if u.is_combat_effective and self._is_on_island(u)
            and (
                # GROUND / ARMORED：任何已上島狀態
                (u.unit_type in (UnitType.GROUND, UnitType.ARMORED))
                or
                # AMPHIBIOUS：只有 ESTABLISHED 才能參與地面戰
                (u.unit_type == UnitType.AMPHIBIOUS
                 and u.landing_phase == LandingPhase.ESTABLISHED)
            )
        ]

        for pla_unit in pla_ground:
            matched = [u for u in roc_ground if u.region == pla_unit.region]
            if not matched:
                continue
            defender = random.choice(matched)
            terrain = self.terrains.get(pla_unit.region)
            t_cfg = self.terrain_config.get("regions", {}).get(pla_unit.region, {})
            ctx = {
                **context,
                "terrain_type": terrain.terrain_type if terrain else "PLAIN",
                "terrain_defense": t_cfg.get("defense_multiplier", 1.0),
            }
            result = self.resolver.resolve(pla_unit, defender, ctx)
            self.combat_log.append(result.to_dict())

            # 消耗武器庫存（AMPHIBIOUS ESTABLISHED 視同 GROUND）
            weapon = "small_arms_ammo"
            self._consume_weapon(pla_unit, weapon)
            self._consume_weapon(defender, weapon)

        # ROC artillery bombardment
        for roc_arty in [u for u in self.roc_units
                         if u.unit_type == UnitType.ARTILLERY and u.is_combat_effective]:
            shell_stock = roc_arty.weapon_stocks.get("shell_ammo", 0)
            if shell_stock <= 0:
                continue
            pla_targets = [u for u in self.pla_units
                           if u.is_combat_effective and self._is_on_island(u)
                           and u.unit_type != UnitType.MISSILE]
            if pla_targets:
                target = random.choice(pla_targets)
                result = self.resolver.resolve(roc_arty, target, context)
                self.combat_log.append(result.to_dict())
                self._consume_weapon(roc_arty, "shell_ammo")

    def _execute_mine_checks(self, context: dict):
        """Mine checks. Only BEACH_ASSAULT units trigger mines."""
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
        """Advance transported ground units through beach phases."""
        consol_turns = self.amphi_cfg.get("consolidation_turns_needed", 3)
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
        """End-of-turn: ammo drain, morale, primary_weapon_depleted, destruction."""
        for u in self.roc_units + self.pla_units:
            if not u.is_active or u.is_destroyed:
                continue

            # Passive ammo drain
            if u.unit_id not in self.units_in_combat_this_turn:
                u.ammo = max(0, u.ammo - self.passive_drain)
                # 同步 weapon_stocks 的被動消耗
                for weapon in list(u.weapon_stocks.keys()):
                    u.weapon_stocks[weapon] = max(
                        0, u.weapon_stocks[weapon] - self.passive_drain
                    )

            # Morale recovery
            if u.unit_id not in self.units_in_combat_this_turn:
                u.recover_morale()

            # primary_weapon_depleted 判定（尚未標記過的）
            if not u.primary_weapon_depleted and u.weapon_stocks:
                # 取主武器（weapon_stocks 第一個 key 為主武器）
                primary = next(iter(u.weapon_stocks), None)
                if primary and u.weapon_stocks[primary] <= 0:
                    u.primary_weapon_depleted = True
                    self.events.append({
                        "turn": self.turn, "type": "WEAPON_DEPLETED",
                        "message": f"{u.name} ({u.side.value}) 主武器 {primary} 耗盡"
                    })

            # Destruction check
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
        """Check victory conditions from victory_config.yaml.

        v2.1 fix: time_exhaustion 的 PLA 戰力只計算已上島單位，
        排除大陸單位（is_mainland=true），避免大陸火力撐高 PLA 總戰力
        導致 ROC 永遠無法觸發「成功防禦」以外的結局。
        """
        conditions = self.victory_config.get("conditions", {})

        roc_alive = [u for u in self.roc_units if u.is_active and not u.is_destroyed]
        pla_alive = [u for u in self.pla_units if u.is_active and not u.is_destroyed]

        # 全體戰力（用於殲滅判定）
        roc_total_str = sum(u.effective_strength for u in roc_alive)
        pla_total_str = sum(u.effective_strength for u in pla_alive)

        # 僅上島 PLA 戰力（用於時間耗盡判定）
        pla_on_island = [u for u in pla_alive if self._is_on_island(u)]
        pla_island_str = sum(u.effective_strength for u in pla_on_island)

        # Annihilation（用全體戰力）
        ann = conditions.get("annihilation", {})
        if ann.get("enabled", True):
            threshold = ann.get("threshold", 0.10)
            if pla_total_str < threshold:
                return {"outcome": "ROC_WIN", "reason": "PLA 兵力殲滅"}
            if roc_total_str < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 兵力殲滅"}

        # Morale collapse
        mc = conditions.get("morale_collapse", {})
        if mc.get("enabled", True) and roc_alive:
            threshold = mc.get("threshold", 0.15)
            avg_morale = sum(u.morale for u in roc_alive) / len(roc_alive)
            if avg_morale < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 士氣崩潰"}

        # Supply collapse
        sc = conditions.get("supply_collapse", {})
        if sc.get("enabled", True) and roc_alive:
            threshold = sc.get("threshold", 0.05)
            avg_ammo = sum(u.ammo for u in roc_alive) / len(roc_alive)
            if avg_ammo < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 補給崩潰"}

        # Time exhaustion（只看島上 PLA 戰力）
        te = conditions.get("time_exhaustion", {})
        if te.get("enabled", True):
            max_days = te.get("max_days", 30)
            ratio = te.get("roc_advantage_ratio", 0.5)
            if self.day >= max_days and roc_total_str > pla_island_str * ratio:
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
