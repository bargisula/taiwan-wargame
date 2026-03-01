"""Concrete combat modifier implementations."""
from __future__ import annotations
from .modifier import CombatModifier


class WeatherModifier(CombatModifier):
    """天氣修正"""
    name = "天氣"

    WEATHER_TABLE = {
        "CLEAR": {"GROUND": 1.0, "AIR": 1.0, "NAVAL": 1.0, "AMPHIBIOUS": 1.0},
        "CLOUDY": {"GROUND": 1.0, "AIR": 0.85, "NAVAL": 1.0, "AMPHIBIOUS": 0.95},
        "RAIN": {"GROUND": 0.85, "AIR": 0.6, "NAVAL": 0.9, "AMPHIBIOUS": 0.8},
        "FOG": {"GROUND": 0.7, "AIR": 0.3, "NAVAL": 0.7, "AMPHIBIOUS": 0.6},
        "STORM": {"GROUND": 0.6, "AIR": 0.0, "NAVAL": 0.4, "AMPHIBIOUS": 0.2},
        "TYPHOON": {"GROUND": 0.3, "AIR": 0.0, "NAVAL": 0.1, "AMPHIBIOUS": 0.0},
    }

    def apply(self, damage: float, context: dict) -> float:
        weather = context.get("weather", "CLEAR")
        unit = context.get("attacker") or context.get("unit")
        if unit is None:
            return damage

        # Map unit_type to broad category
        utype = getattr(unit, "unit_type", None)
        if utype is None:
            return damage
        utype_val = utype.value if hasattr(utype, "value") else str(utype)

        category = "GROUND"
        if utype_val in ("AIR",):
            category = "AIR"
        elif utype_val in ("NAVAL",):
            category = "NAVAL"
        elif utype_val in ("AMPHIBIOUS",):
            category = "AMPHIBIOUS"

        mult = self.WEATHER_TABLE.get(weather, {}).get(category, 1.0)
        return damage * mult


class TerrainModifier(CombatModifier):
    """地形修正"""
    name = "地形"

    TERRAIN_TABLE = {
        "URBAN": 1.4,        # 城市巷戰有利防守
        "MOUNTAIN": 1.5,     # 山地極有利防守
        "PLAIN": 1.0,        # 平原無修正
        "BEACH": 0.7,        # 灘頭不利防守方（開闊）
        "FOREST": 1.2,       # 林地有利防守
        "COASTAL": 0.9,      # 海岸線
    }

    def apply(self, damage: float, context: dict) -> float:
        side = context.get("side", "ATTACKER")
        terrain = context.get("terrain_type", "PLAIN")
        mult = self.TERRAIN_TABLE.get(terrain, 1.0)

        if side == "DEFENDER":
            # Defender benefits from terrain
            return damage / mult
        else:
            # Attacker suffers from terrain
            return damage * (2.0 - mult)  # inverse benefit


class MoraleModifier(CombatModifier):
    """士氣修正"""
    name = "士氣"

    def apply(self, damage: float, context: dict) -> float:
        unit = context.get("attacker") or context.get("unit")
        if unit is None:
            return damage
        morale = getattr(unit, "morale", 1.0)

        # 事件效果：roc_morale_mult 作為有效士氣乘數（不直接改 unit.morale）
        if getattr(unit, "side", None) and unit.side.value == "ROC":
            event_effects = context.get("event_effects", {})
            morale = morale * event_effects.get("roc_morale_mult", 1.0)

        # Low morale reduces damage output; high morale slight bonus
        if morale < 0.3:
            return damage * 0.5   # 士氣崩潰
        elif morale < 0.6:
            return damage * 0.75  # 低落
        elif morale > 0.9:
            return damage * 1.1   # 高昂
        return damage


class SupplyModifier(CombatModifier):
    """補給狀態修正"""
    name = "補給"

    def apply(self, damage: float, context: dict) -> float:
        unit = context.get("attacker") or context.get("unit")
        if unit is None:
            return damage
        ammo = getattr(unit, "ammo", 1.0)
        if ammo <= 0:
            return 0.0
        elif ammo < 0.2:
            return damage * 0.4   # 彈藥嚴重不足
        elif ammo < 0.5:
            return damage * 0.7   # 彈藥不足
        return damage


class USSupportModifier(CombatModifier):
    """美軍支援修正（from scenario settings）"""
    name = "美軍支援"

    def __init__(self, support_effects: dict | None = None):
        self._effects = support_effects or {}
        self._base_effects: dict = dict(self._effects)  # 供引擎每回合重算事件疊加用

    def set_effects(self, effects: dict):
        self._effects = effects

    def apply(self, damage: float, context: dict) -> float:
        side = context.get("side", "ATTACKER")
        unit = context.get("attacker") or context.get("unit")
        if unit is None:
            return damage

        unit_side = getattr(unit, "side", None)
        if unit_side is None:
            return damage
        side_val = unit_side.value if hasattr(unit_side, "value") else str(unit_side)

        if side_val == "ROC":
            # ROC benefits from support
            hit_bonus = self._effects.get("roc_hit_rate", 0.0)
            hit_mult  = self._effects.get("roc_hit_rate_mult", 1.0)
            return damage * (1.0 + hit_bonus) * hit_mult
        elif side_val == "PLA":
            # PLA suffers from EW/cyber penalties
            radar_penalty = self._effects.get("pla_radar_efficiency", 0.0)
            comm_penalty = self._effects.get("pla_communication", 0.0)
            penalty = max(-0.5, radar_penalty + comm_penalty)
            return damage * (1.0 + penalty)  # penalty is negative

        return damage
