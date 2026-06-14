"""ground_combat.py
地面戰鬥引擎 v1.0 — 基於節點圖的推進系統

設計原則：
- 讀取 terrain_config.yaml 的節點圖與 adjacency
- AI 根據 doctrine 自動選擇攻擊路線
- 支援殲滅、撤退、補給線、機場/港口增援
- 獨立模組，可單獨呼叫，也可由主引擎整合
"""

from __future__ import annotations

import random
from collections import deque
from pathlib import Path
from typing import Optional

import yaml

# ─── 常數 ────────────────────────────────────────────────────────────────────

TERRAIN_CONFIG_PATH = Path(__file__).parent.parent / "config" / "terrain_config.yaml"
CONFIG_DIR = Path(__file__).parent.parent / "config"

# 節點類型戰略價值
STRATEGIC_VALUE: dict[str, float] = {
    "URBAN":     10.0,
    "PORT_CITY": 12.0,
    "PLAIN":      5.0,
    "HIGHLAND":   3.0,
    "BEACH":      2.0,
    "IMPASSABLE": 0.0,
}

# 補給源能力（每回合最多能接納的增援量係數）
SUPPLY_CAPACITY_BASE: dict[str, float] = {
    "beach":   1.0,
    "airport": 1.5,
    "port":    2.0,
}

# Doctrine 說明
DOCTRINE_NAMES: dict[str, str] = {
    "CAPITAL_RUSH":   "直衝台北",
    "BROAD_FRONT":    "多路並進",
    "PORT_SEIZURE":   "港口優先",
    "SOUTH_ENCIRCLE": "南部迂回",
}

