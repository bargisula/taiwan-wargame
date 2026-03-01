"""Event Engine — 讀取 event_config.yaml，每回合檢查觸發，管理 active_effects。

使用方式（在 SimulationEngine 裡）：
    self.event_engine = EventEngine(scenario, facility_manager, config_dir)
    # 每回合開頭：
    new_effects = self.event_engine.resolve(turn, day, roc_units, pla_units)
    # _build_context() 合併：
    context.update(self.event_engine.get_context_effects())
"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class ActiveEffect:
    event_id: str
    name: str
    category: str
    effects: dict
    remaining_turns: int          # -1 = 持續到手動移除
    triggered_turn: int


class EventEngine:
    def __init__(
        self,
        scenario,
        facility_manager,
        config_dir: Path,
    ):
        self.scenario = scenario
        self.facility_manager = facility_manager
        self.pla_strategy: str = getattr(
            getattr(scenario, "pla_initial", None), "strategy", "AMPHIBIOUS_ASSAULT"
        )
        self.fifth_column: bool = getattr(
            getattr(scenario, "events", None), "fifth_column_enabled", False
        )
        self.random_events_enabled: bool = getattr(
            getattr(scenario, "events", None), "random_events_enabled", True
        )

        # 讀取事件定義
        cfg_path = config_dir / "event_config.yaml"
        with open(cfg_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        self._event_defs: dict[str, dict] = raw.get("events", {})

        # 狀態
        self.active_effects: dict[str, ActiveEffect] = {}   # event_id → ActiveEffect
        self.triggered_ids: set[str] = set()                 # 已觸發過的 once=true 事件
        self.event_log: list[dict] = []

        # 累積計數器（供 unit_condition 觸發用）
        self.pla_missile_hits_cumulative: int = 0

    # ── 主入口 ────────────────────────────────────────────────────────────

    def resolve(
        self,
        turn: int,
        day: int,
        roc_units: list,
        pla_units: list,
        combat_log_this_turn: list[dict] | None = None,
    ) -> list[dict]:
        """每回合呼叫一次。回傳本回合新觸發的事件列表。"""
        if not self.random_events_enabled:
            self._tick_durations()
            return []

        # 更新累積計數
        self._update_counters(combat_log_this_turn or [])

        newly_triggered = []

        for event_id, edef in self._event_defs.items():
            # once=true 且已觸發 → 跳過
            if edef.get("once", True) and event_id in self.triggered_ids:
                continue

            # strategy_filter 檢查
            sf = edef.get("strategy_filter")
            if sf and sf != self.pla_strategy:
                continue

            # 已在 active_effects 中且 once=false → 不重複疊加（等到到期才重新觸發）
            if event_id in self.active_effects and not edef.get("once", True):
                continue

            if not self._check_trigger(event_id, edef, turn, day, roc_units, pla_units):
                continue

            # 機率判定
            prob = self._adjusted_probability(event_id, edef, day)
            if random.random() > prob:
                continue

            # 觸發
            ae = self._activate(event_id, edef, turn)
            newly_triggered.append({
                "turn": turn,
                "event_id": event_id,
                "name": ae.name,
                "category": ae.category,
                "effects": ae.effects,
            })
            self.event_log.append(newly_triggered[-1])

        # 倒數並移除過期效果
        self._tick_durations()

        return newly_triggered

    # ── 觸發條件檢查 ──────────────────────────────────────────────────────

    def _check_trigger(
        self, event_id: str, edef: dict,
        turn: int, day: int,
        roc_units: list, pla_units: list,
    ) -> bool:
        trigger = edef.get("trigger", {})
        t_type = trigger.get("type", "random")

        if t_type == "random":
            return True

        if t_type == "day_min":
            return day >= trigger.get("day_min", 0)

        if t_type == "facility_hp":
            fid = trigger.get("facility", "")
            threshold = trigger.get("threshold", 0.5)
            return self.facility_manager.get_hp(fid) < threshold

        if t_type == "counter":
            req = trigger.get("requires_event", "")
            return req in self.triggered_ids

        if t_type == "strategy":
            return trigger.get("strategy", "") == self.pla_strategy

        if t_type == "unit_condition":
            condition = trigger.get("condition", "")
            threshold = trigger.get("threshold", 1)
            if condition == "roc_naval_alive":
                from backend.core.combat.unit import UnitType
                count = sum(
                    1 for u in roc_units
                    if u.unit_type == UnitType.NAVAL and u.is_combat_effective
                )
                return count >= threshold
            if condition == "pla_missile_hits_cumulative":
                return self.pla_missile_hits_cumulative >= threshold

        return False

    # ── 機率調整 ──────────────────────────────────────────────────────────

    def _adjusted_probability(self, event_id: str, edef: dict, day: int) -> float:
        prob = edef.get("probability", 0.0)

        # 通用：fifth_column 縮放（讀 YAML prob_scale_fifth_column 欄位）
        if self.fifth_column:
            scale = edef.get("prob_scale_fifth_column", None)
            if scale is not None:
                prob = min(1.0, prob * scale)

        # 通用：每天線性增長（讀 YAML prob_scale_per_day + prob_max 欄位）
        scale_per_day = edef.get("prob_scale_per_day", None)
        if scale_per_day is not None:
            prob = prob + day * scale_per_day
            prob_max = edef.get("prob_max", 1.0)
            prob = min(prob_max, prob)

        return prob

    # ── 效果激活 ──────────────────────────────────────────────────────────

    def _activate(self, event_id: str, edef: dict, turn: int) -> ActiveEffect:
        ae = ActiveEffect(
            event_id=event_id,
            name=edef.get("name", event_id),
            category=edef.get("category", ""),
            effects=dict(edef.get("effects", {})),
            remaining_turns=edef.get("duration_turns", 4),
            triggered_turn=turn,
        )
        self.active_effects[event_id] = ae
        if edef.get("once", True):
            self.triggered_ids.add(event_id)
        return ae

    # ── 生命週期管理 ──────────────────────────────────────────────────────

    def _tick_durations(self):
        """每回合減少剩餘回合數，移除到期效果。"""
        expired = []
        for eid, ae in self.active_effects.items():
            if ae.remaining_turns == -1:
                # 設施類：檢查設施是否修復
                edef = self._event_defs.get(eid, {})
                trigger = edef.get("trigger", {})
                if trigger.get("type") == "facility_hp":
                    fid = trigger.get("facility", "")
                    threshold = trigger.get("threshold", 0.5)
                    if self.facility_manager.get_hp(fid) >= threshold:
                        expired.append(eid)
                        # 允許重新觸發
                        self.triggered_ids.discard(eid)
            else:
                ae.remaining_turns -= 1
                if ae.remaining_turns <= 0:
                    expired.append(eid)

        for eid in expired:
            del self.active_effects[eid]

    # ── 手動移除效果 ──────────────────────────────────────────────────────

    def remove_effect(self, event_id: str):
        """供引擎手動移除效果（例如美日介入降級）。"""
        self.active_effects.pop(event_id, None)

    # ── 合併效果供 _build_context() 使用 ────────────────────────────────

    def get_context_effects(self) -> dict:
        """將所有 active_effects 合併為單一 dict，乘法效果累乘，加法累加。

        命名規則：
          *_mult  → 累乘（初始值 1.0）
          *_delta → 累加（初始值 0.0）
          *_prob  → 取最大值
          *_today → 直接覆蓋（取最小值）
        """
        merged: dict = {}

        for ae in self.active_effects.values():
            for key, val in ae.effects.items():
                if key.endswith("_mult"):
                    merged[key] = merged.get(key, 1.0) * val
                elif key.endswith("_delta"):
                    merged[key] = merged.get(key, 0.0) + val
                elif key.endswith("_prob"):
                    merged[key] = max(merged.get(key, 0.0), val)
                elif key.endswith("_today"):
                    merged[key] = min(merged.get(key, 1.0), val)
                else:
                    # 未知後綴：直接覆蓋
                    merged[key] = val

        return merged

    # ── 計數器更新 ────────────────────────────────────────────────────────

    def _update_counters(self, combat_log: list[dict]):
        for entry in combat_log:
            if entry.get("combat_type") == "PRECISION_STRIKE":
                fx = entry.get("special_effects", {})
                if fx.get("missiles_through", 0) > 0:
                    self.pla_missile_hits_cumulative += 1

    # ── 查詢介面 ──────────────────────────────────────────────────────────

    def get_active_summary(self) -> list[dict]:
        return [
            {
                "event_id": ae.event_id,
                "name": ae.name,
                "remaining_turns": ae.remaining_turns,
                "effects": ae.effects,
            }
            for ae in self.active_effects.values()
        ]
