"""Unit data model for combat simulation."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import uuid


class UnitType(str, Enum):
    GROUND = "GROUND"
    ARMORED = "ARMORED"
    ARTILLERY = "ARTILLERY"
    ROCKET_ARTILLERY = "ROCKET_ARTILLERY"
    AIR = "AIR"
    NAVAL = "NAVAL"
    SUBMARINE = "SUBMARINE"
    NAVAL_MINELAYER = "NAVAL_MINELAYER"
    AIR_DEFENSE = "AIR_DEFENSE"
    ENGINEER = "ENGINEER"
    AMPHIBIOUS = "AMPHIBIOUS"
    MISSILE = "MISSILE"
    # PLA 海軍新增類型
    NAVAL_STRIKE = "NAVAL_STRIKE"          # 水面打擊群（055/052D）
    CARRIER_GROUP = "CARRIER_GROUP"        # 航母戰鬥群
    TRANSPORT_HEAVY = "TRANSPORT_HEAVY"    # 兩棲主力運輸群（075/071）
    TRANSPORT_RORO = "TRANSPORT_RORO"      # 徵用民船團（需港口卸貨）
    NAVAL_SUPPORT = "NAVAL_SUPPORT"        # 近岸火力支援群（054A/056）
    MINESWEEPER = "MINESWEEPER"            # 掃雷群
    COASTAL_MISSILE = "COASTAL_MISSILE"    # 岸置反艦飛彈群（ROC 雄風二/三陸基）


class Side(str, Enum):
    ROC = "ROC"
    PLA = "PLA"


class Echelon(str, Enum):
    """軍事編制階層"""
    FLEET = "FLEET"            # 艦隊級
    DIVISION = "DIVISION"      # 師級 XX
    BRIGADE = "BRIGADE"        # 旅級 X
    REGIMENT = "REGIMENT"      # 團級 III
    BATTALION = "BATTALION"    # 營級 II
    COMPANY = "COMPANY"        # 連級 I
    SQUADRON = "SQUADRON"      # 中隊/戰隊級


class LandingPhase(str, Enum):
    """兩棲登陸階段"""
    NONE = "NONE"
    AT_SEA = "AT_SEA"
    BEACH_ASSAULT = "BEACH_ASSAULT"
    CONSOLIDATING = "CONSOLIDATING"
    ESTABLISHED = "ESTABLISHED"


@dataclass
class Unit:
    """Combat unit representation."""
    unit_id: str = ""
    name: str = ""
    side: Side = Side.ROC
    unit_type: UnitType = UnitType.GROUND
    echelon: Echelon = Echelon.BATTALION

    # Combat stats (0.0 - 1.0 normalized)
    strength: float = 1.0          # 兵力 HP
    firepower: float = 1.0         # 火力
    hit_rate: float = 0.5          # 命中率
    defense: float = 0.5           # 防禦力
    morale: float = 1.0            # 士氣
    ammo: float = 1.0              # 彈藥 (0-1)
    movement_speed: float = 1.0    # 移動速度

    # Position
    region: str = "NORTH"          # NORTH/CENTRAL/SOUTH/EAST/ISLANDS
    latitude: float = 0.0
    longitude: float = 0.0

    # Amphibious state
    landing_phase: LandingPhase = LandingPhase.NONE

    # Status
    is_active: bool = True
    turns_in_combat: int = 0

    # Weapon stocks (per-weapon ammo, from combat_config.yaml)
    weapon_stocks: dict = field(default_factory=dict)

    # max_salvos: 各武器最大波次（從 OOB max_salvos 欄位讀入）
    # 若有設定，deplete_weapon 消耗率 = 1/max_salvos[weapon]
    # 若無設定，呼叫方自行決定消耗量
    max_salvos: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.unit_id:
            self.unit_id = f"{self.side.value}_{uuid.uuid4().hex[:8]}"

    @property
    def effective_strength(self) -> float:
        """Effective combat power = strength × morale × ammo."""
        return self.strength * self.morale * min(1.0, self.ammo)

    @property
    def is_destroyed(self) -> bool:
        return self.strength <= 0.05

    @property
    def is_combat_effective(self) -> bool:
        return self.strength > 0.3 and self.morale > 0.2 and self.ammo > 0.05

    @property
    def primary_weapon_depleted(self) -> bool:
        """All weapon stocks exhausted."""
        if not self.weapon_stocks:
            return False
        return all(v <= 0 for v in self.weapon_stocks.values())

    def take_damage(self, damage: float) -> float:
        """Apply damage, return actual damage dealt."""
        actual = min(self.strength, max(0, damage))
        self.strength -= actual
        # Morale loss from casualties
        if actual > 0.1:
            self.morale = max(0, self.morale - actual * 0.3)
        return actual

    def consume_ammo(self, amount: float = 0.05):
        """Consume ammunition per combat round."""
        self.ammo = max(0, self.ammo - amount)

    def deplete_weapon(self, weapon_name: str, amount: float = 0.0):
        """Consume a specific weapon stock.

        若 max_salvos[weapon_name] 有設定，消耗率 = 1/max_salvos（忽略 amount 參數）。
        否則使用傳入的 amount。
        """
        if weapon_name in self.max_salvos and self.max_salvos[weapon_name] > 0:
            consume = 1.0 / self.max_salvos[weapon_name]
        else:
            consume = amount
        current = self.weapon_stocks.get(weapon_name, 0.0)
        self.weapon_stocks[weapon_name] = max(0.0, current - consume)

    def sync_ammo_from_stocks(self):
        """Sync overall ammo from weapon stocks average."""
        if self.weapon_stocks:
            vals = list(self.weapon_stocks.values())
            self.ammo = min(1.0, sum(vals) / len(vals))

    def recover_morale(self, amount: float = 0.02):
        """Natural morale recovery per turn (if not in combat)."""
        if self.turns_in_combat == 0:
            self.morale = min(1.0, self.morale + amount)

    def to_dict(self) -> dict:
        return {
            "unit_id": self.unit_id,
            "name": self.name,
            "side": self.side.value,
            "unit_type": self.unit_type.value,
            "echelon": self.echelon.value,
            "strength": round(self.strength, 3),
            "firepower": round(self.firepower, 3),
            "hit_rate": round(self.hit_rate, 3),
            "defense": round(self.defense, 3),
            "morale": round(self.morale, 3),
            "ammo": round(self.ammo, 3),
            "region": self.region,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "landing_phase": self.landing_phase.value,
            "is_active": self.is_active,
            "effective_strength": round(self.effective_strength, 3),
            "weapon_stocks": {k: round(v, 3) for k, v in self.weapon_stocks.items()},
            "max_salvos": dict(self.max_salvos),
            "primary_weapon_depleted": self.primary_weapon_depleted,
        }