# 預設情景
DEFAULT_SCENARIOS: dict[str, dict] = {
    "GC_NORTH_RUSH": {
        "name": "北部強攻（直衝台北）",
        "advance_doctrine": "CAPITAL_RUSH",
        "landing_beaches": ["BEACH_JINSHAN", "BEACH_BALI_TAMSUI", "BEACH_TAOYUAN"],
        "initial_landing_strength": 120.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 15.0,
        "ground_max_turns": 30,
    },
    "GC_BROAD_FRONT": {
        "name": "多路並進",
        "advance_doctrine": "BROAD_FRONT",
        "landing_beaches": ["BEACH_TAOYUAN", "BEACH_TAICHUNG", "BEACH_TAINAN"],
        "initial_landing_strength": 100.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 12.0,
        "ground_max_turns": 35,
    },
    "GC_PORT_SEIZURE": {
        "name": "港口奪取",
        "advance_doctrine": "PORT_SEIZURE",
        "landing_beaches": ["BEACH_SIZIHWAN", "BEACH_KAOHSIUNG_ZUOYING", "BEACH_TAICHUNG"],
        "initial_landing_strength": 100.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 18.0,
        "ground_max_turns": 30,
    },
    "GC_SOUTH_ENCIRCLE": {
        "name": "南部包圍戰略",
        "advance_doctrine": "SOUTH_ENCIRCLE",
        "landing_beaches": ["BEACH_TAINAN", "BEACH_JIALUTANG", "BEACH_HENGCHUN"],
        "initial_landing_strength": 100.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 12.0,
        "ground_max_turns": 40,
    },
    "GC_EAST_FLANKING": {
        "name": "東岸奇襲",
        "advance_doctrine": "CAPITAL_RUSH",
        "landing_beaches": ["BEACH_YILAN_ZHUANGWEI", "BEACH_QIXINGTAN"],
        "initial_landing_strength": 90.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 10.0,
        "ground_max_turns": 35,
    },
    # ── 中東：伊朗核設施突擊 ─────────────────────────────────────────────────
    "ME_NATANZ_ASSAULT": {
        "name": "🛢 納坦茲突擊（中線推進）",
        "terrain_config": "me_terrain_config.yaml",
        "advance_doctrine": "CAPITAL_RUSH",
        "victory_node": "NUC_NATANZ",
        "victory_label": "納坦茲設施佔領",
        "capital_rush_target": "NUC_NATANZ",
        "landing_beaches": ["BASE_AL_UDEID", "BASE_KUWAIT"],
        "initial_landing_strength": 80.0,
        "defender_strength_mult": 1.2,
        "reinforcement_rate": 10.0,
        "ground_max_turns": 25,
    },
    "ME_FORDOW_ASSAULT": {
        "name": "🛢 福爾多突擊（地下設施）",
        "terrain_config": "me_terrain_config.yaml",
        "advance_doctrine": "CAPITAL_RUSH",
        "victory_node": "NUC_FORDOW",
        "victory_label": "福爾多設施突破",
        "capital_rush_target": "NUC_FORDOW",
        "landing_beaches": ["BASE_AL_UDEID", "BASE_KUWAIT"],
        "initial_landing_strength": 80.0,
        "defender_strength_mult": 1.5,   # 地下設施防守更難
        "reinforcement_rate": 10.0,
        "ground_max_turns": 28,
    },
    "ME_MULTI_TARGET": {
        "name": "🛢 多目標同步突擊",
        "terrain_config": "me_terrain_config.yaml",
        "advance_doctrine": "BROAD_FRONT",
        "victory_node": "NUC_NATANZ",
        "victory_label": "納坦茲設施佔領",
        "capital_rush_target": "NUC_NATANZ",
        "landing_beaches": ["BASE_AL_UDEID", "BASE_KUWAIT", "BASE_AL_DHAFRA"],
        "initial_landing_strength": 70.0,
        "defender_strength_mult": 1.2,
        "reinforcement_rate": 12.0,
        "ground_max_turns": 30,
    },
    "ME_SOUTH_APPROACH": {
        "name": "🛢 南線迂迴（布希爾港登陸）",
        "terrain_config": "me_terrain_config.yaml",
        "advance_doctrine": "PORT_SEIZURE",
        "victory_node": "NUC_NATANZ",
        "victory_label": "納坦茲設施佔領",
        "capital_rush_target": "NUC_NATANZ",
        "landing_beaches": ["BASE_AL_DHAFRA"],
        "initial_landing_strength": 90.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 14.0,
        "ground_max_turns": 30,
    },
    # ── 沙漠風暴：1991年波灣戰爭地面作戰 ───────────────────────────────────────
    "DS_DIRECT_ASSAULT": {
        "name": "🏜️ 正面強攻科威特（歷史路線）",
        "terrain_config": "ds_terrain_config.yaml",
        "advance_doctrine": "CAPITAL_RUSH",
        "victory_node": "KW_KUWAIT_CITY",
        "victory_label": "科威特市解放",
        "capital_rush_target": "KW_KUWAIT_CITY",
        "landing_beaches": ["BASE_EASTERN_SAUDI", "BASE_HAFR_AL_BATIN"],
        "initial_landing_strength": 120.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 18.0,
        "ground_max_turns": 20,
    },
    "DS_LEFT_HOOK": {
        "name": "🏜️ 左勾拳戰略（第VII軍西翼包抄）",
        "terrain_config": "ds_terrain_config.yaml",
        "advance_doctrine": "CAPITAL_RUSH",
        "victory_node": "KW_KUWAIT_CITY",
        "victory_label": "科威特市解放",
        "capital_rush_target": "KW_KUWAIT_CITY",
        "landing_beaches": ["BASE_KING_KHALID", "BASE_HAFR_AL_BATIN"],
        "initial_landing_strength": 130.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 18.0,
        "ground_max_turns": 30,
    },
    "DS_BROAD_FRONT": {
        "name": "🏜️ 三路並進（歷史聯軍完整部署）",
        "terrain_config": "ds_terrain_config.yaml",
        "advance_doctrine": "BROAD_FRONT",
        "victory_node": "KW_KUWAIT_CITY",
        "victory_label": "科威特市解放",
        "capital_rush_target": "KW_KUWAIT_CITY",
        "landing_beaches": ["BASE_EASTERN_SAUDI", "BASE_HAFR_AL_BATIN", "BASE_KING_KHALID"],
        "initial_landing_strength": 120.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 16.0,
        "ground_max_turns": 28,
    },
    "DS_BASRA_PRIORITY": {
        "name": "🏜️ 優先攻取巴士拉（切斷退路）",
        "terrain_config": "ds_terrain_config.yaml",
        "advance_doctrine": "PORT_SEIZURE",
        "victory_node": "KW_KUWAIT_CITY",
        "victory_label": "科威特市解放",
        "capital_rush_target": "IQ_BASRA",
        "landing_beaches": ["BASE_HAFR_AL_BATIN", "BASE_KING_KHALID"],
        "initial_landing_strength": 120.0,
        "defender_strength_mult": 1.0,
        "reinforcement_rate": 17.0,
        "ground_max_turns": 32,
    },
}


# ─── 節點狀態 ─────────────────────────────────────────────────────────────────

