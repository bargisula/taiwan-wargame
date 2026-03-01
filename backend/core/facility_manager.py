"""Facility Manager — 管理設施狀態與修復。

設施 HP 由 precision_strike 的 facility_effects 寫入。
EventEngine 讀取 HP 決定是否觸發設施事件。
"""
from __future__ import annotations
from dataclasses import dataclass, field


# 設施定義：key 對應 event_config.yaml 的 facility 欄位
# repair_rate: 每回合自然修復量（0 = 不修復，需外部介入）
FACILITY_DEFINITIONS = {
    "radar_lushan":     {"display": "樂山雷達",     "repair_rate": 0.02},
    "airfield_ccg":     {"display": "清泉崗機場",   "repair_rate": 0.03},
    "patriot_battery":  {"display": "愛國者陣地",   "repair_rate": 0.0},
    "command_hengshan": {"display": "衡山指揮所",   "repair_rate": 0.04},
    "nuclear_plant":    {"display": "核電廠",       "repair_rate": 0.0},
    "port_keelung":     {"display": "基隆港",       "repair_rate": 0.02},
    "port_kaohsiung":   {"display": "高雄港",       "repair_rate": 0.02},
}

# precision_strike 的 facility_effects key → 設施 key 對照
EFFECT_TO_FACILITY: dict[str, str] = {
    "radar_degradation":          "radar_lushan",
    "airfield_capacity_loss":     "airfield_ccg",
    "port_capacity_loss":         "port_keelung",   # 預設打基隆；context 可指定
    "power_grid_loss":            "nuclear_plant",
    "general_infrastructure_loss": None,             # 不對應特定設施
}


@dataclass
class FacilityState:
    facility_id: str
    display_name: str
    hp: float = 1.0           # 0.0 ~ 1.0
    repair_rate: float = 0.0
    damage_events: list[dict] = field(default_factory=list)

    @property
    def is_degraded(self) -> bool:
        return self.hp < 1.0

    @property
    def is_destroyed(self) -> bool:
        return self.hp <= 0.1

    def apply_damage(self, damage: float, turn: int, source: str = ""):
        actual = min(self.hp, max(0.0, damage))
        self.hp = max(0.0, self.hp - actual)
        self.damage_events.append({
            "turn": turn,
            "damage": round(actual, 3),
            "hp_after": round(self.hp, 3),
            "source": source,
        })

    def repair(self):
        """每回合自然修復。"""
        if self.repair_rate > 0:
            self.hp = min(1.0, self.hp + self.repair_rate)


class FacilityManager:
    """管理所有設施狀態。"""

    def __init__(self):
        self.facilities: dict[str, FacilityState] = {}
        for fid, cfg in FACILITY_DEFINITIONS.items():
            self.facilities[fid] = FacilityState(
                facility_id=fid,
                display_name=cfg["display"],
                repair_rate=cfg["repair_rate"],
            )

    def apply_strike_results(self, combat_results: list[dict], turn: int):
        """從本回合所有 combat_log 讀取 facility_effects 並寫入。

        Args:
            combat_results: 本回合新增的 combat_log entries
            turn: 當前回合數
        """
        for result in combat_results:
            if result.get("combat_type") != "PRECISION_STRIKE":
                continue
            fx = result.get("special_effects", {}).get("facility_effects", {})
            context_facility = result.get("special_effects", {}).get("target_facility", "")

            for effect_key, damage in fx.items():
                fid = self._resolve_facility(effect_key, context_facility)
                if fid and fid in self.facilities:
                    self.facilities[fid].apply_damage(
                        damage, turn, source=result.get("attacker_id", "")
                    )

    def _resolve_facility(self, effect_key: str, context_facility: str) -> str | None:
        """effect_key + context 決定哪個設施受損。

        港口打擊用 context_facility 區分基隆/高雄。
        """
        if effect_key == "port_capacity_loss":
            if context_facility == "PORT_KEELUNG":
                return "port_keelung"
            elif context_facility == "PORT_KAOHSIUNG":
                return "port_kaohsiung"
            return "port_keelung"   # 預設
        return EFFECT_TO_FACILITY.get(effect_key)

    def tick_repair(self):
        """每回合結算修復。"""
        for f in self.facilities.values():
            f.repair()

    def get_hp(self, facility_id: str) -> float:
        f = self.facilities.get(facility_id)
        return f.hp if f else 1.0

    def get_status_summary(self) -> list[dict]:
        return [
            {
                "id": f.facility_id,
                "name": f.display_name,
                "hp": round(f.hp, 3),
                "degraded": f.is_degraded,
            }
            for f in self.facilities.values()
        ]
