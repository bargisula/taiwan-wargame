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
from backend.core.facility_manager import FacilityManager
from backend.core.event_engine import EventEngine, ActiveEffect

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

    # 台灣大區鄰接關係（現實地理：北↔中↔南，東部被山脈隔開）
    _REGION_ADJACENCY: dict[str, set[str]] = {
        "NORTH":   {"CENTRAL"},
        "CENTRAL": {"NORTH", "SOUTH"},
        "SOUTH":   {"CENTRAL"},
        "EAST":    set(),       # 中央山脈阻隔，東部不直接鄰接西部
        "ISLANDS": set(),
    }

    def __init__(self, scenario: Scenario, seed: Optional[int] = None,
                 oob_override: Optional[dict] = None):
        self.scenario = scenario
        self.seed = seed or random.randint(0, 2**32)
        random.seed(self.seed)

        # Load all configs
        self.config = _load_yaml("combat_config.yaml")
        self.oob_config = _load_yaml("oob_config.yaml")
        # 能力層：在初始化兵力前套用 OOB 能力增減（採購反事實用）
        self._apply_oob_override(oob_override)
        self.terrain_config = _load_yaml("terrain_config.yaml")
        self.victory_config = _load_yaml("victory_config.yaml")
        self.behavior_config = _load_yaml("behavior_config.yaml")

        sim_cfg = self.config.get("simulation", {})
        self.max_turns = sim_cfg.get("max_turns", 60)
        self.turns_per_day = sim_cfg.get("turns_per_day", 2)

        # ── 輕量 Campaign Phase：戰略閘 phase + 戰役視窗長度 ────────────────────
        # 引擎原本不管戰略都跑全部 phase（含登陸），導致封鎖照樣登陸、各戰略結局雷同。
        # 此處依 PLA 戰略決定「是否實際登陸地面部隊」與「戰役時間視窗」，讓各戰略走對的勝利路徑。
        _strat = getattr(getattr(scenario, "pla_initial", None), "strategy", None)
        self._strategy_val = _strat.value if hasattr(_strat, "value") else str(_strat)
        self._lands_troops = self._strategy_val in ("AMPHIBIOUS_ASSAULT", "HYBRID")
        # 戰役視窗（天）：封鎖是月級戰役（CSIS 20 週），其餘為週級
        self._campaign_max_days = {
            "BLOCKADE": 120, "HYBRID": 90,
            "MISSILE_COERCION": 45, "MISSILE_STRIKE": 45, "DECAPITATION": 30,
        }.get(self._strategy_val, 30)
        self.max_turns = self._campaign_max_days * self.turns_per_day

        # ── 目標選擇跟 PLA 戰略掛鉤 ─────────────────────────────────────────
        # 修正前：select_target() 不論戰略都吃同一份 behavior_config.weights，
        # 導致「所有情境 PLA 打法都一樣」。這裡依 self._strategy_val 查
        # target_selection_by_strategy 的對應權重，疊到 behavior_config 的副本上，
        # 只給 PLA 用；ROC 沒有戰略欄位，仍用原本的預設 behavior_config。
        strategy_override = self.behavior_config.get("target_selection_by_strategy", {}).get(self._strategy_val)
        if strategy_override:
            self._pla_behavior_config = {
                **self.behavior_config,
                "target_selection": {
                    **self.behavior_config.get("target_selection", {}),
                    **strategy_override,
                },
            }
        else:
            self._pla_behavior_config = self.behavior_config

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

        # ── New system state ──────────────────────────────────────────────
        # Typhoon dynamic path
        self._typhoon_path_active: bool = False
        self._typhoon_path_done: bool = False   # 防止消散後重觸發
        self._typhoon_center: tuple = (0.0, 0.0)
        self._typhoon_turns_remaining: int = 0
        self._typhoon_intensity: float = 0.0
        self._typhoon_radius_km: float = 150.0
        self._typhoon_dlat: float = 0.0
        self._typhoon_dlon: float = 0.0
        self._typhoon_regional_factors: dict = {}
        # DECAPITATION state machine
        self._decap_initialized: bool = False
        self._decap_phase: int = 0
        self._decap_ew_success: bool = False
        self._decap_ew_remaining_turns: int = 0
        self._decap_disruption_score: float = 0.0
        self._decap_sf_inserted: bool = False
        self._decap_sf_foothold_turns: int = 0
        self._decap_political_collapse: bool = False
        # BLOCKADE energy
        self._energy_initialized: bool = False
        self._energy_reserve_days: float = 0.0
        self._economic_surrender: bool = False
        # Nuclear
        self._nuclear_initialized: bool = False
        self._nuclear_triggered: bool = False
        self._nuclear_ceasefire_countdown: int = 0
        self._pla_initial_total_strength: float = 0.0  # T1 記錄，用於比例計算
        self._pla_had_beachhead: bool = False           # 曾建立灘頭（防止開局就觸發）
        self._pla_island_strength_peak: float = 0.0    # 島上兵力歷史峰值

        # ── RL agent state (PLA) ─────────────────────────────────────────
        self._pla_rl_priority: Optional[str] = None      # 本回合目標優先類型
        self._pla_rl_concentrate_fire: bool = False       # 飽和攻擊單一目標
        self._pla_rl_retreat_damaged: bool = False        # 主動後撤受損單位
        self._pla_rl_landing_speed: float = 1.0          # 登陸速度倍率
        self._pla_rl_landing_region: Optional[str] = None  # 強制登陸區域
        # ── RL agent state (ROC) ─────────────────────────────────────────
        self._roc_rl_priority: Optional[str] = None      # ROC 目標優先類型
        self._roc_rl_naval_aggressive: bool = True        # 海軍是否主動出擊
        self._roc_rl_ad_active: bool = True               # 防空是否主動開機
        self._roc_rl_armor_region: Optional[str] = None  # 裝甲旅集結區域
        self._roc_rl_resupply: bool = False               # 優先補給低戰力單位
        # 用於 reward 計算的前一回合快照
        self._prev_roc_strength: float = 0.0
        self._prev_pla_strength: float = 0.0

        # ── Ground bridge state ───────────────────────────────────────────
        self._ground_engine = None          # GroundCombatEngine，首次登陸後初始化
        self._ground_str_scale: float = 100.0  # Unit.effective_strength(0-1) ↔ 節點強度換算係數
        # 節點圖為地面戰唯一權威解算層；下列追蹤累計傷亡以取每回合增量（避免複利重扣）
        self._prev_ground_atk_cas: float = 0.0
        self._prev_ground_def_cas: float = 0.0
        # 節點圖回傳的地面戰役勝負（灘頭降級後，地面勝負由此判定）
        self._ground_victory: Optional[str] = None
        self._beachhead_phase_announced: bool = False  # 灘頭階段轉換事件只發一次

        # ── Shared GameState（三引擎共用快照）────────────────────────────────
        from backend.core.game_state import GameState
        self._game_state = GameState(scenario=scenario)

        # Subsystems
        self.resolver = CombatResolver()
        self.minefield_mgr = MinefieldManager(config=self.config)  # 從 combat_config.yaml 讀取地雷參數
        self.intel = IntelligenceSystem(
            roc_quality=scenario.roc_preparation.intelligence.quality,
            pla_quality=scenario.pla_initial.intelligence.quality,
        )
        self._apply_support_effects()

        # State
        self.roc_units: list[Unit] = []
        self.pla_units: list[Unit] = []
        self.terrains: dict[str, Terrain] = {}
        self._sub_region_adjacency: dict[str, list[str]] = {}   # 細緻子區域鄰接圖（from terrain_config.yaml）
        self._sub_region_parent: dict[str, str] = {}            # sub_region → 宏觀 region 映射
        self._sub_region_data: dict[str, dict] = {}             # sub_region 完整設定（含 defense_multiplier / movement_cost）
        self.combat_log: list[dict] = []
        self.events: list[dict] = []
        self.turn_snapshots: list[dict] = []
        self.units_in_combat_this_turn: set[str] = set()
        self.transport_queue: list[Unit] = []
        self._carrier_sortie_bonus: float = 0.0  # 本回合航母群提供的出擊率加成

        self._init_terrain()
        self._init_forces()

        # Event & facility subsystems (init after forces so scenario attrs are ready)
        self.facility_manager = FacilityManager()
        self.event_engine = EventEngine(
            scenario=self.scenario,
            facility_manager=self.facility_manager,
            config_dir=CONFIG_DIR,
        )
        self._turn_combat_log: list[dict] = []   # 本回合新增的 combat_log entries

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
                mod._base_effects = dict(effects)   # 儲存基礎值供每回合疊加用
                mod.set_effects(effects)

    def _init_terrain(self):
        # ── 讀取 v2 細緻子區域格式（terrain_config.yaml: sub_regions / adjacency / sea_approaches）
        sub_regions = self.terrain_config.get("sub_regions", {})
        for sr_name, sr_cfg in sub_regions.items():
            parent = sr_cfg.get("parent_region", "NORTH")
            self._sub_region_parent[sr_name] = parent
            self._sub_region_data[sr_name] = sr_cfg
            if sr_cfg.get("is_passable", True):
                self.terrains[sr_name] = Terrain(
                    location=sr_name,
                    terrain_type=sr_cfg.get("type", "PLAIN"),
                )
            # 確保宏觀 region 也有對應的 Terrain（取第一個子區域的型別作 fallback）
            if parent not in self.terrains and sr_cfg.get("is_passable", True):
                self.terrains[parent] = Terrain(
                    location=parent,
                    terrain_type=sr_cfg.get("type", "PLAIN"),
                )

        # ── 讀取細緻鄰接圖（sub-region level adjacency）
        self._sub_region_adjacency = self.terrain_config.get("adjacency", {})

        # ── 建立 sea_approaches 索引：region → 可用灘頭 sub_region 列表
        sea_approaches = self.terrain_config.get("sea_approaches", {})
        self._sea_approach_beaches: dict[str, list[str]] = {
            "NORTH":   sea_approaches.get("TAIWAN_STRAIT_NORTH", []),
            "CENTRAL": sea_approaches.get("TAIWAN_STRAIT_CENTRAL", []),
            "SOUTH":   sea_approaches.get("TAIWAN_STRAIT_SOUTH", []),
            "EAST":    sea_approaches.get("PACIFIC_OCEAN", []),
        }

        # ── 部署水雷至所有 landing_zone=true 的灘頭子區域
        mine_density = self.scenario.roc_preparation.mine_density
        mine_type = self.scenario.roc_preparation.mine_type.value
        if mine_density > 0:
            for sr_name, sr_cfg in sub_regions.items():
                if sr_cfg.get("landing_zone", False) and sr_cfg.get("is_passable", True):
                    if sr_name in self.terrains:
                        self.minefield_mgr.deploy_mines(
                            self.terrains[sr_name], mine_density, mine_type
                        )

    # ── 地形 helper methods ─────────────────────────────────────────────────

    def _get_terrain_defense_mult(self, unit) -> float:
        """取得部隊所在位置的地形防禦倍率。
        優先使用部隊的 sub_region（精確），否則用宏觀 region 各子區域的平均值。"""
        sub_region = getattr(unit, "_beach_sub_region", None) or getattr(unit, "_sub_region", None)
        if sub_region and sub_region in self._sub_region_data:
            return self._sub_region_data[sub_region].get("defense_multiplier", 1.0)
        # 宏觀 region fallback：取非灘頭子區域的平均值
        region = unit.region
        mults = [
            v.get("defense_multiplier", 1.0)
            for v in self._sub_region_data.values()
            if v.get("parent_region") == region
            and v.get("is_passable", True)
            and v.get("type", "") != "BEACH"
        ]
        return sum(mults) / len(mults) if mults else 1.0

    def _get_movement_cost(self, sub_region: str) -> float:
        """取得子區域的移動成本（值越高代表越難通行）。
        用於計算攻擊方穿越地形時的戰力折損。"""
        if sub_region and sub_region in self._sub_region_data:
            return self._sub_region_data[sub_region].get("movement_cost", 1.0)
        return 1.0

    def _get_adjacent_regions(self, unit) -> set[str]:
        """取得部隊的鄰接區域集合。
        若部隊有 sub_region 資訊，使用細緻鄰接圖並映射回宏觀 region；
        否則使用宏觀 _REGION_ADJACENCY。"""
        sub_region = getattr(unit, "_beach_sub_region", None) or getattr(unit, "_sub_region", None)
        if sub_region and sub_region in self._sub_region_adjacency:
            neighbor_subs = self._sub_region_adjacency[sub_region]
            # 將 sub_region 鄰居映射回宏觀 region
            return {self._sub_region_parent[nb] for nb in neighbor_subs if nb in self._sub_region_parent}
        return self._REGION_ADJACENCY.get(unit.region, set())

    def _apply_oob_override(self, override: Optional[dict]):
        """能力層：對 ROC OOB 套用能力增減（容量級）。

        override = {
          "strength_add": {unit_type: delta},          # 各該型單位 strength += delta（上限 1.5）
          "salvo_add":    {unit_type: {salvo: delta}},  # 各該型單位 max_salvos 增量
        }
        在 _init_forces 前呼叫，故等同改變初始兵力。採購反事實的核心機制。
        """
        if not override:
            return
        str_add = override.get("strength_add", {}) or {}
        salvo_add = override.get("salvo_add", {}) or {}
        for cfg in self.oob_config.get("roc_forces", []):
            ut = cfg.get("unit_type")
            if ut in str_add:
                cfg["strength"] = min(1.5, float(cfg.get("strength", 0.0)) + float(str_add[ut]))
                cfg["firepower"] = min(1.5, float(cfg.get("firepower", 0.0)) + float(str_add[ut]) * 0.5)
            if ut in salvo_add:
                ms = cfg.setdefault("max_salvos", {})
                for k, dv in salvo_add[ut].items():
                    ms[k] = ms.get(k, 0) + dv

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
                morale=self._calc_roc_initial_morale(),
                ammo=min(1.0, self.scenario.roc_preparation.ammo_stockpile_days / 60),
                latitude=cfg.get("latitude", 0),
                longitude=cfg.get("longitude", 0),
            )
            # Initialize weapon stocks from config
            stocks = self.weapon_stocks_default.get(cfg["unit_type"], {})
            u.weapon_stocks = {k: v for k, v in stocks.items() if isinstance(v, (int, float))}
            # 讀入 max_salvos（若 OOB 有設定則覆蓋預設消耗率）
            if "max_salvos" in cfg:
                u.max_salvos = dict(cfg["max_salvos"])
            self.roc_units.append(u)

        # PLA
        for cfg in self.oob_config.get("pla_forces", []):
            phase_str = cfg.get("landing_phase", "NONE")
            # campaign_plan 覆寫運輸艦 region
            base_region = cfg.get("region", "NORTH")
            if UnitType(cfg["unit_type"]) in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO):
                base_region = self._apply_campaign_plan(cfg["name"], base_region)
            u = Unit(
                name=cfg["name"],
                side=Side.PLA,
                unit_type=UnitType(cfg["unit_type"]),
                echelon=Echelon(cfg["echelon"]),
                region=base_region,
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
            sanction_factor = self._get_sanction_stock_factor()
            u.weapon_stocks = {k: v * sanction_factor for k, v in stocks.items()
                               if isinstance(v, (int, float))}
            # 讀入 max_salvos
            if "max_salvos" in cfg:
                u.max_salvos = dict(cfg["max_salvos"])
            if cfg.get("requires_transport", False):
                self.transport_queue.append(u)
            self.pla_units.append(u)

    # ── Helpers ────────────────────────────────────────────────────────────

    def _calc_roc_initial_morale(self) -> float:
        """依 ROC 領導人風格與動員狀態計算初始士氣。"""
        roc_lead = getattr(self.scenario.roc_preparation, "leadership", None)
        lead_val = roc_lead.value if roc_lead else "MODERATE"
        base = 0.9 if self.scenario.roc_preparation.reserve_mobilized else 0.75
        if lead_val == "STRONG":
            return min(1.0, base + 0.10)
        if lead_val == "WEAK":
            return max(0.40, base - 0.10)
        return base

    def _apply_campaign_plan(self, unit_name: str, default_region: str) -> str:
        """依 campaign_plan 覆寫運輸艦起始 region。"""
        plan = getattr(self.scenario.pla_initial, "campaign_plan", None)
        plan_val = plan.value if plan else "DIRECT_NORTH"
        transports = [cfg for cfg in self.oob_config.get("pla_forces", [])
                      if cfg.get("unit_type") in ("TRANSPORT_HEAVY", "TRANSPORT_RORO")]
        idx = next((i for i, c in enumerate(transports) if c["name"] == unit_name), 0)
        if plan_val == "DIRECT_NORTH":
            return "NORTH"
        if plan_val == "DIRECT_CENTRAL":
            return "CENTRAL"
        if plan_val == "DIRECT_SOUTH":
            return "SOUTH"
        if plan_val == "PINCER":
            return "NORTH" if idx == 0 else "SOUTH"          # 一北一南
        if plan_val == "ENVELOPMENT":
            return ["NORTH", "EAST"][idx % 2]                # 北+東包夾
        return default_region

    def _get_sanction_stock_factor(self) -> float:
        """國際制裁：SEVERE 時 PLA 武器庫存初始值 × 0.80。"""
        sanctions = getattr(self.scenario.third_party, "international_sanctions", None)
        if sanctions and sanctions.value == "SEVERE":
            return 0.80
        return 1.0

    def _get_surprise_multiplier(self, side: str) -> float:
        """奇襲程度對 ROC T1 命中率的乘數（只在 turn==1 生效）。"""
        if self.turn != 1 or side != "ROC":
            return 1.0
        sl = getattr(self.scenario.pla_initial, "surprise_level", None)
        sv = sl.value if sl else "NONE"
        return {"HIGH": 0.0, "MEDIUM": 0.60, "LOW": 0.85, "NONE": 1.0}.get(sv, 1.0)

    def _get_mine_surprise_factor(self) -> float:
        """奇襲程度對 T1 地雷觸發率的乘數。"""
        if self.turn != 1:
            return 1.0
        sl = getattr(self.scenario.pla_initial, "surprise_level", None)
        sv = sl.value if sl else "NONE"
        return {"HIGH": 0.50, "MEDIUM": 0.75, "LOW": 0.90, "NONE": 1.0}.get(sv, 1.0)

    def _get_season_modifiers(self) -> dict:
        """季節對登陸難度與颱風機率的修正。"""
        season = getattr(self.scenario.environment, "season", None)
        sv = season.value if season else "SPRING"
        return {
            "SPRING":  {"landing_difficulty_mult": 1.0,  "typhoon_scale": 1.0,  "naval_eff_mult": 1.0},
            "SUMMER":  {"landing_difficulty_mult": 0.90, "typhoon_scale": 2.0,  "naval_eff_mult": 1.0},
            "AUTUMN":  {"landing_difficulty_mult": 1.10, "typhoon_scale": 1.2,  "naval_eff_mult": 0.95},
            "WINTER":  {"landing_difficulty_mult": 1.40, "typhoon_scale": 0.3,  "naval_eff_mult": 0.85},
        }.get(sv, {"landing_difficulty_mult": 1.0, "typhoon_scale": 1.0, "naval_eff_mult": 1.0})

    def _get_pla_leadership_missile_mult(self) -> float:
        """PLA 領導人風格對飛彈打擊強度的乘數。"""
        lead = getattr(self.scenario.pla_initial, "leadership", None)
        lv = lead.value if lead else "CALCULATED"
        return {"AGGRESSIVE": 1.30, "CALCULATED": 1.0, "CONSERVATIVE": 0.70}.get(lv, 1.0)

    def _get_pla_leadership_wave_bonus(self) -> int:
        """PLA 領導人風格對後續波次上限的加成。"""
        lead = getattr(self.scenario.pla_initial, "leadership", None)
        lv = lead.value if lead else "CALCULATED"
        return {"AGGRESSIVE": 1, "CALCULATED": 0, "CONSERVATIVE": -1}.get(lv, 0)

    def _get_sanction_supply_mult(self) -> float:
        """國際制裁對 PLA 補給乘數的影響（疊加在事件乘數之上）。"""
        sanctions = getattr(self.scenario.third_party, "international_sanctions", None)
        if sanctions is None:
            return 1.0
        return {"NONE": 1.0, "MODERATE": 0.80, "SEVERE": 0.50}.get(sanctions.value, 1.0)

    def _get_fuel_air_mult(self) -> float:
        """ROC 燃油儲備對空軍出擊率的乘數（儲備不足時隨天數衰減）。"""
        fuel_days = self.scenario.roc_preparation.fuel_reserve_days
        if self.day <= fuel_days * 0.7:
            return 1.0
        # 超過 70% 儲備天數後線性衰減至 0.40
        decay = (self.day - fuel_days * 0.7) / max(1, fuel_days * 0.3)
        return max(0.40, 1.0 - decay * 0.60)

    def _consume_ammo(self, unit: Unit):
        rate = self.ammo_rates.get(unit.unit_type.value, 0.03)
        unit.consume_ammo(rate)
        self.units_in_combat_this_turn.add(unit.unit_id)

    # 海上艦艇類型：不論 landing_phase 均不視為「在島上」
    _NAVAL_UNIT_TYPES = frozenset({
        UnitType.NAVAL, UnitType.SUBMARINE, UnitType.NAVAL_STRIKE,
        UnitType.CARRIER_GROUP, UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO,
        UnitType.NAVAL_SUPPORT, UnitType.MINESWEEPER,
    })

    def _is_on_island(self, unit: Unit) -> bool:
        if unit.side == Side.ROC:
            return True
        # 艦艇永遠不在島上
        if unit.unit_type in self._NAVAL_UNIT_TYPES:
            return False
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

    def _in_range(self, attacker: Unit, target: Unit) -> bool:
        """依 naval_range_limits 檢查攻擊方是否在射程內。"""
        limits = self.config.get("naval_range_limits", {})
        max_deg = limits.get(attacker.unit_type.value, limits.get("default", 2.5))
        dlat = attacker.latitude - target.latitude
        dlon = attacker.longitude - target.longitude
        return (dlat * dlat + dlon * dlon) <= max_deg * max_deg

    def _filter_range(self, attacker: Unit, candidates: list[Unit]) -> list[Unit]:
        """回傳射程內的候選目標；若全數超出則回傳空清單（不降級）。"""
        return [u for u in candidates if self._in_range(attacker, u)]

    def _select_target(self, attacker: Unit, candidates: list[Unit]) -> Optional[Unit]:
        """Use behavior_config for weighted target selection.
        PLA/ROC side: respect RL priority override when set."""
        filtered = candidates

        # PLA RL 優先
        if attacker.side == Side.PLA and self._pla_rl_priority and self._pla_rl_priority != "SPREAD":
            filtered = self._filter_by_pla_rl_priority(candidates, self._pla_rl_priority)
            if not filtered:
                filtered = candidates
        # PLA 飽和攻擊：選最弱目標
        if attacker.side == Side.PLA and self._pla_rl_concentrate_fire and len(filtered) > 1:
            return min(filtered, key=lambda u: u.strength)

        # ROC RL 優先
        if attacker.side == Side.ROC and self._roc_rl_priority and self._roc_rl_priority != "SPREAD":
            filtered = self._filter_by_roc_rl_priority(candidates, self._roc_rl_priority)
            if not filtered:
                filtered = candidates
        # ROC 裝甲旅集結：優先打指定區域的 PLA 單位
        if (attacker.side == Side.ROC
                and attacker.unit_type == UnitType.ARMORED
                and self._roc_rl_armor_region):
            region_filtered = [c for c in filtered if c.region == self._roc_rl_armor_region]
            if region_filtered:
                filtered = region_filtered

        cfg = self._pla_behavior_config if attacker.side == Side.PLA else self.behavior_config
        return select_target(
            attacker, filtered,
            cfg, self.matchup_matrix,
        )

    def _filter_by_pla_rl_priority(self, candidates: list[Unit], priority: str) -> list[Unit]:
        """PLA RL：篩選 ROC 目標。"""
        priority_map = {
            "AIR_DEFENSE": [UnitType.AIR_DEFENSE],
            "NAVAL":        [UnitType.NAVAL, UnitType.SUBMARINE,
                             UnitType.NAVAL_MINELAYER, UnitType.COASTAL_MISSILE],
            "ARMORED":      [UnitType.ARMORED],
            "ARTILLERY":    [UnitType.ARTILLERY],
            "GROUND":       [UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY],
        }
        target_types = priority_map.get(priority, [])
        return [c for c in candidates if c.unit_type in target_types]

    def _filter_by_roc_rl_priority(self, candidates: list[Unit], priority: str) -> list[Unit]:
        """ROC RL：篩選 PLA 目標。"""
        priority_map = {
            "TRANSPORT":    [UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO],
            "AMPHIBIOUS":   [UnitType.AMPHIBIOUS],
            "NAVAL_STRIKE": [UnitType.NAVAL_STRIKE, UnitType.CARRIER_GROUP,
                             UnitType.NAVAL, UnitType.NAVAL_SUPPORT],
            "MISSILE":      [UnitType.MISSILE, UnitType.ROCKET_ARTILLERY],
            "GROUND":       [UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS],
        }
        target_types = priority_map.get(priority, [])
        return [c for c in candidates if c.unit_type in target_types]

    def _build_context(self, base_context: dict) -> dict:
        """Build full context with strategy_params, matchup_matrix, weather_mods, event_effects."""
        weather_key = self.current_weather.upper()
        weather_mods = dict(self.weather_modifiers.get(weather_key,
                            self.weather_modifiers.get("CLEAR", {})))

        # 合併事件效果：*_mult 乘進天氣 mods，其他直接放入
        event_effects = self.event_engine.get_context_effects()
        for key, val in event_effects.items():
            if key.endswith("_mult") and key in weather_mods:
                weather_mods[key] = weather_mods[key] * val
            else:
                weather_mods[key] = val

        # 將事件效果同步至 USSupportModifier（讓 roc_hit_rate/roc_hit_rate_mult/
        # pla_radar_efficiency 等 key 在每回合的 combat modifier chain 中生效）
        self._sync_event_to_modifiers(event_effects)

        return {
            **base_context,
            "strategy_params": self.strategy_params,
            "matchup_matrix": self.matchup_matrix,
            "weather_mods": weather_mods,
            "weapon_consumption": self.weapon_consumption,
            "event_effects": event_effects,
            "facility_status": self.facility_manager.get_status_summary(),
        }

    def _sync_event_to_modifiers(self, event_effects: dict):
        """將事件效果合併進 USSupportModifier，每回合更新一次。

        支援的 event_effects key（可直接在 YAML 定義）：
          roc_hit_rate_delta        : ROC 命中率加成 delta（累加）
          roc_hit_rate_mult         : ROC 整體命中率乘數（累乘）
          roc_air_defense_strength_mult: 防空單位效能乘數（合入 roc_hit_rate_mult）
          pla_radar_efficiency_delta: PLA 雷達效率 delta（負值=懲罰，累加）
          pla_communication_delta   : PLA 通訊效率 delta（負值=懲罰，累加）
        """
        for mod in self.resolver.modifier_chain.modifiers:
            if isinstance(mod, USSupportModifier):
                # 保留 scenario 設定的基礎效果，再疊加事件效果
                base = getattr(mod, "_base_effects", {})
                merged = dict(base)
                # _delta 後綴：累加至 USSupportModifier 對應欄位（無後綴）
                for yaml_key, mod_key in (
                    ("roc_hit_rate_delta",         "roc_hit_rate"),
                    ("pla_radar_efficiency_delta",  "pla_radar_efficiency"),
                    ("pla_communication_delta",     "pla_communication"),
                ):
                    if yaml_key in event_effects:
                        merged[mod_key] = merged.get(mod_key, 0.0) + event_effects[yaml_key]
                # _mult 類：累乘；roc_air_defense_strength_mult 合入 roc_hit_rate_mult
                for key in ("roc_hit_rate_mult",):
                    val = event_effects.get(key, 1.0)
                    val *= event_effects.get("roc_air_defense_strength_mult", 1.0)
                    merged[key] = merged.get(key, 1.0) * val
                mod.set_effects(merged)
                break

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
            self.turn_snapshots.append(self._snapshot_turn())

            outcome = self._check_outcome()
            if outcome:
                self.events.append({
                    "turn": self.turn, "type": "END",
                    "message": f"戰爭結束: {outcome['outcome']} - {outcome['reason']}"
                })
                return self._build_result(outcome)

        return self._build_result({
            "outcome": "NEGOTIATED_CEASEFIRE",
            "reason": f"達到最大回合數 ({self.max_turns})，外交停火"
        })

    def _execute_turn(self):
        self._resolve_typhoon_path()                     # 0. 動態颱風路徑（在天氣解析前移動）
        self.current_weather = self._resolve_weather()
        self._turn_combat_log.clear()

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

        # 颱風：寫入持續效果覆蓋天氣
        if self.current_weather == "TYPHOON":
            self.event_engine.active_effects["EVT_TYPHOON_PERSIST"] = ActiveEffect(
                event_id="EVT_TYPHOON_PERSIST",
                name="颱風持續效果",
                category="environment",
                effects={
                    "air_sortie_mult": 0.0,
                    "naval_effectiveness": 0.1,
                    "landing_difficulty": 3.0,
                    "hit_rate_mult": 0.3,
                },
                remaining_turns=6,
                triggered_turn=self.turn,
            )
            context = self._build_context(base_context)  # 重建 context 含颱風效果

        # 事件引擎
        new_events = self.event_engine.resolve(
            turn=self.turn,
            day=self.day,
            roc_units=self.roc_units,
            pla_units=self.pla_units,
            combat_log_this_turn=self._turn_combat_log,
        )
        if new_events:
            context = self._build_context(base_context)  # 有新事件時重建 context
        for evt in new_events:
            self.events.append({
                "turn": self.turn, "type": "EVENT",
                "name": evt["name"],
                "message": f"[事件] {evt['name']}",
                "effects": evt["effects"],
            })

        # Phase execution order
        self._execute_missile_phase(context)        # 1. PLA 飛彈打擊（混合：壓制防空+打擊登陸區）
        self._execute_pla_artillery_phase(context)  # 2. PLA 火箭炮（登陸前面積壓制）
        self._execute_naval_phase(context)          # 3. 海上交戰（含艦砲對陸支援）
        self._execute_air_phase(context)            # 5. 空戰（相位感知目標選擇）

        # 登陸/地面相關 phase：僅在會實際登陸的戰略執行（封鎖/飛彈脅迫/斬首不登陸）
        if self._lands_troops:
            self._execute_airborne_phase(context)   # 4. PLA 空降
            self._execute_transport_phase(context)  # 6. PLA 海運
            self._execute_amphibious_phase(context) # 7. 兩棲登陸
            self._execute_ground_phase(context)     # 8. 地面戰（鄰接 region fallback）
            self._sync_ground_step()                # 8a. 節點圖地面戰（橋接 GroundCombatEngine）
            self._execute_retreat_phase(context)    # 8b. 撤退判斷（地面戰後）
            self._execute_mine_checks(context)      # 9. 地雷
            self._advance_transported_units()       # 10. 登陸階段推進（含後續波次）

        self._end_of_turn_upkeep(context)           # 11. 回合結算
        self._execute_decapitation_phase(context)   # 12. 斬首作戰（DECAPITATION 策略專屬）
        self._execute_blockade_energy(context)      # 13. 封鎖能源系統（BLOCKADE 策略）
        self._execute_nuclear_option(context)       # 14. 核武選項（若 allowed=True）

    # ── Phase implementations ──────────────────────────────────────────────

    def _execute_missile_phase(self, context: dict):
        # PLA 領導人：強硬→打擊強度 × 1.3，保守→ × 0.7
        leadership_mult = self._get_pla_leadership_missile_mult()
        ammo_cost = self.missile_cfg.get("ammo_per_strike", 0.20) / leadership_mult

        # 事件效果：聯合國停火壓力 / 其他事件可讓飛彈相位有機率跳過
        event_effects = context.get("event_effects", {})
        missile_skip_prob = event_effects.get("pla_missile_skip_prob", 0.0)
        if missile_skip_prob > 0 and random.random() < missile_skip_prob:
            return   # 本回合飛彈相位跳過

        # 登陸前：哪些 region 有 transport 在待機/搶灘
        pre_landing_regions = {
            u.region for u in self.pla_units
            if u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
            and u.is_active
            and u.landing_phase in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT)
        }
        _mtgt = self.config.get("missile_targeting", {})
        ground_ratio  = _mtgt.get("ground_softening_ratio",  0.40)  # 40% 打擊登陸區地面守備
        radar_ratio   = _mtgt.get("radar_suppression_ratio", 0.60)  # 60% 壓制雷達/防空設施
        # 防止兩比例不一致時誤差累積：以 ground_ratio 為準，剩餘打雷達
        radar_ratio = max(0.0, 1.0 - ground_ratio)

        for pla_unit in self.pla_units:
            if pla_unit.unit_type != UnitType.MISSILE or not pla_unit.is_combat_effective:
                continue
            if pla_unit.ammo < ammo_cost:
                continue

            # 登陸前：依比例分配目標（壓制防空 vs 打擊登陸區守備）
            do_ground_prep = (
                bool(pre_landing_regions)
                and random.random() < ground_ratio
            )

            if do_ground_prep:
                # 打擊 transport region 的 ROC 地面守備（軟化登陸區）
                gnd_targets = [
                    u for u in self.roc_units
                    if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY)
                    and u.is_active
                    and u.region in pre_landing_regions
                ]
                targets = gnd_targets or [u for u in self.roc_units if u.is_active]
                ctx = {**context, "missile_intercept_rate": 0.45}  # 打地面攔截率略高
            else:
                # 壓制雷達/防空（原有邏輯）
                targets = [u for u in self.roc_units
                           if u.unit_type == UnitType.AIR_DEFENSE and u.is_active]
                if not targets:
                    targets = [u for u in self.roc_units if u.is_active]
                ctx = {**context, "target_facility": "RADAR", "missile_intercept_rate": 0.35}

            if not targets:
                continue

            target = self._select_target(pla_unit, targets) or random.choice(targets)
            result = self.resolver.resolve(pla_unit, target, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            pla_unit.consume_ammo(ammo_cost)
            self.units_in_combat_this_turn.add(pla_unit.unit_id)

    def _execute_pla_artillery_phase(self, context: dict):
        """PLA 火箭炮團：登陸前對登陸區守備實施面積壓制。
        登陸後不再使用（大陸火箭炮射程夠但 ROC 砲兵已機動規避，效益低）。
        """
        # 只有在 transport 仍在海上時才有效
        pre_landing = any(
            u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
            and u.is_active
            and u.landing_phase in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT)
            for u in self.pla_units
        )
        if not pre_landing:
            return

        landing_regions = {
            u.region for u in self.pla_units
            if u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
            and u.is_active
        }

        for pla_arty in self.pla_units:
            if pla_arty.unit_type != UnitType.ROCKET_ARTILLERY:
                continue
            if not pla_arty.is_combat_effective:
                continue

            # 優先打登陸區的 ROC 砲兵、裝甲旅、地面部隊
            targets = [
                u for u in self.roc_units
                if u.unit_type in (UnitType.ARTILLERY, UnitType.ARMORED, UnitType.GROUND)
                and u.is_active
                and u.region in landing_regions
            ]
            if not targets:
                continue

            target = self._select_target(pla_arty, targets) or random.choice(targets)
            # 面積壓制：傷害低但迫使對方機動（透過 suppress_only 標記讓 combat resolver 調低 damage）
            ctx = {**context, "suppress_only": True, "artillery_area_fire": True}
            result = self.resolver.resolve(pla_arty, target, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            self._consume_ammo(pla_arty)

    def _execute_naval_phase(self, context: dict):
        """海上戰鬥階段（雙向）。

        ROC 攻擊方：NAVAL、SUBMARINE → PLA 艦艇（戰鬥群 + 運輸群）
                    COASTAL_MISSILE → PLA 艦艇（Bug 6 修正）
                    NAVAL_MINELAYER → 佈雷
        PLA 攻擊方：NAVAL_STRIKE → ROC NAVAL/SUBMARINE/COASTAL_MISSILE
                    SUBMARINE    → ROC NAVAL/SUBMARINE
                    CARRIER_GROUP → 提供 sortie_rate_bonus（被動）
                    MINESWEEPER  → 清除灘頭地雷
        """
        weather_mods = context.get("weather_mods", {})
        naval_eff = weather_mods.get("naval_effectiveness", 1.0)
        # 季節修正：冬季海況惡劣
        season_mods = self._get_season_modifiers()
        naval_eff *= season_mods.get("naval_eff_mult", 1.0)
        if naval_eff <= 0.2:
            return

        # 奇襲程度：HIGH 時 ROC 海軍 T1 完全無法出擊
        surprise_mult = self._get_surprise_multiplier("ROC")
        if surprise_mult == 0.0:
            # ROC 海軍本回合跳過，但 PLA 仍可繼續打
            pass

        # ── 目標集合 ─────────────────────────────────────────────────
        # PLA 海上戰鬥艦群（landing_phase=NONE，is_mainland=false）
        _pla_naval_types = (
            UnitType.NAVAL_STRIKE, UnitType.CARRIER_GROUP,
            UnitType.SUBMARINE, UnitType.MINESWEEPER, UnitType.NAVAL_SUPPORT,
        )
        pla_combat_ships = [u for u in self.pla_units
                            if u.is_active and u.unit_type in _pla_naval_types]

        # PLA 運輸群（AT_SEA / BEACH_ASSAULT 階段，且必須是真正的艦艇類型）
        # 排除 PLA 空降旅（GROUND + AT_SEA），避免被 ROC 海軍誤當海上目標
        _transport_ship_types = (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
        pla_transports = [u for u in self.pla_units
                          if u.is_active
                          and u.unit_type in _transport_ship_types
                          and u.landing_phase in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT)]

        # ROC 海上目標（供 PLA 攻擊）
        _roc_naval_types = (UnitType.NAVAL, UnitType.SUBMARINE, UnitType.COASTAL_MISSILE)
        roc_naval_targets = [u for u in self.roc_units
                             if u.is_active and u.unit_type in _roc_naval_types]

        # ── 1. ROC NAVAL 攻擊 PLA 艦艇（戰鬥群 + 運輸群）─────────────
        pla_all_naval = pla_combat_ships + pla_transports
        for roc_naval in self.roc_units:
            if roc_naval.unit_type != UnitType.NAVAL:
                continue
            if not roc_naval.is_combat_effective or roc_naval.primary_weapon_depleted:
                continue
            # 奇襲：HIGH=完全跳過，MEDIUM/LOW=命中率乘數
            if surprise_mult == 0.0:
                continue
            in_range = self._filter_range(roc_naval, pla_all_naval)
            if not in_range:
                continue
            target = self._select_target(roc_naval, in_range) or random.choice(in_range)
            ctx = {**context, "hit_rate_mult": context.get("hit_rate_mult", 1.0) * surprise_mult}
            result = self.resolver.resolve(roc_naval, target, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            self.units_in_combat_this_turn.add(roc_naval.unit_id)

        # ── 2. ROC SUBMARINE 攻擊 PLA 艦艇（優先AT_SEA運輸群）────────
        for roc_sub in self.roc_units:
            if roc_sub.unit_type != UnitType.SUBMARINE:
                continue
            if not roc_sub.is_combat_effective or roc_sub.primary_weapon_depleted:
                continue
            if surprise_mult == 0.0:
                continue
            in_range = self._filter_range(roc_sub, pla_all_naval)
            if not in_range:
                continue
            # 優先選 AT_SEA/NONE（運輸群或戰鬥艦），但不強制
            pref = [u for u in in_range
                    if u.landing_phase in (LandingPhase.AT_SEA, LandingPhase.NONE)] or in_range
            target = self._select_target(roc_sub, pref) or random.choice(pref)
            ctx = {**context, "hit_rate_mult": context.get("hit_rate_mult", 1.0) * surprise_mult}
            result = self.resolver.resolve(roc_sub, target, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            self.units_in_combat_this_turn.add(roc_sub.unit_id)

        # ── 3. ROC COASTAL_MISSILE 攻擊 PLA 艦艇（Bug 6 修正）─────────
        for roc_cm in self.roc_units:
            if roc_cm.unit_type != UnitType.COASTAL_MISSILE:
                continue
            if not roc_cm.is_combat_effective or roc_cm.primary_weapon_depleted:
                continue
            if surprise_mult == 0.0:
                continue
            in_range = self._filter_range(roc_cm, pla_all_naval)
            if not in_range:
                continue
            # 優先打運輸群（matchup_matrix 乘數最高）
            cm_pref = [u for u in in_range if u in pla_transports] or in_range
            target = self._select_target(roc_cm, cm_pref) or random.choice(cm_pref)
            ctx = {**context, "hit_rate_mult": context.get("hit_rate_mult", 1.0) * surprise_mult}
            result = self.resolver.resolve(roc_cm, target, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            self.units_in_combat_this_turn.add(roc_cm.unit_id)

        # ── 4. PLA NAVAL_STRIKE 攻擊 ROC 艦艇 ───────────────────────
        for pla_ns in pla_combat_ships:
            if pla_ns.unit_type != UnitType.NAVAL_STRIKE:
                continue
            if not pla_ns.is_combat_effective:
                continue
            # 只用反艦飛彈打艦艇（cruise_missile 是對地武器）
            if pla_ns.weapon_stocks.get("anti_ship_missile", 0.0) <= 0:
                continue
            in_range = self._filter_range(pla_ns, roc_naval_targets)
            if not in_range:
                continue
            target = self._select_target(pla_ns, in_range) or random.choice(in_range)
            result = self.resolver.resolve(pla_ns, target, context)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            self.units_in_combat_this_turn.add(pla_ns.unit_id)

        # ── 5. PLA SUBMARINE 攻擊 ROC 水面/潛艦 ─────────────────────
        roc_surface = [u for u in roc_naval_targets
                       if u.unit_type in (UnitType.NAVAL, UnitType.SUBMARINE)]
        for pla_sub in pla_combat_ships:
            if pla_sub.unit_type != UnitType.SUBMARINE:
                continue
            if not pla_sub.is_combat_effective or pla_sub.primary_weapon_depleted:
                continue
            in_range = self._filter_range(pla_sub, roc_surface)
            if not in_range:
                continue
            target = self._select_target(pla_sub, in_range) or random.choice(in_range)
            result = self.resolver.resolve(pla_sub, target, context)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
            self.units_in_combat_this_turn.add(pla_sub.unit_id)

        # ── 6. PLA CARRIER_GROUP 航母群出擊加成（被動，存入 engine）──
        self._carrier_sortie_bonus = 0.0
        for pla_cg in pla_combat_ships:
            if pla_cg.unit_type != UnitType.CARRIER_GROUP or not pla_cg.is_combat_effective:
                continue
            cfg = self._get_pla_unit_config(pla_cg)
            self._carrier_sortie_bonus += cfg.get("sortie_rate_bonus", 0.0)

        # ── 7. PLA MINESWEEPER 清除灘頭地雷 ─────────────────────────
        for pla_ms in pla_combat_ships:
            if pla_ms.unit_type != UnitType.MINESWEEPER or not pla_ms.is_combat_effective:
                continue
            for terrain in self.terrains.values():
                if terrain.terrain_type == "BEACH" and terrain.mine_density > 0:
                    terrain.mine_density = max(0, terrain.mine_density - 5)
            self.units_in_combat_this_turn.add(pla_ms.unit_id)

        # ── 8. PLA 艦砲對陸（Naval Gunfire Support）─────────────────
        # 當 transport 在搶灘或卸載時，近岸支援艦群對登陸區地面目標射擊
        ngs_cfg = self.config.get("naval_gunfire_support", {})
        if ngs_cfg.get("enabled", True):
            ngs_dmg_range = ngs_cfg.get("damage_per_turn", [0.015, 0.040])
            beachhead_regions = {
                u.region for u in self.pla_units
                if u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
                and u.is_active
                and u.landing_phase in (LandingPhase.BEACH_ASSAULT, LandingPhase.CONSOLIDATING)
            }
            if beachhead_regions:
                for pla_ns in pla_combat_ships:
                    if pla_ns.unit_type != UnitType.NAVAL_SUPPORT:
                        continue
                    if not pla_ns.is_combat_effective:
                        continue
                    roc_gnd = [
                        u for u in self.roc_units
                        if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY)
                        and u.is_combat_effective
                        and u.region in beachhead_regions
                    ]
                    if not roc_gnd:
                        continue
                    target = self._select_target(pla_ns, roc_gnd) or random.choice(roc_gnd)
                    dmg = random.uniform(ngs_dmg_range[0], ngs_dmg_range[1])
                    target.take_damage(dmg)
                    self.combat_log.append({
                        "combat_type": "NAVAL_GUNFIRE_SUPPORT",
                        "turn": self.turn,
                        "attacker_id": pla_ns.unit_id,
                        "defender_id": target.unit_id,
                        "attacker_damage": 0.0,
                        "defender_damage": dmg,
                        "summary": f"艦砲對陸: {pla_ns.name} → {target.name} | 損傷 {dmg*100:.1f}%",
                    })

        # ── 9. ROC NAVAL_MINELAYER 佈雷（原有邏輯保留）─────────────
        for roc_ml in self.roc_units:
            if roc_ml.unit_type != UnitType.NAVAL_MINELAYER or not roc_ml.is_combat_effective:
                continue
            if roc_ml.primary_weapon_depleted:
                continue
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
        # 航母群加成（由 _execute_naval_phase 計算後存入 self._carrier_sortie_bonus）
        sortie_rate = min(1.0, sortie_rate + self._carrier_sortie_bonus)
        weather_mods = context.get("weather_mods", {})
        air_sortie_mult = weather_mods.get("air_sortie_mult", 1.0)
        # 事件效果：機場被打/電網被炸等影響 ROC 出擊率
        event_effects = context.get("event_effects", {})
        sortie_rate *= event_effects.get("roc_air_sortie_mult", 1.0)
        # 燃油儲備不足時空軍出擊率衰減
        sortie_rate *= self._get_fuel_air_mult()

        # ROC air defense vs PLA air
        # roc_air_defense_strength_mult 透過 _sync_event_to_modifiers 合入 USSupportModifier
        for roc_ad in [u for u in self.roc_units
                       if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective]:
            pla_air = [u for u in self.pla_units
                       if u.unit_type == UnitType.AIR and u.is_combat_effective]
            if pla_air:
                target = self._select_target(roc_ad, pla_air) or random.choice(pla_air)
                result = self.resolver.resolve(roc_ad, target, context)
                _rd = result.to_dict()
                self.combat_log.append(_rd)
                self._turn_combat_log.append(_rd)
            self._consume_ammo(roc_ad)

        # PLA air-to-ground strikes（相位感知目標優先順序）
        # 確認登陸狀態
        landing_regions = {
            u.region for u in self.pla_units
            if u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
            and u.is_active
            and u.landing_phase in (LandingPhase.AT_SEA, LandingPhase.BEACH_ASSAULT)
        }
        established_regions = {
            u.region for u in self.pla_units
            if self._is_on_island(u) and u.landing_phase == LandingPhase.ESTABLISHED
        }
        ad_suppression = sum(
            1 for u in self.roc_units
            if u.unit_type == UnitType.AIR_DEFENSE and u.is_combat_effective
        ) * 0.15

        for pla_air in [u for u in self.pla_units
                        if u.unit_type == UnitType.AIR and u.is_combat_effective]:
            if random.random() > sortie_rate * air_sortie_mult:
                continue

            # ── 登陸前：優先打登陸區地面守備（軟化灘頭）──
            if landing_regions:
                priority = [
                    u for u in self.roc_units
                    if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY)
                    and u.is_combat_effective
                    and u.region in landing_regions
                ]
                fallback = [
                    u for u in self.roc_units
                    if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY,
                                       UnitType.AIR_DEFENSE)
                    and u.is_combat_effective
                ]
                roc_ground = priority or fallback

            # ── 登陸後：優先打 ROC 砲兵（反砲兵），其次裝甲（反坦克）──
            elif established_regions:
                priority = [
                    u for u in self.roc_units
                    if u.unit_type == UnitType.ARTILLERY and u.is_combat_effective
                ]
                fallback = [
                    u for u in self.roc_units
                    if u.unit_type in (UnitType.ARMORED, UnitType.GROUND, UnitType.AIR_DEFENSE)
                    and u.is_combat_effective
                ]
                roc_ground = priority or fallback

            # ── 無明確登陸行動：一般對地支援 ──
            else:
                roc_ground = [
                    u for u in self.roc_units
                    if u.unit_type in (UnitType.GROUND, UnitType.ARMORED, UnitType.ARTILLERY,
                                       UnitType.AIR_DEFENSE)
                    and u.is_combat_effective
                ]

            if not roc_ground:
                continue

            target = self._select_target(pla_air, roc_ground) or random.choice(roc_ground)
            ctx = {**context, "air_defense_suppression": min(0.8, ad_suppression)}
            result = self.resolver.resolve(pla_air, target, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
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
            season_mods = self._get_season_modifiers()
            ctx = {
                **context,
                "mine_density": beach_terrain.mine_density if beach_terrain else 0,
                "consolidation_turns": pla_amph.turns_in_combat,
                "landing_difficulty_mult": season_mods.get("landing_difficulty_mult", 1.0),
            }
            result = self.resolver.resolve(pla_amph, defender, ctx)
            _rd = result.to_dict()
            self.combat_log.append(_rd)
            self._turn_combat_log.append(_rd)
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
        """島上地面戰由節點圖（GroundCombatEngine）唯一權威解算，見 _sync_ground_step。

        【雙重解算修正】原本此處有一個 PLA-vs-ROC 單位對戰迴圈，與節點圖各自裁決
        同一場地面戰、各扣一次血（且只扣 PLA、不扣 ROC，造成 PLA 不對稱過度損耗），
        已移除。Unit 層退化為兵力帳本，由 _sync_ground_step 把節點圖的雙方傷亡寫回。
        此處僅保留節點圖管不到的「砲兵跨層支援」。
        """
        # ROC 砲兵射擊（使用細緻 sub-region 鄰接圖，精確計算射程覆蓋）
        for roc_arty in [u for u in self.roc_units
                         if u.unit_type == UnitType.ARTILLERY and u.is_combat_effective]:
            arty_reach = {roc_arty.region} | self._get_adjacent_regions(roc_arty)
            pla_targets = [
                u for u in self.pla_units
                if u.is_combat_effective
                and self._is_on_island(u)
                and u.unit_type != UnitType.MISSILE
                and u.region in arty_reach
            ]
            if pla_targets:
                target = self._select_target(roc_arty, pla_targets) or random.choice(pla_targets)
                result = self.resolver.resolve(roc_arty, target, context)
                _rd = result.to_dict()
                self.combat_log.append(_rd)
                self._turn_combat_log.append(_rd)
            self._consume_ammo(roc_arty)

    # ── Ground Combat Bridge ──────────────────────────────────────────────

    def _get_ground_doctrine(self) -> str:
        """把 PLA 戰略對應到地面推進 doctrine。"""
        strategy = getattr(getattr(self.scenario, "pla_initial", None), "strategy", "")
        val = strategy.value if hasattr(strategy, "value") else str(strategy)
        return {
            "DECAPITATION": "CAPITAL_RUSH",
            "LIGHTNING":    "CAPITAL_RUSH",
            "BLOCKADE":     "BROAD_FRONT",
            "COMBINED":     "BROAD_FRONT",
        }.get(val, "BROAD_FRONT")

    def _ensure_ground_engine(self) -> bool:
        """首次有 ESTABLISHED 地面部隊時，初始化 GroundCombatEngine（只做一次）。"""
        if self._ground_engine is not None:
            return True

        _ground_types = (UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS,
                         UnitType.ARTILLERY, UnitType.ROCKET_ARTILLERY)
        established = [u for u in self.pla_units
                       if u.landing_phase == LandingPhase.ESTABLISHED
                       and u.unit_type in _ground_types and u.is_active]
        if not established:
            return False

        from backend.core.ground_combat import GroundCombatEngine

        # PLA unit.region（NORTH/SOUTH/EAST/CENTRAL）→ 地面引擎灘頭節點 ID
        _REGION_TO_BEACHES: dict[str, list[str]] = {
            "NORTH":   ["BEACH_JINSHAN", "BEACH_BALI_TAMSUI", "BEACH_TAOYUAN"],
            "CENTRAL": ["BEACH_TAOYUAN", "BEACH_HSINCHU", "BEACH_TAICHUNG"],
            "SOUTH":   ["BEACH_TAINAN", "BEACH_JIALUTANG", "BEACH_HENGCHUN"],
            "EAST":    ["BEACH_YILAN_ZHUANGWEI", "BEACH_QIXINGTAN"],
        }
        raw_regions = {u.region for u in established}
        beach_set: set[str] = set()
        for r in raw_regions:
            mapped = _REGION_TO_BEACHES.get(r)
            if mapped:
                beach_set.update(mapped)
            else:
                beach_set.add(r)  # fallback：直接當節點 ID 使用
        beaches = list(beach_set)

        scale = self._ground_str_scale
        total_atk = sum(u.effective_strength for u in established) * scale
        # 每個灘頭分配等份兵力（total_atk 是全體）
        per_beach_atk = total_atk / max(len(beaches), 1)

        roc_ground = [u for u in self.roc_units
                      if u.unit_type in (UnitType.GROUND, UnitType.ARMORED) and u.is_active]
        roc_str = sum(u.effective_strength for u in roc_ground)
        # defender_strength_mult 以 ROC 地面殘餘戰力換算（1.0 = 歷史水準基線）
        def_mult = max(0.3, min(2.0, roc_str))

        scenario_dict = {
            "advance_doctrine":          self._get_ground_doctrine(),
            "landing_beaches":           beaches,
            "initial_landing_strength":  per_beach_atk,
            "defender_strength_mult":    def_mult,
            "reinforcement_rate":        5.0,
            "ground_max_turns":          self.max_turns,
        }
        self._ground_engine = GroundCombatEngine(scenario_dict, seed=self.seed + 1)
        # 初始登陸兵力已計入 initial_landing_strength，標記為「已注入節點圖」
        for u in established:
            u._fed_to_ground = True
        return True

    def _sync_ground_step(self):
        """地面推進 phase 後呼叫：驅動地面戰引擎一回合，把結果寫入 GameState。"""
        if not self._ensure_ground_engine():
            return

        # ── 把新登陸波次的兵力注入節點圖（讓 PLA 累積兵力能真正推進到台北）──────
        # 修正前：節點圖只在初始化時取一次兵力 + 固定抽象增援，與實際登陸波次脫節，
        # 導致 PLA 即使後續多波上岸，節點圖內兵力仍不足以攻佔首都節點（決定性勝 0%）。
        _gt = (UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS,
               UnitType.ROCKET_ARTILLERY)
        new_waves = [u for u in self.pla_units
                     if u.landing_phase == LandingPhase.ESTABLISHED
                     and u.unit_type in _gt and u.is_active
                     and not getattr(u, "_fed_to_ground", False)]
        if new_waves:
            add_str = sum(u.effective_strength for u in new_waves) * self._ground_str_scale
            self._ground_engine.add_attacker_reinforcement(add_str)
            for u in new_waves:
                u._fed_to_ground = True

        step = self._ground_engine.step()

        # 節點圖的地面戰役勝負（灘頭降級後由此判定地面勝負；None 表示尚未分曉）
        self._ground_victory = step.get("victory")

        # ── GameState 更新 ────────────────────────────────────────────────
        self._game_state.node_controls     = step["node_controls"]
        self._game_state.node_supply_status = {
            nid: info["atk_supplied"]
            for nid, info in step["node_supply"].items()
        }
        self._game_state.ground_events = step["new_events"]

        # ── 把節點圖的雙方傷亡（每回合增量）反映回 Unit strength ──────────────
        # 節點圖回傳累計傷亡，取增量避免每回合重複套用（複利重扣）。
        # 相對損失比例 = 增量 /（該方節點總戰力 + 增量），與 scale 無關，攻守通用。
        _ground_types = (UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS,
                         UnitType.ARTILLERY, UnitType.ROCKET_ARTILLERY)

        def _loss_ratio(delta: float, node_total: float) -> float:
            base = node_total + delta
            if base <= 0 or delta <= 0:
                return 0.0
            return min(0.30, delta / base)

        # 攻方（PLA 島上）
        atk_cas = step.get("attacker_casualties", 0.0)
        atk_delta = max(0.0, atk_cas - self._prev_ground_atk_cas)
        self._prev_ground_atk_cas = atk_cas
        pla_island = [u for u in self.pla_units
                      if u.landing_phase == LandingPhase.ESTABLISHED
                      and u.unit_type in _ground_types and u.is_active]
        if pla_island:
            ratio = _loss_ratio(atk_delta, step.get("attacker_strength_total", 0.0))
            if ratio > 0:
                for u in pla_island:
                    u.strength = max(0.05, u.strength * (1.0 - ratio))

        # 守方（ROC 地面）—— 雙重解算修正前漏扣，現由節點圖唯一權威寫回
        def_cas = step.get("defender_casualties", 0.0)
        def_delta = max(0.0, def_cas - self._prev_ground_def_cas)
        self._prev_ground_def_cas = def_cas
        roc_ground = [u for u in self.roc_units
                      if u.unit_type in (UnitType.GROUND, UnitType.ARMORED) and u.is_active]
        if roc_ground:
            ratio = _loss_ratio(def_delta, step.get("defender_strength_total", 0.0))
            if ratio > 0:
                for u in roc_ground:
                    u.strength = max(0.05, u.strength * (1.0 - ratio))

        # ── 更新 GameState 戰力快照 ───────────────────────────────────────
        self._game_state.pla_island_strength = sum(
            u.effective_strength for u in self.pla_units
            if u.landing_phase == LandingPhase.ESTABLISHED
            and u.unit_type in _ground_types and u.is_active
        )
        self._game_state.roc_total_strength = sum(
            u.effective_strength for u in self.roc_units if u.is_active
        )
        self._game_state.intel_quality = getattr(self.intel, "roc_quality", 1.0)
        self._game_state.day  = self.day
        self._game_state.turn = self.turn

    # ── End Ground Combat Bridge ──────────────────────────────────────────

    def _execute_retreat_phase(self, context: dict):
        """地面戰後撤退判斷：戰力或士氣低於閾值的部隊有機率離開戰場。
        參數來源：behavior_config.yaml → retreat 區段。
        僅對島上 PLA 地面部隊與 ROC 地面部隊生效；艦艇、飛彈不適用。"""
        rt = self.behavior_config.get("retreat", {})
        if not rt:
            return
        str_thr  = rt.get("strength_threshold",  0.25)
        mor_thr  = rt.get("morale_threshold",     0.20)
        prob     = rt.get("retreat_probability",  0.60)

        ground_types = (UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS, UnitType.ENGINEER)

        for u in self.roc_units + self.pla_units:
            if not u.is_active or u.is_destroyed:
                continue
            if u.unit_type not in ground_types:
                continue
            # PLA 需在島上才計算撤退；ROC 一律在島上
            if u.side == Side.PLA and not self._is_on_island(u):
                continue
            # 判斷是否達到撤退條件（兵力 OR 士氣低於閾值）
            if u.strength > str_thr and u.morale > mor_thr:
                continue
            if random.random() < prob:
                u.is_active = False
                self.events.append({
                    "turn": self.turn,
                    "type": "RETREAT",
                    "message": (f"{u.name} 撤退（戰力 {u.strength:.0%} / "
                                f"士氣 {u.morale:.0%}）"),
                })

    def _execute_mine_checks(self, context: dict):
        mine_factor = self._get_mine_surprise_factor()  # 奇襲時地雷反應遲緩
        for pla_unit in self.pla_units:
            if not pla_unit.is_active:
                continue
            if pla_unit.landing_phase != LandingPhase.BEACH_ASSAULT:
                continue
            # 優先使用 sub_region 精確灘頭 key（v2 地形）；fallback 為舊式 region_BEACH
            beach_key = getattr(pla_unit, "_beach_sub_region", None) or f"{pla_unit.region}_BEACH"
            terrain = self.terrains.get(beach_key)
            # 奇襲因子：降低地雷觸發機率（乘在 check_trigger 隨機值上）
            if terrain and random.random() < mine_factor and self.minefield_mgr.check_trigger(terrain, pla_unit):
                mine_result = self.minefield_mgr.trigger_mine(terrain, pla_unit)
                pla_unit.take_damage(mine_result["damage"])
                self.events.append({
                    "turn": self.turn, "type": "MINE",
                    "message": f"{pla_unit.name} 觸雷於 {beach_key}！損傷 {mine_result['damage']:.1%}"
                })

    def _spawn_landing_units(self, transport: Unit) -> list[Unit]:
        """依運輸群剩餘戰力從 landing_unit_templates 生成旅級登陸部隊。"""
        templates = self.oob_config.get("landing_unit_templates", [])
        strength = transport.strength
        t_type = transport.unit_type.value

        if strength >= 0.8:
            max_brigades = 3
        elif strength >= 0.5:
            max_brigades = 2
        elif strength >= 0.2:
            max_brigades = 1
        else:
            return []  # 損失慘重，無法卸載

        # 只剩1個旅時戰力打折
        strength_factor = 0.7 if max_brigades == 1 else 1.0

        spawned = []
        for tmpl in templates:
            if len(spawned) >= max_brigades:
                break
            if t_type not in tmpl.get("spawn_from", []):
                continue

            u = Unit(
                name=f"{tmpl['name']} (T{self.turn})",
                side=Side.PLA,
                unit_type=UnitType(tmpl["unit_type"]),
                echelon=Echelon(tmpl["echelon"]),
                region=transport.region,
                strength=tmpl.get("strength", 0.8) * strength_factor,
                firepower=tmpl.get("firepower", 0.7),
                defense=tmpl.get("defense", 0.5),
                morale=tmpl.get("morale", 0.85),
                ammo=1.0,
                landing_phase=LandingPhase.ESTABLISHED,
                latitude=transport.latitude,
                longitude=transport.longitude,
            )
            stocks = self.weapon_stocks_default.get(tmpl["unit_type"], {})
            u.weapon_stocks = {k: v for k, v in stocks.items() if isinstance(v, (int, float))}
            # 繼承運輸艦的灘頭 sub_region（供日誌與未來地圖路由使用）
            u._beach_sub_region = getattr(transport, "_beach_sub_region", None)
            spawned.append(u)

        return spawned

    def _advance_transported_units(self):
        consol_turns = self.strategy_params.get("amphibious", {}).get(
            "consolidation_turns_needed",
            self.amphi_cfg.get("consolidation_turns_needed", 3)
        )

        # ── 舊邏輯：requires_transport / is_airborne ──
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

        # ── 新邏輯：TRANSPORT_HEAVY / TRANSPORT_RORO 推進 + 登陸部隊生成 ──
        new_units: list[Unit] = []
        for pla_unit in list(self.pla_units):
            if not pla_unit.is_active:
                continue
            if pla_unit.unit_type not in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO):
                continue

            if pla_unit.landing_phase == LandingPhase.AT_SEA:
                # 使用獨立計數器，避免與 combat_resolver 的 turns_in_combat 衝突
                pla_unit._phase_turns = getattr(pla_unit, "_phase_turns", 0) + 1
                if pla_unit._phase_turns >= 2:
                    pla_unit.landing_phase = LandingPhase.BEACH_ASSAULT
                    pla_unit._phase_turns = 0
                    # 指派登陸灘頭 sub_region（根據 sea_approaches）
                    beaches = self._sea_approach_beaches.get(pla_unit.region, [])
                    if beaches:
                        import random as _rnd
                        pla_unit._beach_sub_region = _rnd.choice(beaches)
                    else:
                        pla_unit._beach_sub_region = None
                    beach_label = getattr(pla_unit, "_beach_sub_region", None) or pla_unit.region
                    self.events.append({
                        "turn": self.turn, "type": "PHASE_CHANGE",
                        "message": f"{pla_unit.name} 開始搶灘卸載（灘頭：{beach_label}）"
                    })

            elif pla_unit.landing_phase == LandingPhase.BEACH_ASSAULT:
                # 搶灘 3 回合後進入鞏固，同時生成登陸旅
                pla_unit._phase_turns = getattr(pla_unit, "_phase_turns", 0) + 1
                if pla_unit._phase_turns >= 3:
                    pla_unit.landing_phase = LandingPhase.CONSOLIDATING
                    pla_unit._phase_turns = 0
                    spawned = self._spawn_landing_units(pla_unit)
                    new_units.extend(spawned)
                    n = len(spawned)
                    self.events.append({
                        "turn": self.turn, "type": "LANDING_SPAWN",
                        "message": (
                            f"{pla_unit.name} 完成卸載，生成 {n} 個旅"
                            if n else f"{pla_unit.name} 損失過重，無法卸載部隊"
                        )
                    })
                    for u in spawned:
                        beach = getattr(u, "_beach_sub_region", None) or u.region
                        self.events.append({
                            "turn": self.turn, "type": "UNIT_SPAWN",
                            "message": f"  → {u.name} 於 {beach} 展開 (strength={u.strength:.2f})"
                        })

        # 把新生成的旅加入 pla_units（迴圈結束後才加，避免迭代器問題）
        self.pla_units.extend(new_units)

        # ── 後續波次（Follow-on Waves）────────────────────────────────────────
        # 參考：73集團軍兵力限制，海峽渡海能力，每次衰減代表損耗與對方持續攔截
        max_waves   = self.amphi_cfg.get("max_landing_waves", 2) + self._get_pla_leadership_wave_bonus()
        wave_gap    = self.amphi_cfg.get("follow_on_wave_interval", 8)   # 回合數
        str_factor  = self.amphi_cfg.get("follow_on_strength_factor", 0.60)

        for pla_unit in self.pla_units:
            if not pla_unit.is_active:
                continue
            if pla_unit.unit_type not in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO):
                continue
            if pla_unit.landing_phase != LandingPhase.CONSOLIDATING:
                continue

            waves_done = getattr(pla_unit, "_waves_completed", 1)  # 預設已完成1波
            if waves_done >= max_waves:
                continue  # 已達最大波次上限

            # 在 CONSOLIDATING 狀態等待 wave_gap 回合後出發第二波
            pla_unit._consol_turns = getattr(pla_unit, "_consol_turns", 0) + 1
            if pla_unit._consol_turns >= wave_gap:
                # 檢查運力是否還夠（strength < 0.2 等同沉沒）
                if pla_unit.strength < 0.20:
                    continue
                # 重設狀態，準備下一波
                pla_unit.strength *= str_factor
                pla_unit.landing_phase = LandingPhase.AT_SEA
                pla_unit._phase_turns = 0
                pla_unit._consol_turns = 0
                pla_unit._waves_completed = waves_done + 1
                self.events.append({
                    "turn": self.turn, "type": "FOLLOW_ON_WAVE",
                    "message": (
                        f"{pla_unit.name} 第 {waves_done + 1} 波次出發"
                        f"（運力 {pla_unit.strength:.2f}）"
                    )
                })

    def _end_of_turn_upkeep(self, context: dict):
        event_effects = context.get("event_effects", {})

        # 事件效果：彈藥補給乘數（影響被動消耗）與士氣乘數
        roc_ammo_mult  = event_effects.get("roc_ammo_supply_mult", 1.0)
        pla_supply_mult = event_effects.get("pla_supply_mult", 1.0)
        roc_morale_mult = event_effects.get("roc_morale_mult", 1.0)
        # pla_ammo_supply_today=0.0 → 本回合 PLA 彈藥補給被截斷
        pla_ammo_today  = event_effects.get("pla_ammo_supply_today", 1.0)

        # ── 補給因子計算 ────────────────────────────────────────────────────
        supply_cfg = self.config.get("supply", {})

        # ROC 補給因子：港口（基隆+高雄）× 0.6 + 機場（清泉崗）× 0.4
        port_hp_avg = (
            self.facility_manager.get_hp("port_keelung") +
            self.facility_manager.get_hp("port_kaohsiung")
        ) / 2.0
        airfield_hp = self.facility_manager.get_hp("airfield_ccg")
        roc_port_w  = supply_cfg.get("roc_port_weight", 0.60)
        roc_air_w   = supply_cfg.get("roc_airfield_weight", 0.40)
        roc_supply_factor = port_hp_avg * roc_port_w + airfield_hp * roc_air_w
        roc_base_resupply = supply_cfg.get("roc_base_resupply_rate", 0.010)
        roc_resupply_cap  = supply_cfg.get("roc_resupply_cap", 0.90)
        roc_resupply_amt  = roc_base_resupply * roc_supply_factor * roc_ammo_mult

        # PLA 補給因子：AT_SEA 運輸艦全值計入，CONSOLIDATING（灘頭卸載中）折半
        all_transports = [
            u for u in self.pla_units
            if u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)
        ]
        if all_transports:
            pla_transport_score = sum(
                1.0 if (u.is_active and not u.is_destroyed and u.landing_phase == LandingPhase.AT_SEA)
                else 0.5 if (u.is_active and not u.is_destroyed and u.landing_phase == LandingPhase.CONSOLIDATING)
                else 0.0
                for u in all_transports
            )
            pla_transport_factor = pla_transport_score / len(all_transports)
        else:
            pla_transport_factor = 0.0
        pla_base_resupply = supply_cfg.get("pla_base_resupply_rate", 0.008)
        pla_resupply_cap  = supply_cfg.get("pla_resupply_cap", 0.85)
        # pla_ammo_today=0 表示補給線被截斷（事件驅動）
        # 國際制裁額外削減 PLA 補給
        sanction_supply = self._get_sanction_supply_mult()
        pla_resupply_amt  = pla_base_resupply * pla_transport_factor * pla_supply_mult * pla_ammo_today * sanction_supply

        # 讀取補給行為控制旗標（from combat_config.yaml supply 區段）
        allow_combat_resupply = supply_cfg.get("combat_unit_resupply", False)  # 參戰部隊是否補給
        min_ammo_threshold    = supply_cfg.get("min_ammo_to_resupply", 0.0)    # 彈藥低於此值才補給

        for u in self.roc_units + self.pla_units:
            if not u.is_active or u.is_destroyed:
                continue

            in_combat = u.unit_id in self.units_in_combat_this_turn

            if not in_combat:
                # 彈藥被動消耗（ROC 受補給事件影響；PLA 受補給截斷影響）
                if u.side.value == "ROC":
                    effective_drain = self.passive_drain * (2.0 - roc_ammo_mult)
                else:
                    effective_drain = self.passive_drain * (2.0 - pla_supply_mult) * pla_ammo_today
                u.ammo = max(0, u.ammo - max(0, effective_drain))
                u.recover_morale()

            # ── 主動補給：依 combat_unit_resupply 與 min_ammo_to_resupply 控制 ──
            eligible = (not in_combat) or allow_combat_resupply
            if eligible and u.ammo <= (1.0 - min_ammo_threshold):
                if u.side.value == "ROC" and u.ammo < roc_resupply_cap:
                    u.ammo = min(roc_resupply_cap, u.ammo + roc_resupply_amt)
                    # weapon_stocks 也按比例補充（上限 1.0）
                    for wk in u.weapon_stocks:
                        u.weapon_stocks[wk] = min(1.0, u.weapon_stocks[wk] + roc_resupply_amt * 0.5)
                elif u.side.value == "PLA" and u.ammo < pla_resupply_cap:
                    # PLA 只對 ESTABLISHED 地面部隊補給（運輸艦本身不需要）
                    if u.unit_type not in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO):
                        u.ammo = min(pla_resupply_cap, u.ammo + pla_resupply_amt)
                        for wk in u.weapon_stocks:
                            u.weapon_stocks[wk] = min(1.0, u.weapon_stocks[wk] + pla_resupply_amt * 0.5)

            # roc_morale_mult 由 MoraleModifier 讀 event_effects 套用，不直接改 unit.morale

            if u.is_destroyed and u.is_active:
                u.is_active = False
                self.events.append({
                    "turn": self.turn, "type": "DESTROYED",
                    "message": f"{u.name} ({u.side.value}) 被殲滅"
                })

        # 設施：本回合打擊結果寫入，然後修復
        self.facility_manager.apply_strike_results(self._turn_combat_log, self.turn)
        self.facility_manager.tick_repair()

    # ── Weather ────────────────────────────────────────────────────────────

    def _resolve_weather(self) -> str:
        # 動態颱風路徑已在 _resolve_typhoon_path 設定天氣，此處只處理隨機天氣
        tp_cfg = getattr(self.scenario.events, "typhoon_path", None)
        if tp_cfg is not None and tp_cfg.enabled:
            # typhoon_path 模式：天氣由路徑系統管理；非颱風時正常隨機
            if self._typhoon_path_active:
                return self.current_weather  # 已由 _resolve_typhoon_path 設定
            # 颱風路徑未啟動時正常天氣變化
            weather = self.scenario.environment.weather_initial.value
            if self.turn > 1 and random.random() < 0.1:
                weather = random.choice(["CLEAR", "CLOUDY", "RAIN", "CLEAR", "CLEAR"])
            return weather

        # 原有隨機天氣邏輯
        weather = self.scenario.environment.weather_initial.value
        if self.turn > 1 and random.random() < 0.1:
            weather = random.choice(["CLEAR", "CLOUDY", "RAIN", "CLEAR", "CLEAR"])
        season_mods = self._get_season_modifiers()
        typhoon_scale = season_mods.get("typhoon_scale", 1.0)
        if (self.scenario.events.typhoon_probability > 0
                and random.random() < self.scenario.events.typhoon_probability * 0.05 * typhoon_scale):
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

        # ── 島上戰力：僅計算 PLA 已 ESTABLISHED 的地面部隊 ──────────────────
        _ground_types = (UnitType.GROUND, UnitType.ARMORED, UnitType.AMPHIBIOUS,
                         UnitType.ARTILLERY, UnitType.ROCKET_ARTILLERY)
        pla_island = [u for u in pla_alive
                      if u.unit_type in _ground_types
                      and u.landing_phase == LandingPhase.ESTABLISHED]
        pla_island_str  = sum(u.effective_strength for u in pla_island)
        pla_island_count = len(pla_island)

        roc_total_str = sum(u.effective_strength for u in roc_alive)

        # ── 1. 殲滅條件（annihilation）──────────────────────────────────────
        # PLA 以「島上地面部隊」計算，避免把艦艇/大陸部隊算進去
        ann = conditions.get("annihilation", {})
        if ann.get("enabled", True):
            threshold = ann.get("threshold", 0.10)
            # PLA 島上部隊已全數清除 → ROC 防禦成功
            if pla_island_count > 0 and pla_island_str < threshold:
                return {"outcome": "ROC_WIN", "reason": "PLA 島上部隊殲滅"}
            # ROC 全體戰力崩潰
            if roc_total_str < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 兵力殲滅"}

        # ── 2. 地面戰役勝負：由節點圖（持續地面戰）判定 ─────────────────────
        # 【灘頭降級】原本「首都淪陷(day5, 旅在NORTH)」「灘頭建立(day7)」是登陸即勝捷徑，
        # 會在持續地面戰開打前就終結戰役（專家審視最大偏差來源）。改由 GroundCombatEngine
        # 實質產出判定：攻方須真正打穿節點圖、攻佔台北節點 / 控制過半關鍵節點。
        gv = self._ground_victory
        if gv == "ATTACKER_CAPITAL":
            label = getattr(self._ground_engine, "victory_label", "首都淪陷")
            return {"outcome": "PLA_WIN", "reason": f"持續地面戰：PLA 攻佔首都節點（{label}）"}
        if gv == "ATTACKER_MAJOR":
            return {"outcome": "PLA_WIN", "reason": "持續地面戰：PLA 控制過半關鍵節點，實質勝利"}
        if gv == "DEFENDER_VICTORY":
            return {"outcome": "ROC_WIN", "reason": "持續地面戰：PLA 島上部隊瓦解，ROC 守住"}

        # ── 3. 灘頭建立 → 降級為「戰役階段轉換事件」（不再即勝）───────────────
        # 達標只代表進入持續地面戰役段，勝負交由上方節點圖判定。
        bh = conditions.get("beachhead_secured", {})
        if (bh.get("enabled", True) and not self._beachhead_phase_announced
                and self.day >= bh.get("min_days", 7)
                and pla_island_count >= bh.get("min_units", 3)
                and pla_island_str >= bh.get("min_strength", 1.50)):
            self._beachhead_phase_announced = True
            self.events.append({
                "turn": self.turn, "type": "PHASE_CHANGE",
                "message": (f"PLA 灘頭建立完成（{pla_island_count} 旅，戰力 {pla_island_str:.2f}），"
                            f"進入持續地面戰役段")
            })

        # ── 4. ROC 士氣崩潰（morale_collapse）──────────────────────────────
        mc = conditions.get("morale_collapse", {})
        if mc.get("enabled", True) and roc_alive:
            threshold = mc.get("threshold", 0.15)
            avg_morale = sum(u.morale for u in roc_alive) / len(roc_alive)
            if avg_morale < threshold:
                return {"outcome": "PLA_WIN", "reason": "ROC 士氣崩潰"}

        # ── 4. 補給崩潰（supply_collapse）──────────────────────────────────
        sc = conditions.get("supply_collapse", {})
        if sc.get("enabled", True):
            threshold = sc.get("threshold", 0.05)
            if roc_alive:
                avg_roc_ammo = sum(u.ammo for u in roc_alive) / len(roc_alive)
                if avg_roc_ammo < threshold:
                    return {"outcome": "PLA_WIN", "reason": "ROC 補給崩潰"}
            # PLA 補給崩潰（對稱條件）
            pla_threshold = sc.get("pla_threshold", threshold)
            if pla_alive:
                avg_pla_ammo = sum(u.ammo for u in pla_alive) / len(pla_alive)
                if avg_pla_ammo < pla_threshold:
                    return {"outcome": "ROC_WIN", "reason": "PLA 補給耗盡，無力維持作戰"}

        # ── 5. 封鎖民心崩潰（blockade_collapse）────────────────────────────
        # 僅在 BLOCKADE 策略下：封鎖時間夠長 + 足夠封鎖事件觸發 → 民心/經濟崩潰
        bc = conditions.get("blockade_collapse", {})
        pla_strategy = getattr(
            getattr(self.scenario, "pla_initial", None), "strategy", ""
        )
        pla_strategy_val = pla_strategy.value if hasattr(pla_strategy, "value") else str(pla_strategy)
        if bc.get("enabled", True) and pla_strategy_val == "BLOCKADE":
            min_days = bc.get("min_days", 30)
            req_events = bc.get("required_blockade_events", 2)
            blockade_cats = {"blockade", "social"}
            triggered_bc = sum(
                1 for eid in self.event_engine.triggered_ids
                if self.event_engine._event_defs.get(eid, {}).get("category") in blockade_cats
            )
            if self.day >= min_days and triggered_bc >= req_events:
                return {"outcome": "PLA_WIN",
                        "reason": f"封鎖 {self.day} 天，民心經濟崩潰（觸發 {triggered_bc} 項封鎖事件）"}

        # ── NEW 6a. 斬首政治崩潰（political_collapse）─────────────────────
        pc = conditions.get("political_collapse", {})
        if pc.get("enabled", True) and self._decap_political_collapse:
            return {
                "outcome": "POLITICAL_COLLAPSE",
                "reason": f"斬首作戰完成：指揮瓦解分數 {self._decap_disruption_score:.3f}，政治指揮鏈中斷"
            }

        # ── NEW 6b. 封鎖能源耗盡（economic_surrender）───────────────────
        es = conditions.get("economic_surrender", {})
        if es.get("enabled", True) and pla_strategy_val == "BLOCKADE":
            energy_threshold = es.get("energy_days_threshold", 0)
            morale_check = es.get("morale_check_threshold", 0.30)
            if self._energy_reserve_days <= energy_threshold and roc_alive:
                avg_morale = sum(u.morale for u in roc_alive) / len(roc_alive)
                if avg_morale < morale_check:
                    return {
                        "outcome": "ECONOMIC_SURRENDER",
                        "reason": f"能源耗盡（儲備 {self._energy_reserve_days:.1f} 天），政府接受停火談判"
                    }

        # ── NEW 6c. 核威懾停火（nuclear_coercion）────────────────────────
        nc = conditions.get("nuclear_coercion", {})
        if (nc.get("enabled", True) and self._nuclear_triggered
                and self._nuclear_ceasefire_countdown <= 0):
            pla_threshold = nc.get("pla_advantage_threshold", 0.50)
            if pla_island_str > 0:
                pla_total_str_check = sum(u.effective_strength for u in pla_alive if self._is_on_island(u))
                advantage = pla_total_str_check / max(0.01, roc_total_str)
            else:
                advantage = 0.0
            return {
                "outcome": "NUCLEAR_COERCION",
                "reason": f"核打擊後停火（PLA 島上優勢比 {advantage:.2f}）"
            }

        # ── 7. 南北對峙（north_south_stalemate）────────────────────────────
        # PLA 控制北部 + ROC 在南部仍有戰力 → 分治僵局
        ns = conditions.get("north_south_stalemate", {})
        if ns.get("enabled", True):
            pla_north_min = ns.get("pla_north_min_strength", 1.50)
            roc_south_min = ns.get("roc_south_min_strength", 0.80)
            min_days_ns   = ns.get("min_days", 14)
            north_region  = ns.get("pla_region", "NORTH")
            south_regions = ns.get("roc_regions", ["SOUTH", "CENTRAL"])

            pla_north_str = sum(u.effective_strength for u in pla_island
                                if u.region == north_region)
            roc_south_str = sum(u.effective_strength for u in roc_alive
                                if u.region in south_regions)
            if (self.day >= min_days_ns
                    and pla_north_str >= pla_north_min
                    and roc_south_str >= roc_south_min):
                return {"outcome": "STALEMATE",
                        "reason": f"南北對峙（PLA 北部戰力 {pla_north_str:.2f}，ROC 南部殘存 {roc_south_str:.2f}）"}

        # ── 8. 國際停火（international_ceasefire）────────────────────────
        # 聯合國停火壓力事件已觸發 → 自動判定停火，優先於一般談判停火
        ic = conditions.get("international_ceasefire", {})
        if ic.get("enabled", True):
            required_event = ic.get("required_event", "EVT_UN_CEASEFIRE")
            min_days_ic = ic.get("min_days", 28)
            if (self.day >= min_days_ic
                    and required_event in self.event_engine.triggered_ids):
                return {
                    "outcome": "INTERNATIONAL_CEASEFIRE",
                    "reason": f"聯合國停火壓力（第 {self.day} 天），第三方斡旋停火協議達成",
                }

        # ── 9. 雙方消耗後談判停火（stalemate）──────────────────────────────
        # 雙方彈藥均趨近耗盡，戰線膠著，觸發談判停火
        st = conditions.get("stalemate", {})
        if st.get("enabled", True):
            st_ammo_thresh   = st.get("ammo_threshold",  0.15)   # 雙方平均彈藥低於此值
            st_min_days      = st.get("min_days",        10)     # 至少交戰天數
            st_outcome       = st.get("outcome",         "NEGOTIATED_CEASEFIRE")
            if self.day >= st_min_days:
                roc_avg_ammo = (sum(u.ammo for u in roc_alive) / len(roc_alive)
                                if roc_alive else 1.0)
                pla_alive_all = [u for u in self.pla_units if u.is_active and not u.is_destroyed]
                pla_avg_ammo = (sum(u.ammo for u in pla_alive_all) / len(pla_alive_all)
                                if pla_alive_all else 1.0)
                if roc_avg_ammo <= st_ammo_thresh and pla_avg_ammo <= st_ammo_thresh:
                    return {
                        "outcome": st_outcome,
                        "reason": (f"雙方彈藥耗盡（ROC {roc_avg_ammo:.1%} / "
                                   f"PLA {pla_avg_ammo:.1%}），談判停火"),
                    }

        # ── 9. 防禦成功（time_exhaustion）───────────────────────────────────
        # 以「PLA 島上戰力 vs ROC 總戰力」判斷，排除艦艇干擾
        te = conditions.get("time_exhaustion", {})
        if te.get("enabled", True):
            # 防禦成功的時限 = 戰役視窗（封鎖需撐 120 天才算守住，非固定 30 天）
            max_days = max(te.get("max_days", 30), self._campaign_max_days)
            ratio = te.get("roc_advantage_ratio", 0.5)
            # pla_island_str 為 0 代表從未登陸或已清除，ROC 防禦成功更明確
            if self.day >= max_days:
                if pla_island_str == 0 or roc_total_str > pla_island_str * (1.0 / ratio):
                    return {"outcome": "ROC_WIN", "reason": f"成功防禦 {self.day} 天"}

        return None

    # ── New Systems ────────────────────────────────────────────────────────

    def _haversine_km(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Haversine 公式計算兩點間距離（km）。"""
        import math
        R = 6371.0
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2) ** 2
             + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
             * math.sin(dlon / 2) ** 2)
        return R * 2 * math.asin(math.sqrt(max(0.0, a)))

    def _resolve_typhoon_path(self):
        """動態颱風路徑：移動颱風位置，計算各區影響，更新 EVT_TYPHOON_PERSIST。"""
        import math
        tp_cfg = getattr(self.scenario.events, "typhoon_path", None)
        if tp_cfg is None or not tp_cfg.enabled:
            return

        # 已消散，不再觸發
        if self._typhoon_path_done:
            return

        # 尚未到達觸發天
        trigger_turn = tp_cfg.trigger_day * self.turns_per_day
        if self.turn < trigger_turn:
            return

        # 首次觸發：初始化颱風
        if not self._typhoon_path_active and self._typhoon_turns_remaining == 0:
            self._typhoon_path_active = True
            self._typhoon_center = (tp_cfg.entry_lat, tp_cfg.entry_lon)
            self._typhoon_turns_remaining = tp_cfg.duration_days * self.turns_per_day
            self._typhoon_intensity = tp_cfg.intensity
            self._typhoon_radius_km = tp_cfg.radius_km
            rad = math.radians(tp_cfg.direction_deg)
            km_per_deg_lat = 111.0
            km_per_deg_lon = 111.0 * math.cos(math.radians(tp_cfg.entry_lat))
            spd = tp_cfg.speed_km_per_turn
            # 0°=北(lat+), 90°=東(lon+), 180°=南(lat-), 270°=西(lon-)
            self._typhoon_dlat = spd * math.cos(rad) / km_per_deg_lat
            self._typhoon_dlon = spd * math.sin(rad) / km_per_deg_lon
            self.events.append({
                "turn": self.turn, "type": "TYPHOON_PATH",
                "message": (f"颱風生成：({tp_cfg.entry_lat:.1f}°N, {tp_cfg.entry_lon:.1f}°E) "
                            f"→ 方向 {tp_cfg.direction_deg}° 速度 {spd:.0f}km/回合 "
                            f"強度 {tp_cfg.intensity:.1f} 半徑 {tp_cfg.radius_km:.0f}km")
            })

        # 颱風消散
        if self._typhoon_turns_remaining <= 0:
            if self._typhoon_path_active:
                self._typhoon_path_active = False
                self._typhoon_path_done = True
                self._typhoon_regional_factors = {}
                self.event_engine.active_effects.pop("EVT_TYPHOON_PERSIST", None)
                self.events.append({"turn": self.turn, "type": "TYPHOON_PATH", "message": "颱風消散"})
            return

        # 移動颱風位置
        lat, lon = self._typhoon_center
        lat += self._typhoon_dlat
        lon += self._typhoon_dlon
        self._typhoon_center = (lat, lon)
        self._typhoon_turns_remaining -= 1

        # 計算各區影響
        tp_params = self.config.get("typhoon_path", {})
        region_centers = tp_params.get("region_centers", {})
        _default_centers = {
            "NORTH": [25.1, 121.5], "SOUTH": [22.7, 120.3],
            "EAST": [23.8, 121.6], "CENTRAL": [24.1, 120.7], "ISLANDS": [23.6, 119.6],
        }
        centers = {**_default_centers, **region_centers}

        self._typhoon_regional_factors = {}
        for region, rc in centers.items():
            dist = self._haversine_km(lat, lon, rc[0], rc[1])
            raw_factor = max(0.0, 1.0 - dist / self._typhoon_radius_km)
            factor = round(raw_factor * self._typhoon_intensity, 3)
            self._typhoon_regional_factors[region] = factor

        factors = list(self._typhoon_regional_factors.values())
        max_factor = max(factors) if factors else 0.0

        eff = tp_params.get("effects", {})
        hit_rate_coeff = eff.get("hit_rate_coeff", 0.70)
        air_sortie_coeff = eff.get("air_sortie_coeff", 1.00)
        naval_eff_coeff = eff.get("naval_effectiveness_coeff", 0.80)
        movement_coeff = eff.get("movement_coeff", 0.85)
        landing_coeff = eff.get("landing_difficulty_coeff", 2.0)

        if max_factor > 0.05:
            f = max_factor
            self.current_weather = "TYPHOON"
            self.event_engine.active_effects["EVT_TYPHOON_PERSIST"] = ActiveEffect(
                event_id="EVT_TYPHOON_PERSIST",
                name=f"動態颱風（最大強度因子 {f:.2f}）",
                category="environment",
                effects={
                    "hit_rate_mult": round(1.0 - hit_rate_coeff * f, 3),
                    "air_sortie_mult": round(max(0.0, 1.0 - air_sortie_coeff * f), 3),
                    "naval_effectiveness": round(1.0 - naval_eff_coeff * f, 3),
                    "movement_mult": round(1.0 - movement_coeff * f, 3),
                    "landing_difficulty": round(1.0 + landing_coeff * f * f, 3),
                    "typhoon_intensity_factor": f,
                },
                remaining_turns=2,
                triggered_turn=self.turn,
            )
            affected = {r: v for r, v in self._typhoon_regional_factors.items() if v > 0.05}
            self.events.append({
                "turn": self.turn, "type": "TYPHOON_PATH",
                "message": (f"颱風位置 ({lat:.1f}°N, {lon:.1f}°E) "
                            f"影響區域: {', '.join(f'{r}={v:.2f}' for r, v in affected.items())}")
            })
        else:
            self.event_engine.active_effects.pop("EVT_TYPHOON_PERSIST", None)

    def _execute_decapitation_phase(self, context: dict):
        """斬首作戰三階段邏輯（僅 strategy=DECAPITATION 時生效）。"""
        pla_strategy = getattr(self.scenario.pla_initial, "strategy", None)
        if not pla_strategy or pla_strategy.value != "DECAPITATION":
            return

        # 已完成政治崩潰，不重複觸發
        if self._decap_political_collapse:
            return

        decap_scene = getattr(self.scenario.pla_initial, "decapitation", None)
        dp = self.config.get("decapitation", {})
        p1 = dp.get("phase1", {})
        p2 = dp.get("phase2", {})
        p3 = dp.get("phase3", {})

        phase1_dur = (decap_scene.phase1_duration if decap_scene else 2) * self.turns_per_day
        phase2_dur = (decap_scene.phase2_duration if decap_scene else 4) * self.turns_per_day

        # ── 第一階段：EW 電子壓制 ─────────────────────────────────────────
        if self.turn <= phase1_dur:
            self._decap_phase = 1
            if not self._decap_ew_success:
                roc_intel = self.scenario.roc_preparation.intelligence.quality
                base_p = p1.get("base_success_prob", 0.60)
                pen = p1.get("roc_intel_penalty_coeff", 0.30)
                p_per_turn = max(0.05, base_p - roc_intel * pen) / max(1, self.turns_per_day)
                if random.random() < p_per_turn:
                    self._decap_ew_success = True
                    dur_range = p1.get("suppression_duration_turns", [6, 10])
                    self._decap_ew_remaining_turns = random.randint(dur_range[0], dur_range[1])
                    ad_suppressed = p1.get("ad_hit_rate_suppressed", 0.30)
                    self.event_engine.active_effects["DECAP_EW"] = ActiveEffect(
                        event_id="DECAP_EW",
                        name="EW電子壓制（斬首第一階段）",
                        category="decapitation",
                        effects={"roc_hit_rate_mult": ad_suppressed},
                        remaining_turns=self._decap_ew_remaining_turns,
                        triggered_turn=self.turn,
                    )
                    self.events.append({
                        "turn": self.turn, "type": "DECAPITATION",
                        "message": (f"EW壓制成功！ROC防空命中率 → {ad_suppressed*100:.0f}%，"
                                    f"持續 {self._decap_ew_remaining_turns} 回合"),
                    })

        # ── 第二階段：精確政治打擊 ────────────────────────────────────────
        elif self.turn <= phase1_dur + phase2_dur:
            self._decap_phase = 2
            fail_p = p2.get("strike_failure_prob", 0.20)
            if random.random() > fail_p:
                s_min = p2.get("disruption_per_strike_min", 0.08)
                s_max = p2.get("disruption_per_strike_max", 0.18)
                roc_lead = getattr(self.scenario.roc_preparation, "leadership", None)
                roc_lead_val = roc_lead.value if roc_lead else "MODERATE"
                backup_p = p2.get("strong_leadership_backup_prob", 0.70)
                if roc_lead_val == "STRONG" and random.random() < backup_p:
                    s_min *= 0.30
                    s_max *= 0.30
                elif roc_lead_val == "WEAK":
                    s_min = min(1.0, s_min * 1.50)
                    s_max = min(1.0, s_max * 1.50)
                gain = random.uniform(s_min, s_max)
                self._decap_disruption_score = min(1.0, self._decap_disruption_score + gain)
                if self.turn % self.turns_per_day == 1:
                    self.events.append({
                        "turn": self.turn, "type": "DECAPITATION",
                        "message": (f"精確政治打擊：指揮瓦解 +{gain:.3f} → "
                                    f"{self._decap_disruption_score:.3f}"),
                    })

        # ── 第三階段：特種部隊插入 ────────────────────────────────────────
        else:
            self._decap_phase = 3
            threshold = p3.get("disruption_threshold",
                               (decap_scene.disruption_threshold if decap_scene else 0.75))
            if not self._decap_sf_inserted:
                # 颱風期間直升機停飛：僅當颱風強度 >= helicopter_min_intensity_factor 才封鎖
                heli_blocked = p3.get("helicopter_blocked_by_typhoon", True)
                heli_min_intensity = self.config.get("typhoon_path", {}).get(
                    "helicopter_min_intensity_factor", 0.4
                )
                typhoon_too_strong = (
                    self.current_weather == "TYPHOON"
                    and self._typhoon_intensity >= heli_min_intensity
                )
                if heli_blocked and typhoon_too_strong:
                    self.events.append({
                        "turn": self.turn, "type": "DECAPITATION",
                        "message": f"颱風強度 {self._typhoon_intensity:.2f} ≥ {heli_min_intensity}，直升機停飛，特種部隊插入延遲",
                    })
                    return
                # ROC 預備役攔截
                if self.scenario.roc_preparation.reserve_mobilized:
                    intercept_p = p3.get("reserve_intercept_prob", 0.40)
                    if random.random() < intercept_p:
                        if random.random() < 0.30:
                            self._decap_disruption_score = 0.0
                            self.events.append({
                                "turn": self.turn, "type": "DECAPITATION",
                                "message": "特種部隊被ROC預備役攔截消滅，斬首作戰重置",
                            })
                        return
                sf_p = p3.get("sf_insertion_prob_per_turn",
                              (decap_scene.sf_insertion_prob_per_turn if decap_scene else 0.25))
                if random.random() < sf_p:
                    self._decap_sf_inserted = True
                    self._decap_sf_foothold_turns = 0
                    self.events.append({
                        "turn": self.turn, "type": "DECAPITATION",
                        "message": "特種部隊成功插入目標區域，建立據點中...",
                    })
            else:
                foothold_needed = p3.get("foothold_required_turns", 2)
                self._decap_sf_foothold_turns += 1
                if (self._decap_sf_foothold_turns >= foothold_needed
                        and self._decap_disruption_score >= threshold):
                    self._decap_political_collapse = True
                    self.events.append({
                        "turn": self.turn, "type": "DECAPITATION",
                        "message": (f"斬首作戰完成！指揮瓦解 {self._decap_disruption_score:.3f} "
                                    f">= {threshold}，政治指揮鏈中斷"),
                    })

    def _execute_blockade_energy(self, context: dict):
        """封鎖能源系統：每回合依封鎖效能消耗能源，施加臨界值效果。"""
        pla_strategy = getattr(self.scenario.pla_initial, "strategy", None)
        if not pla_strategy or pla_strategy.value != "BLOCKADE":
            return

        # 初始化
        if not self._energy_initialized:
            self._energy_initialized = True
            blockade_cfg = getattr(self.scenario.third_party, "blockade", None)
            self._energy_reserve_days = float(
                blockade_cfg.energy_reserve_days if blockade_cfg else 30
            )
            self._economic_surrender = False

        if self._economic_surrender:
            return

        ep = self.config.get("blockade_energy", {})
        us_active = context.get("us_active", False)
        us_level = self.scenario.third_party.us_japan_support.level.value
        us_relief_map = ep.get("us_relief_factor", {})
        us_relief = us_relief_map.get(us_level, 0.0) if us_active else 0.0

        pla_naval_types = (UnitType.NAVAL, UnitType.NAVAL_STRIKE, UnitType.CARRIER_GROUP)
        roc_naval_types = (UnitType.NAVAL, UnitType.SUBMARINE, UnitType.COASTAL_MISSILE)
        pla_naval_str = sum(
            u.effective_strength for u in self.pla_units
            if u.is_active and u.unit_type in pla_naval_types
        )
        roc_naval_str = sum(
            u.effective_strength for u in self.roc_units
            if u.is_active and u.unit_type in roc_naval_types
        )
        ctrl = min(1.0, pla_naval_str * ep.get("control_per_naval_unit", 0.15))
        contest = min(1.0, roc_naval_str * ep.get("contestation_per_roc_naval", 0.12))
        effectiveness = max(0.0, ctrl - contest - us_relief)

        drain = ep.get("base_drain_rate", 1.0) * effectiveness
        self._energy_reserve_days = max(0.0, self._energy_reserve_days - drain)

        thresholds = ep.get("thresholds", {"warning": 20, "critical": 10, "severe": 5, "collapse": 0})
        md = ep.get("morale_drain", {"warning": 0.0, "critical": 0.005, "severe": 0.015, "collapse": 0.030})

        days = self._energy_reserve_days
        if days > thresholds.get("warning", 20):
            level, morale_drain = "normal", md.get("warning", 0.0)
        elif days > thresholds.get("critical", 10):
            level, morale_drain = "critical", md.get("critical", 0.005)
        elif days > thresholds.get("severe", 5):
            level, morale_drain = "severe", md.get("severe", 0.015)
        else:
            level, morale_drain = "collapse", md.get("collapse", 0.030)

        if morale_drain > 0:
            for u in self.roc_units:
                if u.is_active:
                    u.morale = max(0.0, u.morale - morale_drain)

        if level in ("severe", "collapse"):
            hit_pen = ep.get("hit_rate_penalty_severe", 0.90)
            self.event_engine.active_effects["ENERGY_CRITICAL"] = ActiveEffect(
                event_id="ENERGY_CRITICAL",
                name=f"能源短缺（儲備 {days:.1f} 天）",
                category="blockade",
                effects={"roc_hit_rate_mult": hit_pen},
                remaining_turns=2,
                triggered_turn=self.turn,
            )

        if self.turn % (self.turns_per_day * 2) == 0:
            self.events.append({
                "turn": self.turn, "type": "BLOCKADE_ENERGY",
                "message": (f"能源儲備 {days:.1f} 天（封鎖效能 {effectiveness:.2f}，"
                            f"等級: {level}，消耗 {drain:.2f} 天/回合）"),
            })

    def _execute_nuclear_option(self, context: dict):
        """核武選項：PLA 陷入絕境 + 美方大規模介入時，可能對航母實施核打擊。"""
        nuclear_scene = getattr(self.scenario.pla_initial, "nuclear", None)
        if not nuclear_scene or not nuclear_scene.allowed:
            return

        # 初始化：記錄 T1 全體 PLA 兵力作為基準
        if not self._nuclear_initialized:
            self._nuclear_initialized = True
            self._nuclear_triggered = False
            self._nuclear_ceasefire_countdown = 0
            self._pla_had_beachhead = False
            self._pla_island_strength_peak = 0.0
            # 記錄初始總兵力（含艦隊、地面、飛彈所有單位）
            self._pla_initial_total_strength = max(
                0.01, sum(u.strength for u in self.pla_units if u.is_active)
            )

        if self._nuclear_triggered:
            if self._nuclear_ceasefire_countdown > 0:
                self._nuclear_ceasefire_countdown -= 1
            return

        np_ = self.config.get("nuclear", {})
        trigger = np_.get("trigger", {})
        us_required = trigger.get("us_support_required", ["HEAVY", "DIRECT"])
        us_active = context.get("us_active", False)
        us_level = self.scenario.third_party.us_japan_support.level.value

        # ── 計算 PLA 島上已上岸建立的地面部隊存活兵力 ──
        _ground_types = (
            UnitType.GROUND, UnitType.ARMORED,
            UnitType.ARTILLERY, UnitType.ROCKET_ARTILLERY,
        )
        pla_island_strength = sum(
            u.strength for u in self.pla_units
            if u.is_active and not u.is_destroyed
            and u.unit_type in _ground_types
            and u.landing_phase == LandingPhase.ESTABLISHED
        )

        # 追蹤灘頭峰值：曾有 ≥ 2.0 強度（約 3 個旅）才算建立灘頭
        if pla_island_strength >= 0.8:
            self._pla_had_beachhead = True
        if pla_island_strength > self._pla_island_strength_peak:
            self._pla_island_strength_peak = pla_island_strength

        # 觸發條件（重新設計）：
        #   主條件：灘頭曾建立 AND 島上兵力 < 峰值×30%（正被反推殲滅）
        #   備用條件：全體兵力剩餘 < 55%（大規模海上損失）
        #   共同條件：美方 HEAVY/DIRECT 介入
        island_ratio = (
            pla_island_strength / self._pla_island_strength_peak
            if self._pla_island_strength_peak > 0.01 else 1.0
        )
        pla_current_total = sum(
            u.strength for u in self.pla_units if u.is_active and not u.is_destroyed
        )
        total_ratio = pla_current_total / self._pla_initial_total_strength

        island_collapse = (
            self._pla_had_beachhead
            and pla_island_strength < trigger.get("pla_island_strength_abs", 1.0)
            and island_ratio < trigger.get("pla_island_ratio", 0.30)
        )
        total_collapse = total_ratio < trigger.get(
            "pla_total_strength_ratio",
            nuclear_scene.trigger_pla_total_strength_ratio   # scenario 欄位作為 fallback
        )

        if not ((island_collapse or total_collapse) and us_active and us_level in us_required):
            return

        trigger_p = trigger.get("trigger_probability", nuclear_scene.trigger_probability)
        if random.random() > trigger_p / max(1, self.turns_per_day):
            return

        # 觸發核打擊
        self._nuclear_triggered = True
        consequences = np_.get("consequences", {})
        ceasefire_delay = consequences.get("ceasefire_delay_turns", 4)
        self._nuclear_ceasefire_countdown = ceasefire_delay

        # 升級制裁
        from backend.data.models.scenario import InternationalSanctions
        self.scenario.third_party.international_sanctions = InternationalSanctions.SEVERE

        strike = np_.get("strike", {})
        carrier = next(
            (u for u in self.roc_units if u.unit_type == UnitType.CARRIER_GROUP and u.is_active),
            None,
        )
        hit_p = strike.get("hit_probability", nuclear_scene.hit_probability)
        if random.random() < hit_p and carrier is not None:
            carrier.strength = 0.0
            carrier.is_active = False
            self.events.append({
                "turn": self.turn, "type": "NUCLEAR_STRIKE_HIT",
                "message": (f"核打擊命中 {carrier.name}！航母艦隊被摧毀，"
                            f"國際制裁→SEVERE，{ceasefire_delay} 回合後停火"),
            })
        else:
            miss_dmg_range = strike.get("miss_carrier_damage", None)
            if miss_dmg_range:
                dmg = random.uniform(miss_dmg_range[0], miss_dmg_range[1])
            else:
                dmg = nuclear_scene.carrier_hp_damage_on_miss  # scenario 欄位作為 fallback
            if carrier is not None:
                carrier.strength = max(0.0, carrier.strength - dmg)
            for u in self.roc_units:
                if u.is_active:
                    u.morale = min(1.0, u.morale + 0.05)
            self.events.append({
                "turn": self.turn, "type": "NUCLEAR_STRIKE_MISS",
                "message": (f"核打擊未命中（{'艦隊' if carrier is None else carrier.name}"
                            f"損傷 {dmg*100:.0f}%），國際社會譴責，制裁→SEVERE"),
            })

    def _snapshot_turn(self) -> dict:
        """每回合結束後存一份輕量快照，供前端地圖回放使用。"""
        units = []
        for u in self.roc_units + self.pla_units:
            lp = getattr(u, "landing_phase", None)
            units.append({
                "id":           u.unit_id,
                "name":         u.name,
                "side":         u.side.value,
                "unit_type":    u.unit_type.value,
                "region":       u.region,
                "sub_region":   getattr(u, "_beach_sub_region", None) or getattr(u, "_sub_region", None),
                "strength":     round(u.strength, 2),
                "morale":       round(u.morale, 2),
                "is_active":    u.is_active,
                "is_destroyed": u.is_destroyed,
                "landing_phase": lp.value if lp else None,
            })
        return {
            "turn": self.turn,
            "day":  self.day,
            "weather": self.current_weather,
            "units": units,
        }

    # ── Build result ───────────────────────────────────────────────────────

    def _build_result(self, outcome: dict) -> dict:
        roc_alive = [u for u in self.roc_units if u.is_active]
        pla_alive = [u for u in self.pla_units if u.is_active]

        # 地面戰引擎最終結果（若曾初始化）
        # finalize() 先依主模擬 outcome 調整節點，再取快照，確保敘事一致
        if self._ground_engine is not None:
            self._ground_engine.finalize(outcome["outcome"])
            ground_result = self._ground_engine._build_result()
        else:
            ground_result = None

        result = {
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
            "facility_status": self.facility_manager.get_status_summary(),
            "active_events": self.event_engine.get_active_summary(),
            "event_log": self.event_engine.event_log,
            "turn_snapshots": self.turn_snapshots,
        }

        if ground_result is not None:
            result["ground_combat"] = {
                "outcome":      ground_result["outcome"],
                "grade":        ground_result["grade"],
                "main_outcome": ground_result["main_outcome"],
                "territory":    ground_result["territory"],
                "objectives":   ground_result["objectives"],
                "casualties":   ground_result["casualties"],
                "key_events":   ground_result["key_events"],
                "node_states":  ground_result["node_states"],
                "turn_snapshots": ground_result["turn_snapshots"],
            }

        return result

    # ── RL Interface ────────────────────────────────────────────────────────

    # 15 個 PLA 作戰決策定義
    PLA_ACTIONS: dict = {
        0:  {"name": "優先打防空單位",    "priority_type": "AIR_DEFENSE"},
        1:  {"name": "優先打海軍艦隊",    "priority_type": "NAVAL"},
        2:  {"name": "優先打裝甲旅",      "priority_type": "ARMORED"},
        3:  {"name": "優先打砲兵",        "priority_type": "ARTILLERY"},
        4:  {"name": "分散攻擊全部",      "priority_type": "SPREAD"},
        5:  {"name": "正常節奏登陸",      "landing_speed": 1.0},
        6:  {"name": "加速強行登陸",      "landing_speed": 1.5},
        7:  {"name": "放慢登陸節奏",      "landing_speed": 0.5},
        8:  {"name": "突破北部灘頭",      "landing_region": "NORTH"},
        9:  {"name": "突破南部灘頭",      "landing_region": "SOUTH"},
        10: {"name": "受損單位後撤保存",  "retreat_damaged": True},
        11: {"name": "飽和攻擊單一目標",  "concentrate_fire": True},
        12: {"name": "壓制ROC後勤地面",   "priority_type": "GROUND"},
        13: {"name": "潛艦封鎖切斷增援",  "priority_type": "NAVAL"},
        14: {"name": "佯攻北部主攻南部",  "landing_region": "SOUTH", "priority_type": "ARMORED"},
    }

    def _apply_pla_action(self, action_id: int) -> None:
        """將 RL action 轉換為本回合的 PLA 行為旗標。每回合開頭呼叫。"""
        # 重置旗標
        self._pla_rl_priority = None
        self._pla_rl_concentrate_fire = False
        self._pla_rl_retreat_damaged = False
        self._pla_rl_landing_speed = 1.0
        self._pla_rl_landing_region = None

        action = self.PLA_ACTIONS.get(action_id, {})
        if "priority_type" in action:
            self._pla_rl_priority = action["priority_type"]
        if action.get("concentrate_fire"):
            self._pla_rl_concentrate_fire = True
        if action.get("retreat_damaged"):
            self._pla_rl_retreat_damaged = True
        if "landing_speed" in action:
            self._pla_rl_landing_speed = action["landing_speed"]
        if "landing_region" in action:
            self._pla_rl_landing_region = action["landing_region"]

    def _get_observation(self) -> dict:
        """回傳目前戰場狀態作為 RL 觀測向量（dict 形式）。"""
        def _str_by_type(units, *types):
            return sum(u.strength for u in units
                       if u.unit_type in types and u.is_active)

        roc_alive = [u for u in self.roc_units if u.is_active]
        pla_alive  = [u for u in self.pla_units  if u.is_active]

        pla_transports = [u for u in pla_alive
                          if u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO)]
        pla_ammo_avg = (sum(u.ammo for u in pla_alive) / len(pla_alive)) if pla_alive else 0.0

        # 地面戰節點摘要（僅在引擎初始化後才有意義）
        nc = self._game_state.node_controls  # {node_id: "ATTACKER"|"DEFENDER"|"NEUTRAL"}
        ns = self._game_state.node_supply_status  # {node_id: bool (atk_supplied)}
        if nc:
            total_nodes = len(nc)
            atk_nodes   = sum(1 for v in nc.values() if v == "ATTACKER")
            pla_node_pct = atk_nodes / total_nodes
            # 首都節點（台灣情境預設）是否淪陷
            capital_node = (self._ground_engine.victory_node
                            if self._ground_engine is not None else "NORTH_TAIPEI_BASIN")
            capital_captured = 1.0 if nc.get(capital_node) == "ATTACKER" else 0.0
            # 補給切斷節點比率（atk 佔領但 atk_supplied=False）
            supply_cut = sum(
                1 for nid, ctrl in nc.items()
                if ctrl == "ATTACKER" and not ns.get(nid, True)
            )
            supply_cut_ratio = supply_cut / max(atk_nodes, 1)
        else:
            pla_node_pct    = 0.0
            capital_captured = 0.0
            supply_cut_ratio = 0.0

        return {
            "turn":                 self.turn,
            "day":                  self.day,
            "roc_air_defense":      _str_by_type(roc_alive, UnitType.AIR_DEFENSE),
            "roc_naval":            _str_by_type(roc_alive, UnitType.NAVAL, UnitType.SUBMARINE),
            "roc_ground":           _str_by_type(roc_alive, UnitType.GROUND, UnitType.ARMORED),
            "roc_artillery":        _str_by_type(roc_alive, UnitType.ARTILLERY),
            "pla_naval_count":      len([u for u in pla_alive
                                         if u.unit_type in (UnitType.NAVAL, UnitType.NAVAL_STRIKE,
                                                            UnitType.CARRIER_GROUP)]),
            "pla_transport_count":  len(pla_transports),
            "beachhead":            1.0 if self._pla_had_beachhead else 0.0,
            "pla_ammo_avg":         round(pla_ammo_avg, 3),
            # 地面戰節點摘要（原 10 個觀測 + 4 個新增）
            "pla_node_pct":         round(pla_node_pct, 3),
            "capital_captured":     capital_captured,
            "supply_cut_ratio":     round(supply_cut_ratio, 3),
            "pla_island_strength":  round(self._game_state.pla_island_strength, 3),
        }

    def _calculate_pla_reward(self, outcome: Optional[dict]) -> float:
        """計算本回合 PLA agent 的 reward。"""
        reward = 0.05  # 每回合存活基礎分

        roc_alive  = [u for u in self.roc_units if u.is_active]
        pla_alive  = [u for u in self.pla_units  if u.is_active]
        cur_roc_str = sum(u.strength for u in roc_alive)
        cur_pla_str = sum(u.strength for u in pla_alive)

        # ROC 戰力下降 → PLA 得分
        reward += max(0.0, self._prev_roc_strength - cur_roc_str) * 1.5
        # PLA 戰力下降 → 扣分
        reward -= max(0.0, self._prev_pla_strength - cur_pla_str) * 1.0
        # 灘頭建立加分
        if self._pla_had_beachhead:
            reward += 0.3

        # 更新前一回合快照
        self._prev_roc_strength = cur_roc_str
        self._prev_pla_strength = cur_pla_str

        # 終局分
        if outcome:
            if "PLA" in outcome.get("outcome", ""):
                reward += 10.0
            elif "ROC" in outcome.get("outcome", ""):
                reward -= 5.0

        return round(reward, 4)

    def step(self, action_id: int) -> tuple[dict, float, bool, dict]:
        """RL step 介面：施加 PLA action → 執行一個回合 → 回傳 (obs, reward, done, info)。
        run() 完全不受影響，step() 僅供 RL 訓練使用。
        """
        if self.turn == 0:
            # 首次 step 初始化前一回合快照
            self._prev_roc_strength = sum(u.strength for u in self.roc_units if u.is_active)
            self._prev_pla_strength = sum(u.strength for u in self.pla_units  if u.is_active)

        if self.turn >= self.max_turns:
            obs = self._get_observation()
            return obs, 0.0, True, {"outcome": "MAX_TURNS"}

        # 施加 RL 決策
        self._apply_pla_action(action_id)

        # 執行一個回合
        self.turn += 1
        self.day = (self.turn - 1) // self.turns_per_day + 1
        self.units_in_combat_this_turn.clear()
        self._execute_turn()
        self.turn_snapshots.append(self._snapshot_turn())

        outcome = self._check_outcome()
        done = outcome is not None

        reward = self._calculate_pla_reward(outcome)
        obs    = self._get_observation()
        info   = {"outcome": outcome["outcome"] if outcome else None,
                  "day": self.day, "action_name": self.PLA_ACTIONS.get(action_id, {}).get("name", "")}

        if done:
            self.events.append({
                "turn": self.turn, "type": "END",
                "message": f"RL 模擬結束: {outcome['outcome']} - {outcome['reason']}"
            })

        return obs, reward, done, info

    # ── ROC RL Interface ─────────────────────────────────────────────────────

    # 15 個 ROC 作戰決策定義
    ROC_ACTIONS: dict = {
        0:  {"name": "優先打PLA運輸艦隊",    "priority_type": "TRANSPORT"},
        1:  {"name": "優先打PLA兩棲突擊部隊", "priority_type": "AMPHIBIOUS"},
        2:  {"name": "優先打PLA水面打擊群",   "priority_type": "NAVAL_STRIKE"},
        3:  {"name": "優先打PLA飛彈火箭砲",   "priority_type": "MISSILE"},
        4:  {"name": "分散攻擊全部目標",      "priority_type": "SPREAD"},
        5:  {"name": "裝甲旅北移增援",        "armor_region": "NORTH"},
        6:  {"name": "裝甲旅南移增援",        "armor_region": "SOUTH"},
        7:  {"name": "裝甲旅中部待命",        "armor_region": "CENTRAL"},
        8:  {"name": "收縮防線保存戰力",      "conservative": True},
        9:  {"name": "海軍主動出擊攔截",      "naval_aggressive": True},
        10: {"name": "海軍保守防禦不出港",    "naval_aggressive": False},
        11: {"name": "潛艦優先獵殺運輸艦",    "priority_type": "TRANSPORT", "sub_focus": True},
        12: {"name": "防空雷達全開主動攔截",   "ad_active": True},
        13: {"name": "防空靜默保存等待",      "ad_active": False},
        14: {"name": "緊急補給低戰力單位",    "resupply": True},
    }

    def _apply_roc_action(self, action_id: int) -> None:
        """將 RL action 轉換為本回合的 ROC 行為旗標。每回合開頭呼叫。"""
        # 重置旗標
        self._roc_rl_priority = None
        self._roc_rl_naval_aggressive = True
        self._roc_rl_ad_active = True
        self._roc_rl_armor_region = None
        self._roc_rl_resupply = False

        action = self.ROC_ACTIONS.get(action_id, {})
        if "priority_type" in action:
            self._roc_rl_priority = action["priority_type"]
        if "armor_region" in action:
            self._roc_rl_armor_region = action["armor_region"]
        if "naval_aggressive" in action:
            self._roc_rl_naval_aggressive = action["naval_aggressive"]
        if "ad_active" in action:
            self._roc_rl_ad_active = action["ad_active"]
        if action.get("resupply"):
            self._roc_rl_resupply = True
        # 收縮防線：關閉主動出擊，防空靜默
        if action.get("conservative"):
            self._roc_rl_naval_aggressive = False
            self._roc_rl_ad_active = False

    def _calculate_roc_reward(self, outcome: Optional[dict]) -> float:
        """計算本回合 ROC agent 的 reward（防禦方視角）。

        Reward 結構：
          +0.05  每回合存活基礎分（鼓勵撐久）
          +1.5   × PLA 總戰力下降量（造成傷害）
          +0.5   × PLA 運輸/兩棲單位被消滅數（優先截殺高價值目標）
          -1.0   × ROC 總戰力下降量（降低自身損傷）
          -0.3   灘頭已建立（每回合扣，鼓勵阻止登陸）
          +10.0  ROC 勝利終局獎勵
          -5.0   PLA 勝利終局懲罰
        """
        reward = 0.05  # 每回合存活基礎分

        roc_alive  = [u for u in self.roc_units if u.is_active]
        pla_alive  = [u for u in self.pla_units  if u.is_active]
        cur_roc_str = sum(u.strength for u in roc_alive)
        cur_pla_str = sum(u.strength for u in pla_alive)

        # PLA 戰力下降 → ROC 得分
        reward += max(0.0, self._prev_pla_strength - cur_pla_str) * 1.5
        # ROC 戰力下降 → 扣分
        reward -= max(0.0, self._prev_roc_strength - cur_roc_str) * 1.0

        # 高價值目標擊毀加分（運輸艦/兩棲部隊）
        pla_high_value_destroyed = sum(
            1 for u in self.pla_units
            if not u.is_active
            and u.unit_type in (UnitType.TRANSPORT_HEAVY, UnitType.TRANSPORT_RORO, UnitType.AMPHIBIOUS)
        )
        # 只在新增毀滅時加分（用 prev 快照避免重複計）
        prev_hv = getattr(self, "_prev_pla_hv_destroyed", 0)
        new_hv  = max(0, pla_high_value_destroyed - prev_hv)
        reward += new_hv * 0.5
        self._prev_pla_hv_destroyed = pla_high_value_destroyed

        # 灘頭已建立 → 每回合扣分（鼓勵阻止登陸）
        if self._pla_had_beachhead:
            reward -= 0.3

        # 更新前一回合快照
        self._prev_roc_strength = cur_roc_str
        self._prev_pla_strength = cur_pla_str

        # 終局分
        if outcome:
            if "ROC" in outcome.get("outcome", ""):
                reward += 10.0
            elif "PLA" in outcome.get("outcome", ""):
                reward -= 5.0

        return round(reward, 4)

    def step_roc(self, action_id: int) -> tuple[dict, float, bool, dict]:
        """ROC RL step：施加 ROC action → PLA 照規則 → 執行一回合 → (obs, reward, done, info)。"""
        if self.turn == 0:
            self._prev_roc_strength = sum(u.strength for u in self.roc_units if u.is_active)
            self._prev_pla_strength = sum(u.strength for u in self.pla_units  if u.is_active)

        if self.turn >= self.max_turns:
            obs = self._get_observation()
            return obs, 0.0, True, {"outcome": "MAX_TURNS"}

        # 施加 ROC 決策（PLA 不設定，走原本規則）
        self._apply_roc_action(action_id)

        # 執行一個回合
        self.turn += 1
        self.day = (self.turn - 1) // self.turns_per_day + 1
        self.units_in_combat_this_turn.clear()
        self._execute_turn()
        self.turn_snapshots.append(self._snapshot_turn())

        outcome = self._check_outcome()
        done    = outcome is not None

        reward = self._calculate_roc_reward(outcome)
        obs    = self._get_observation()
        info   = {"outcome": outcome["outcome"] if outcome else None,
                  "day": self.day,
                  "action_name": self.ROC_ACTIONS.get(action_id, {}).get("name", "")}

        if done:
            self.events.append({
                "turn": self.turn, "type": "END",
                "message": f"ROC RL 模擬結束: {outcome['outcome']} - {outcome['reason']}"
            })

        return obs, reward, done, info

    # ── Iterated Best Response Interface ─────────────────────────────────────

    def step_both(
        self,
        pla_action_id: int,
        roc_action_id: int,
    ) -> tuple[dict, float, float, bool, dict]:
        """雙方同時使用 RL action 的 step。

        用於交替訓練（Iterated Best Response）模式：
        - 凍結方呼叫 greedy policy → 傳入對應 action_id
        - 訓練方呼叫 sample policy → 傳入 action_id

        回傳：(obs, pla_reward, roc_reward, done, info)
        """
        if self.turn == 0:
            self._prev_roc_strength = sum(u.strength for u in self.roc_units if u.is_active)
            self._prev_pla_strength = sum(u.strength for u in self.pla_units  if u.is_active)

        if self.turn >= self.max_turns:
            obs = self._get_observation()
            return obs, 0.0, 0.0, True, {"outcome": "MAX_TURNS"}

        # 雙方同時施加 RL 決策
        self._apply_pla_action(pla_action_id)
        self._apply_roc_action(roc_action_id)

        # 執行一個回合
        self.turn += 1
        self.day = (self.turn - 1) // self.turns_per_day + 1
        self.units_in_combat_this_turn.clear()
        self._execute_turn()
        self.turn_snapshots.append(self._snapshot_turn())

        outcome    = self._check_outcome()
        done       = outcome is not None
        pla_reward = self._calculate_pla_reward(outcome)
        roc_reward = self._calculate_roc_reward(outcome)
        obs        = self._get_observation()
        info       = {
            "outcome":          outcome["outcome"] if outcome else None,
            "day":              self.day,
            "pla_action_name":  self.PLA_ACTIONS.get(pla_action_id, {}).get("name", ""),
            "roc_action_name":  self.ROC_ACTIONS.get(roc_action_id, {}).get("name", ""),
        }

        if done:
            self.events.append({
                "turn": self.turn, "type": "END",
                "message": f"IBR 模擬結束: {outcome['outcome']} - {outcome['reason']}"
            })

        return obs, pla_reward, roc_reward, done, info