class NodeState:
    def __init__(self, node_id: str, data: dict):
        self.id = node_id
        self.name: str = data["name"]
        self.type: str = data.get("type", "PLAIN")
        self.defense_mult: float = data.get("defense_multiplier", 1.0)
        self.movement_cost: float = data.get("movement_cost", 1.0)
        self.is_landing: bool = data.get("landing_zone", False)
        self.is_passable: bool = data.get("is_passable", True)
        self.has_airport: bool = data.get("has_airport", False)
        self.parent_region: str = data.get("parent_region", "")
        self.lat: float = data.get("lat", 0.0)
        self.lng: float = data.get("lng", 0.0)

        # 控制狀態
        self.controller: str = "DEFENDER"  # ATTACKER | DEFENDER | CONTESTED

        # 兵力
        self.attacker_strength: float = 0.0
        self.defender_strength: float = 0.0

        # 補給
        self.attacker_supplied: bool = True
        self.defender_supplied: bool = True
        self.unsupplied_turns: int = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "controller": self.controller,
            "attacker_strength": round(self.attacker_strength, 1),
            "defender_strength": round(self.defender_strength, 1),
            "attacker_supplied": self.attacker_supplied,
            "has_airport": self.has_airport,
            "is_port": self.type == "PORT_CITY",
            "lat": self.lat,
            "lng": self.lng,
        }


# ─── 地面戰引擎 ───────────────────────────────────────────────────────────────

class GroundCombatEngine:
    """
    節點圖地面戰引擎

    scenario 參數：
        advance_doctrine        : CAPITAL_RUSH | BROAD_FRONT | PORT_SEIZURE | SOUTH_ENCIRCLE
        landing_beaches         : list[str]  登陸灘頭 ID
        initial_landing_strength: float      每個灘頭初始兵力
        defender_strength_mult  : float      守方兵力倍率（1.0 = 歷史水平）
        reinforcement_rate      : float      每補給容量單位每回合增援量
        ground_max_turns        : int        最大回合數
    """

    def __init__(self, scenario: dict, seed: Optional[int] = None):
        self.scenario = scenario
        self.rng = random.Random(seed)
        self.doctrine: str = scenario.get("advance_doctrine", "CAPITAL_RUSH")
        self.max_turns: int = scenario.get("ground_max_turns", 30)
        self.turn: int = 0

        # 勝利目標節點（可由情景覆寫，預設台北）
        self.victory_node: str = scenario.get("victory_node", "NORTH_TAIPEI_BASIN")
        self.victory_label: str = scenario.get("victory_label", "台北淪陷")
        # CAPITAL_RUSH doctrine 的衝刺目標（同上，可分開設定）
        self.capital_target: str = scenario.get("capital_rush_target", self.victory_node)

        # 載入地形（可由情景指定劇院 config）
        # 只傳檔名（如 "me_terrain_config.yaml"）→ 從 CONFIG_DIR 找
        # 傳完整路徑 → 直接用
        tc = scenario.get("terrain_config")
        if tc:
            p = Path(tc)
            config_path = p if p.is_absolute() else CONFIG_DIR / p
        else:
            config_path = TERRAIN_CONFIG_PATH
        with open(config_path, "r", encoding="utf-8") as f:
            self.terrain_cfg = yaml.safe_load(f)

        # 節點與 adjacency
        self.nodes: dict[str, NodeState] = {}
        self.adjacency: dict[str, list[str]] = {}
        self._init_nodes()

        # 統計
        self.events: list[dict] = []
        self.snapshots: list[dict] = []
        self.attacker_total_casualties: float = 0.0
        self.defender_total_casualties: float = 0.0

        # 主模擬裁決（由 finalize() 設定）
        self._main_outcome: Optional[str] = None
        self._finalized: bool = False

        # 登陸初始化
        self._init_landing()

    # ── 初始化 ──────────────────────────────────────────────────────────────

    def _init_nodes(self):
        sub = self.terrain_cfg["sub_regions"]
        adj_raw = self.terrain_cfg["adjacency"]
        def_mult = self.scenario.get("defender_strength_mult", 1.0)

        for nid, data in sub.items():
            if not data.get("is_passable", True):
                continue
            node = NodeState(nid, data)
            node.defender_strength = self._base_defender(node.type) * def_mult
            self.nodes[nid] = node

        # 建雙向 adjacency（YAML 只定義單向，灘頭節點沒有自己的 entry）
        adj_bidirectional: dict[str, set[str]] = {nid: set() for nid in self.nodes}
        for nid, neighbors in adj_raw.items():
            if nid not in self.nodes:
                continue
            for nb in neighbors:
                if nb in self.nodes:
                    adj_bidirectional[nid].add(nb)
                    adj_bidirectional[nb].add(nid)  # 反向也加入

        self.adjacency = {nid: list(nbs) for nid, nbs in adj_bidirectional.items()}

    def _base_defender(self, node_type: str) -> float:
        return {
            "URBAN":     80.0,
            "PORT_CITY": 70.0,
            "PLAIN":     40.0,
            "HIGHLAND":  55.0,
            "BEACH":     25.0,
        }.get(node_type, 30.0)

    def _init_landing(self):
        beaches = self.scenario.get("landing_beaches", [])
        strength = self.scenario.get("initial_landing_strength", 100.0)
        for nid, node in self.nodes.items():
            # landing_zone=true 但非本情景登陸點 → 清除守軍（不需要戰鬥即可過境）
            if node.is_landing and nid not in beaches:
                node.defender_strength = 0.0  # 友軍空基地，攻方一旦相鄰即可免戰佔領
        for bid in beaches:
            if bid in self.nodes:
                node = self.nodes[bid]
                node.attacker_strength = strength
                node.defender_strength = 0.0
                node.controller = "ATTACKER"
                self._log("LANDING", bid, f"🚢 登陸成功：{node.name}")

    # ── 主迴圈 ──────────────────────────────────────────────────────────────

    def run(self) -> dict:
        for self.turn in range(1, self.max_turns + 1):
            self._update_supply()
            self._supply_attrition()
            orders = self._ai_select_targets()
            for src, tgt in orders:
                self._resolve_combat(src, tgt)
            self._reinforce()
            self._snapshot()
            result = self._check_victory()
            if result:
                break

        return self._build_result()

    def step(self) -> dict:
        """執行一個回合的地面推進，供主引擎逐回合驅動。

        回傳：
            turn            : 本回合編號
            victory         : 勝利結果字串（None 表示尚未結束）
            node_controls   : 節點 ID → "ATTACKER" | "DEFENDER" | "NEUTRAL"
            node_supply     : 節點 ID → {"atk_supplied": bool, "def_supplied": bool}
            new_events      : 本回合新增的事件列表
            attacker_casualties : 本回合攻方累計損失（絕對值）
            defender_casualties : 本回合守方累計損失（絕對值）
        """
        if self.turn >= self.max_turns:
            return {"turn": self.turn, "victory": "TIME_UP",
                    "node_controls": {nid: n.controller for nid, n in self.nodes.items()},
                    "node_supply": {}, "new_events": [],
                    "attacker_casualties": self.attacker_total_casualties,
                    "defender_casualties": self.defender_total_casualties,
                    "attacker_strength_total": sum(n.attacker_strength for n in self.nodes.values()),
                    "defender_strength_total": sum(n.defender_strength for n in self.nodes.values())}

        prev_event_count = len(self.events)
        self.turn += 1

        self._update_supply()
        self._supply_attrition()
        orders = self._ai_select_targets()
        for src, tgt in orders:
            self._resolve_combat(src, tgt)
        self._reinforce()
        self._snapshot()
        victory = self._check_victory()

        return {
            "turn": self.turn,
            "victory": victory,
            "node_controls": {nid: n.controller for nid, n in self.nodes.items()},
            "node_supply": {
                nid: {"atk_supplied": n.attacker_supplied, "def_supplied": n.defender_supplied}
                for nid, n in self.nodes.items()
            },
            "new_events": self.events[prev_event_count:],
            "attacker_casualties": self.attacker_total_casualties,
            "defender_casualties": self.defender_total_casualties,
            "attacker_strength_total": sum(n.attacker_strength for n in self.nodes.values()),
            "defender_strength_total": sum(n.defender_strength for n in self.nodes.values()),
        }

    # ── 補給 ────────────────────────────────────────────────────────────────

    def _update_supply(self):
        atk_sources = {
            nid for nid, n in self.nodes.items()
            if n.controller == "ATTACKER"
            and (n.is_landing or n.type == "PORT_CITY" or n.has_airport)
        }
        def_sources = {nid for nid, n in self.nodes.items() if n.controller == "DEFENDER"}

        atk_reach = self._bfs_supply(atk_sources, "ATTACKER")
        def_reach = self._bfs_supply(def_sources, "DEFENDER")

        for nid, node in self.nodes.items():
            was_supplied = node.attacker_supplied
            node.attacker_supplied = nid in atk_reach
            node.defender_supplied = nid in def_reach
            if node.attacker_strength > 0 and not node.attacker_supplied and was_supplied:
                self._log("SUPPLY_CUT", nid, f"⚠️ 補給線切斷：{node.name} 攻方部隊孤立")

    def _bfs_supply(self, sources: set, faction: str) -> set:
        visited = set(sources)
        q = deque(sources)
        while q:
            cur = q.popleft()
            for nb in self.adjacency.get(cur, []):
                if nb not in visited and self.nodes[nb].controller == faction:
                    visited.add(nb)
                    q.append(nb)
        return visited

    def _supply_attrition(self):
        for node in self.nodes.values():
            if node.attacker_strength > 0 and not node.attacker_supplied:
                node.unsupplied_turns += 1
                decay = min(0.05 * node.unsupplied_turns, 0.35)
                node.attacker_strength *= (1.0 - decay)
                if node.attacker_strength < 5.0:
                    node.attacker_strength = 0.0
                    if node.controller == "ATTACKER":
                        node.controller = "DEFENDER"
                        node.defender_strength = 15.0
                        self.attacker_total_casualties += node.attacker_strength
                        self._log("ANNIHILATED", node.id,
                                  f"💀 斷糧殲滅：{node.name} 攻方部隊全滅")
            else:
                node.unsupplied_turns = 0

    def _supply_capacity(self) -> float:
        cap = 0.0
        for node in self.nodes.values():
            if node.controller != "ATTACKER":
                continue
            if node.is_landing:
                cap += SUPPLY_CAPACITY_BASE["beach"]
            if node.type == "PORT_CITY":
                cap += SUPPLY_CAPACITY_BASE["port"]
            if node.has_airport:
                cap += SUPPLY_CAPACITY_BASE["airport"]
        return cap

    # ── AI 目標選擇 ─────────────────────────────────────────────────────────

    def _ai_select_targets(self) -> list[tuple[str, str]]:
        orders: list[tuple[str, str]] = []
        chosen_targets: set[str] = set()

        # 依攻方節點兵力排序，優先強的節點發動攻擊
        atk_nodes = sorted(
            [n for n in self.nodes.values()
             if n.controller == "ATTACKER" and n.attacker_strength >= 20.0],
            key=lambda n: n.attacker_strength,
            reverse=True,
        )

        for atk in atk_nodes:
            candidates = [
                self.nodes[nb]
                for nb in self.adjacency.get(atk.id, [])
                if self.nodes[nb].controller != "ATTACKER"
                and self.nodes[nb].is_passable
                and nb not in chosen_targets
            ]
            if not candidates:
                continue

            scored = sorted(candidates,
                            key=lambda c: self._score(c, atk),
                            reverse=True)
            target = scored[0]
            orders.append((atk.id, target.id))
            chosen_targets.add(target.id)

        return orders

    def _score(self, target: NodeState, from_node: NodeState) -> float:
        score = STRATEGIC_VALUE.get(target.type, 5.0)

        # Doctrine 修正
        if self.doctrine == "CAPITAL_RUSH":
            dist = self._shortest_path(target.id, self.capital_target)
            score += max(0.0, (12 - dist)) * 2.5

        elif self.doctrine == "PORT_SEIZURE":
            if target.type == "PORT_CITY":
                score += 10.0
            if target.has_airport:
                score += 6.0

        elif self.doctrine == "SOUTH_ENCIRCLE":
            if target.parent_region in ("SOUTH", "CENTRAL"):
                score += 5.0
            # 往南推進加分
            if target.lat < from_node.lat:
                score += 3.0

        elif self.doctrine == "BROAD_FRONT":
            # 均衡推進，不偏好特定方向，但傾向打薄弱節點
            score += max(0.0, 5.0 - target.defense_mult)

        # 守方越弱越吸引
        score += max(0.0, (70.0 - target.defender_strength) / 15.0)

        # 地形懲罰
        score -= target.defense_mult * 1.2

        # 補給安全加分
        if from_node.attacker_supplied:
            score += 2.0

        return score

    def _shortest_path(self, src: str, tgt: str) -> int:
        if src == tgt:
            return 0
        visited = {src}
        q = deque([(src, 0)])
        while q:
            cur, d = q.popleft()
            for nb in self.adjacency.get(cur, []):
                if nb == tgt:
                    return d + 1
                if nb not in visited:
                    visited.add(nb)
                    q.append((nb, d + 1))
        return 999

    # ── 戰鬥解算 ────────────────────────────────────────────────────────────

    def _resolve_combat(self, src_id: str, tgt_id: str):
        atk = self.nodes[src_id]
        defn = self.nodes[tgt_id]

        # 合兵：其他鄰近攻方節點提供 30% 支援火力
        total_atk = atk.attacker_strength
        for nb_id in self.adjacency.get(tgt_id, []):
            nb = self.nodes[nb_id]
            if nb.controller == "ATTACKER" and nb.id != src_id:
                total_atk += nb.attacker_strength * 0.30

        # 地形 + 補給修正
        atk_power = (total_atk / max(1.0, defn.movement_cost))
        def_power = defn.defender_strength * defn.defense_mult

        if not atk.attacker_supplied:
            atk_power *= 0.70
        if not defn.defender_supplied:
            def_power *= 0.70

        total = atk_power + def_power
        if total <= 0:
            return

        # 傷亡計算（帶隨機性）
        intensity = self.rng.uniform(0.18, 0.38)
        atk_loss = (def_power / total) * intensity * self.rng.uniform(0.75, 1.30)
        def_loss = (atk_power / total) * intensity * self.rng.uniform(0.75, 1.30)

        atk_cas = atk.attacker_strength * atk_loss
        def_cas = defn.defender_strength * def_loss

        atk.attacker_strength = max(0.0, atk.attacker_strength - atk_cas)
        defn.defender_strength = max(0.0, defn.defender_strength - def_cas)

        self.attacker_total_casualties += atk_cas
        self.defender_total_casualties += def_cas

        # 判斷結果
        if defn.defender_strength < 5.0:
            self._do_capture(atk, defn)
        elif atk.attacker_strength < 5.0:
            self._do_attacker_destroyed(atk, defn)
        else:
            defn.controller = "CONTESTED"
            self._log("COMBAT", tgt_id,
                      f"⚔️ 激戰：{atk.name}→{defn.name} "
                      f"(攻損{atk_cas:.0f}/守損{def_cas:.0f})")

    def _do_capture(self, atk: NodeState, defn: NodeState):
        # 守方有無退路？
        retreat_opts = [
            self.nodes[nb]
            for nb in self.adjacency.get(defn.id, [])
            if self.nodes[nb].controller == "DEFENDER"
        ]

        if retreat_opts and defn.defender_strength > 8.0:
            best = max(retreat_opts, key=lambda n: n.defender_strength)
            survivors = defn.defender_strength * 0.25
            best.defender_strength += survivors
            self._log("RETREAT", defn.id,
                      f"🏃 守軍撤退：{defn.name}→{best.name} ({survivors:.0f}兵)")
        else:
            self._log("ANNIHILATED", defn.id, f"💀 守軍殲滅：{defn.name}")

        # 佔領
        defn.controller = "ATTACKER"
        defn.defender_strength = 0.0
        defn.attacker_strength = atk.attacker_strength * 0.5  # 留守兵力
        atk.attacker_strength *= 0.5

        icon = "🏭" if defn.type in ("URBAN", "PORT_CITY") else "🚩"
        self._log("CAPTURED", defn.id, f"{icon} 佔領：{defn.name} [{defn.type}]")

    def _do_attacker_destroyed(self, atk: NodeState, defn: NodeState):
        self.attacker_total_casualties += atk.attacker_strength
        self._log("ATTACKER_ANNIHILATED", atk.id,
                  f"💀 攻方殲滅：{atk.name} 部隊全滅（攻擊 {defn.name}）")
        atk.attacker_strength = 0.0
        if atk.controller == "ATTACKER":
            atk.controller = "DEFENDER"
            atk.defender_strength = 20.0  # 守方重新佔領

    # ── 增援 ────────────────────────────────────────────────────────────────

    def add_attacker_reinforcement(self, amount: float) -> bool:
        """主引擎登陸新波次時注入攻方兵力，分配到攻方持有的登陸/港口/機場節點。

        讓節點圖內的 PLA 兵力反映實際登陸的波次（運力守恆下波次本身已受海戰削弱），
        取代原本與實際登陸脫節的固定抽象增援。回傳是否成功注入（無補給節點則否）。
        """
        if amount <= 0:
            return False
        supply_nodes = [
            n for n in self.nodes.values()
            if n.controller == "ATTACKER"
            and (n.is_landing or n.type == "PORT_CITY" or n.has_airport)
        ]
        if not supply_nodes:
            return False
        per = amount / len(supply_nodes)
        for node in supply_nodes:
            node.attacker_strength += per
        return True

    def _reinforce(self):
        cap = self._supply_capacity()
        if cap <= 0:
            return
        reinforce = cap * self.scenario.get("reinforcement_rate", 15.0)
        supply_nodes = [
            n for n in self.nodes.values()
            if n.controller == "ATTACKER"
            and (n.is_landing or n.type == "PORT_CITY" or n.has_airport)
        ]
        if supply_nodes:
            per = reinforce / len(supply_nodes)
            for node in supply_nodes:
                node.attacker_strength += per

    # ── 勝負判斷 ─────────────────────────────────────────────────────────────

    def _check_victory(self) -> Optional[str]:
        capital = self.nodes.get(self.victory_node)
        if capital and capital.controller == "ATTACKER":
            self._log("VICTORY", self.victory_node, f"🏴 {self.victory_label}！攻方大勝")
            return "ATTACKER_CAPITAL"

        atk_nodes = [n for n in self.nodes.values() if n.controller == "ATTACKER"]
        live_atk = [n for n in self.nodes.values() if n.attacker_strength > 5.0]
        if not live_atk:
            self._log("DEFEAT", "", "🛡️ 攻方全軍覆沒，守方完勝")
            return "DEFENDER_VICTORY"

        # 排除 landing_zone 基地（友軍出發點）才算實質佔領率
        contested_nodes = [n for n in self.nodes.values() if not n.is_landing]
        contested_atk = [n for n in contested_nodes if n.controller == "ATTACKER"]
        total = len(contested_nodes) or 1
        pct = len(contested_atk) / total
        if pct > 0.65:
            self._log("VICTORY", "", f"🚩 攻方控制 {pct*100:.0f}% 節點，實質勝利")
            return "ATTACKER_MAJOR"

        return None

    # ── 主模擬裁決接口 ───────────────────────────────────────────────────────

    def finalize(self, main_outcome: str) -> None:
        """主模擬結束時呼叫，依主模擬 outcome 調整節點狀態，確保兩系統敘事一致。
        只執行一次（_finalized 旗標防重入）。

        main_outcome 對應動作：
          ROC_WIN                → 清空所有 ATTACKER 節點（PLA 島上部隊已全滅）
          STALEMATE /
          NEGOTIATED_CEASEFIRE /
          NUCLEAR_COERCION       → 保留節點，記錄停火事件
          PLA_WIN /
          POLITICAL_COLLAPSE /
          ECONOMIC_SURRENDER     → 保留節點，記錄政治勝利事件
        """
        if self._finalized:
            return
        self._finalized = True
        self._main_outcome = main_outcome

        if main_outcome == "ROC_WIN":
            for node in self.nodes.values():
                if node.controller in ("ATTACKER", "CONTESTED"):
                    node.controller = "DEFENDER"
                    node.attacker_strength = 0.0
            self._log("ATTACKER_ANNIHILATED", "",
                      "💀 主模擬：PLA 島上部隊全滅，所有佔領地點失守")

        elif main_outcome in ("STALEMATE", "NEGOTIATED_CEASEFIRE", "NUCLEAR_COERCION",
                              "INTERNATIONAL_CEASEFIRE"):
            self._log("CEASEFIRE", "",
                      f"🕊️ 停火協議生效，地面控制線凍結（{main_outcome}）")

        elif main_outcome in ("PLA_WIN", "POLITICAL_COLLAPSE", "ECONOMIC_SURRENDER"):
            self._log("POLITICAL_VICTORY", "",
                      f"🏴 政治勝利，地面戰鬥隨主力投降終止（{main_outcome}）")

    # ── 快照與結果 ───────────────────────────────────────────────────────────

    def _snapshot(self):
        atk_nodes = [n for n in self.nodes.values() if n.controller == "ATTACKER"]
        self.snapshots.append({
            "turn": self.turn,
            "attacker_nodes": len(atk_nodes),
            "defender_nodes": sum(1 for n in self.nodes.values() if n.controller == "DEFENDER"),
            "contested_nodes": sum(1 for n in self.nodes.values() if n.controller == "CONTESTED"),
            "urban_captured": sum(1 for n in atk_nodes if n.type == "URBAN"),
            "port_captured": sum(1 for n in atk_nodes if n.type == "PORT_CITY"),
            "airport_captured": sum(1 for n in atk_nodes if n.has_airport),
            "supply_capacity": round(self._supply_capacity(), 1),
            "total_atk_strength": round(sum(n.attacker_strength for n in self.nodes.values()), 1),
            "total_def_strength": round(sum(n.defender_strength for n in self.nodes.values()), 1),
        })

    def _build_result(self) -> dict:
        atk_nodes = [n for n in self.nodes.values() if n.controller == "ATTACKER"]
        # 佔領率排除 landing_zone 友軍基地，只計真實爭奪節點
        contested = [n for n in self.nodes.values() if not n.is_landing]
        contested_atk = [n for n in contested if n.controller == "ATTACKER"]
        total = len(self.nodes)
        pct = len(contested_atk) / (len(contested) or 1)

        capital = self.nodes.get(self.victory_node)
        capital_captured = bool(capital and capital.controller == "ATTACKER")

        urban_cap = [n for n in atk_nodes if n.type == "URBAN"]
        port_cap = [n for n in atk_nodes if n.type == "PORT_CITY"]

        # 勝利等級
        if capital_captured:
            outcome = "ATTACKER_CAPITAL"
            grade = "A"
        elif pct > 0.50:
            outcome = "ATTACKER_MAJOR"
            grade = "B"
        elif pct > 0.30:
            outcome = "ATTACKER_PARTIAL"
            grade = "C"
        elif pct > 0.10:
            outcome = "DEFENDER_HOLDS"
            grade = "D"
        else:
            outcome = "DEFENDER_VICTORY"
            grade = "F"

        annihilated = [e for e in self.events if e["type"] in ("ANNIHILATED", "ATTACKER_ANNIHILATED")]
        captured_events = [e for e in self.events if e["type"] == "CAPTURED"]

        _ceasefire_outcomes = ("STALEMATE", "NEGOTIATED_CEASEFIRE", "NUCLEAR_COERCION",
                               "INTERNATIONAL_CEASEFIRE")
        _political_win = ("PLA_WIN", "POLITICAL_COLLAPSE", "ECONOMIC_SURRENDER")

        return {
            "scenario_id": self.scenario.get("scenario_id", "CUSTOM"),
            "doctrine": self.doctrine,
            "doctrine_name": DOCTRINE_NAMES.get(self.doctrine, self.doctrine),
            "outcome": outcome,
            "grade": grade,
            "main_outcome": self._main_outcome,
            "turns_elapsed": self.turn,
            "max_turns": self.max_turns,
            "territory": {
                "attacker_nodes": len(contested_atk),
                "defender_nodes": sum(1 for n in contested if n.controller == "DEFENDER"),
                "total_nodes": len(contested),
                "attacker_pct": round(pct * 100, 1),
                "ceasefire": self._main_outcome in _ceasefire_outcomes,
                "political_victory": self._main_outcome in _political_win,
            },
            "objectives": {
                "capital_captured": capital_captured,
                "capital_node": self.victory_node,
                "capital_label": self.victory_label,
                "urban_captured_count": len(urban_cap),
                "port_captured_count": len(port_cap),
                "urban_captured_names": [n.name for n in urban_cap],
                "port_captured_names": [n.name for n in port_cap],
                "airport_captured_count": sum(1 for n in atk_nodes if n.has_airport),
            },
            "casualties": {
                "attacker_total": round(self.attacker_total_casualties, 0),
                "defender_total": round(self.defender_total_casualties, 0),
                "annihilations": len(annihilated),
            },
            "supply_capacity_final": round(self._supply_capacity(), 1),
            "node_states": [n.to_dict() for n in self.nodes.values()],
            "turn_snapshots": self.snapshots,
            "key_events": [
                e for e in self.events
                if e["type"] in ("CAPTURED", "ANNIHILATED", "ATTACKER_ANNIHILATED",
                                 "VICTORY", "DEFEAT", "SUPPLY_CUT", "LANDING")
            ][-40:],
        }

    # ── 工具 ────────────────────────────────────────────────────────────────

    def _log(self, event_type: str, location: str, message: str):
        name = self.nodes[location].name if location in self.nodes else location
        self.events.append({
            "turn": self.turn,
            "type": event_type,
            "location": location,
            "location_name": name,
            "message": message,
        })


# ─── Monte Carlo ──────────────────────────────────────────────────────────────

def run_ground_monte_carlo(scenario: dict, n: int = 50) -> dict:
    """對同一情景跑 n 次，統計勝率與關鍵指標分佈"""
    outcomes: dict[str, int] = {}
    grades: dict[str, int] = {}
    taipei_seized = 0
    turns_list: list[int] = []
    atk_cas_list: list[float] = []
    territory_pct_list: list[float] = []

    for i in range(n):
        eng = GroundCombatEngine(scenario, seed=i)
        r = eng.run()

        out = r["outcome"]
        gr = r["grade"]
        outcomes[out] = outcomes.get(out, 0) + 1
        grades[gr] = grades.get(gr, 0) + 1

        if r["objectives"]["capital_captured"]:
            taipei_seized += 1
        turns_list.append(r["turns_elapsed"])
        atk_cas_list.append(r["casualties"]["attacker_total"])
        territory_pct_list.append(r["territory"]["attacker_pct"])

    avg = lambda lst: round(sum(lst) / len(lst), 1) if lst else 0

    return {
        "scenario_id": scenario.get("scenario_id", "CUSTOM"),
        "doctrine": scenario.get("advance_doctrine", "CAPITAL_RUSH"),
        "n": n,
        "outcome_counts": outcomes,
        "grade_counts": grades,
        "capital_seizure_rate": round(taipei_seized / n * 100, 1),
        "avg_turns": avg(turns_list),
        "avg_attacker_casualties": avg(atk_cas_list),
        "avg_territory_pct": avg(territory_pct_list),
    }
