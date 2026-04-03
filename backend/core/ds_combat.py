"""
Desert Storm Combat Engine — Operation Desert Storm 1991
Coalition (US-led) vs Iraq

完全獨立引擎，不依賴台海或美伊引擎。
兩階段：空戰 T1-T20 + 地面戰 T21-T32
每天3回合（地面戰），空戰每2天1回合
"""
import random
import math
from typing import Optional

# ── 目標設施 ─────────────────────────────────────────────────────────────────
FACILITY_DATA = {
    "IQ_BAGHDAD_C2": {
        "name": "巴格達指揮中心",
        "hp": 1.0, "hardness": 0.70, "priority": "T1",
        "region": "BAGHDAD",
        "notes": "F-117首波目標，癱瘓即斷絕伊軍指揮鏈",
    },
    "IQ_AD_NETWORK": {
        "name": "防空雷達網（SA-2/3/6）",
        "hp": 1.0, "hardness": 0.50, "priority": "T1",
        "region": "IRAQ_CENTRAL",
        "notes": "首週打擊重心，癱瘓後聯軍取得完全空優",
    },
    "IQ_SCUD_WEST": {
        "name": "Scud飛彈發射陣地",
        "hp": 1.0, "hardness": 0.40, "priority": "T1",
        "region": "IRAQ_WEST",
        "notes": "威脅以色列與沙烏地，政治壓力來源",
    },
    "IQ_LOGISTICS": {
        "name": "後勤補給樞紐（巴士拉）",
        "hp": 1.0, "hardness": 0.35, "priority": "T2",
        "region": "BASRA",
        "notes": "切斷科威特占領軍補給線",
    },
    "IQ_RGFC_POSITIONS": {
        "name": "共和國衛隊裝甲集結區",
        "hp": 1.0, "hardness": 0.55, "priority": "T2",
        "region": "KUWAIT_NORTH",
        "notes": "精銳T-72，地面戰前必須削弱",
    },
    "IQ_KUWAIT_OCC": {
        "name": "科威特城占領軍",
        "hp": 1.0, "hardness": 0.30, "priority": "T2",
        "region": "KUWAIT_CITY",
        "notes": "士氣低落正規軍，空襲後戰力大幅崩潰",
    },
    "IQ_BASRA_BRIDGES": {
        "name": "巴士拉橋梁群",
        "hp": 1.0, "hardness": 0.35, "priority": "T3",
        "region": "BASRA",
        "notes": "切斷伊軍撤退路線，決定共和衛隊逃脫率",
    },
    "IQ_AIRBASE_NET": {
        "name": "伊拉克空軍基地群",
        "hp": 1.0, "hardness": 0.45, "priority": "T3",
        "region": "IRAQ_CENTRAL",
        "notes": "跑道炸毀後伊拉克空軍逃往伊朗",
    },
}

# ── 情景定義 ──────────────────────────────────────────────────────────────────
SCENARIO_DEFS = {
    "DS_HISTORICAL": {
        "name": "歷史重演（1991標準）",
        "strikes_per_turn_air": 7,
        "strikes_per_turn_ground": 4,
        "iraq_ad_mult": 1.0,
        "coastal_feint": True,
        "dp_scud_priority": "balanced",
        "dp_flanking_speed": "steady",
        "dp_ceasefire": "accept",
        "desc": "完全照歷史參數，預期標準聯軍勝利",
    },
    "DS_SCHWARZKOPF_IDEAL": {
        "name": "史瓦茲柯夫理想方案",
        "strikes_per_turn_air": 8,
        "strikes_per_turn_ground": 4,
        "iraq_ad_mult": 1.0,
        "coastal_feint": True,
        "dp_scud_priority": "balanced",
        "dp_flanking_speed": "fast",
        "dp_ceasefire": "reject",
        "desc": "加速推進、拒絕停火，嘗試完美合圍共和衛隊",
    },
    "DS_SCUD_CRISIS": {
        "name": "Scud危機（以色列壓力）",
        "strikes_per_turn_air": 7,
        "strikes_per_turn_ground": 4,
        "iraq_ad_mult": 1.0,
        "coastal_feint": True,
        "dp_scud_priority": "ignore_scud",
        "dp_flanking_speed": "steady",
        "dp_ceasefire": "accept",
        "desc": "忽略Scud陣地，測試以色列是否被迫參戰",
    },
    "DS_IRAQ_BEST": {
        "name": "伊拉克最佳抵抗",
        "strikes_per_turn_air": 6,
        "strikes_per_turn_ground": 3,
        "iraq_ad_mult": 1.3,
        "coastal_feint": False,
        "dp_scud_priority": "balanced",
        "dp_flanking_speed": "steady",
        "dp_ceasefire": "accept",
        "desc": "伊拉克防空增強、無海岸佯攻，測試伊軍上限",
    },
    "DS_RUSH": {
        "name": "極速閃電戰",
        "strikes_per_turn_air": 9,
        "strikes_per_turn_ground": 5,
        "iraq_ad_mult": 0.8,
        "coastal_feint": True,
        "dp_scud_priority": "scud_first",
        "dp_flanking_speed": "fast",
        "dp_ceasefire": "reject",
        "desc": "最大火力、全速推進，壓縮至最短時間",
    },
}

# ── 地區鄰接（地面突擊路線）────────────────────────────────────────────────
GROUND_ADJACENCY = {
    "SAUDI_FAR_WEST":  ["IRAQ_WEST"],
    "SAUDI_WEST":      ["IRAQ_WEST", "KUWAIT_NORTH"],
    "SAUDI_NORTH":     ["KUWAIT_NORTH", "KUWAIT_CITY"],
    "SAUDI_NORTHEAST": ["KUWAIT_CITY", "KUWAIT_COAST"],
    "PERSIAN_GULF":    ["KUWAIT_COAST"],
    "KUWAIT_NORTH":    ["BASRA", "KUWAIT_CITY"],
    "IRAQ_WEST":       ["IRAQ_CENTRAL", "BASRA"],
}

# ── 引擎主體 ──────────────────────────────────────────────────────────────────
class DSCombatEngine:
    """Desert Storm 兩階段戰役引擎"""

    AIR_PHASE_TURNS = 20   # T1–T20，每回合=2天
    GROUND_PHASE_TURNS = 12  # T21–T32，每回合=8小時（3回合/天）
    TOTAL_TURNS = 32

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)

    # ─────────────────────────────────────────────────────────────────────────
    def _init_state(self, scenario: dict) -> dict:
        facilities = {k: {"hp": v["hp"], "priority": v["priority"], "name": v["name"], "region": v["region"]}
                      for k, v in FACILITY_DATA.items()}

        coalition_units = {
            "US_VII_CORPS":    {"strength": 0.95, "region": "SAUDI_NORTH",     "type": "ARMOR",    "name": "第7軍裝甲"},
            "US_XVIII_CORPS":  {"strength": 0.90, "region": "SAUDI_WEST",      "type": "AIRBORNE", "name": "第18空降軍"},
            "US_MARINES":      {"strength": 0.88, "region": "SAUDI_NORTHEAST", "type": "INFANTRY", "name": "海軍陸戰隊"},
            "UK_1ST_ARMOR":    {"strength": 0.88, "region": "SAUDI_NORTHEAST", "type": "ARMOR",    "name": "英軍第1裝甲師"},
            "FR_6TH_ARMOR":    {"strength": 0.82, "region": "SAUDI_FAR_WEST",  "type": "ARMOR",    "name": "法軍第6裝甲師"},
            "EG_2ND_CORPS":    {"strength": 0.75, "region": "SAUDI_NORTH",     "type": "INFANTRY", "name": "埃及第2軍"},
            "SA_JFC":          {"strength": 0.72, "region": "SAUDI_NORTHEAST", "type": "INFANTRY", "name": "沙烏地聯合部隊"},
            "KW_EXILE":        {"strength": 0.55, "region": "SAUDI_NORTH",     "type": "INFANTRY", "name": "科威特流亡部隊"},
        }

        iraq_units = {
            "IQ_RGFC_NORTH":   {"strength": 0.85, "region": "KUWAIT_NORTH",  "type": "ARMOR",      "name": "共和國衛隊"},
            "IQ_KUWAIT_OCC":   {"strength": 0.65, "region": "KUWAIT_CITY",   "type": "INFANTRY",   "name": "科威特占領軍"},
            "IQ_BASRA_DEF":    {"strength": 0.70, "region": "BASRA",         "type": "INFANTRY",   "name": "巴士拉防衛"},
            "IQ_AD_NETWORK":   {"strength": 0.72, "region": "IRAQ_CENTRAL",  "type": "AIR_DEFENSE","name": "防空系統"},
            "IQ_SCUD_WEST":    {"strength": 0.80, "region": "IRAQ_WEST",     "type": "MISSILE",    "name": "Scud部隊"},
            "IQ_COASTAL":      {"strength": 0.60, "region": "KUWAIT_COAST",  "type": "INFANTRY",   "name": "海岸防衛"},
            "IQ_AIR_FORCE":    {"strength": 0.40, "region": "IRAQ_CENTRAL",  "type": "AIR",        "name": "伊拉克空軍"},
        }

        return {
            "turn": 0,
            "phase": "AIR",       # AIR → GROUND
            "facilities": facilities,
            "coalition_units": coalition_units,
            "iraq_units": iraq_units,
            "scud_pressure": 0,       # 以色列政治壓力 0-100
            "israel_intervened": False,
            "arab_coalition_intact": True,
            "coalition_casualties": 0,
            "iraq_casualties": 0,
            "kuwait_liberation": 0.0, # 0.0 → 1.0
            "rgfc_escaped": 0.0,      # 共和國衛隊逃脫率
            "bridges_intact": True,
            "coastal_feint_active": scenario.get("coastal_feint", True),
            "iraq_ad_mult": scenario.get("iraq_ad_mult", 1.0),
            "log": [],
            "events": [],
            "outcome": None,
            "victory_grade": None,
        }

    # ─────────────────────────────────────────────────────────────────────────
    def _get_intercept_rate(self, state: dict, turn: int) -> float:
        """防空攔截率隨空襲回合衰減"""
        ad_strength = state["iraq_units"]["IQ_AD_NETWORK"]["strength"]
        base = 0.05 * state["iraq_ad_mult"]
        # 攔截率隨AD單位強度線性縮放
        return base * ad_strength

    # ─────────────────────────────────────────────────────────────────────────
    def _air_strike(self, state: dict, turn: int, strikes: int, priority: str) -> list:
        """空戰階段打擊目標"""
        events = []
        intercept = self._get_intercept_rate(state, turn)

        # 根據優先策略排序目標
        if priority == "scud_first":
            order = ["IQ_SCUD_WEST", "IQ_AD_NETWORK", "IQ_BAGHDAD_C2",
                     "IQ_RGFC_POSITIONS", "IQ_LOGISTICS", "IQ_KUWAIT_OCC",
                     "IQ_BASRA_BRIDGES", "IQ_AIRBASE_NET"]
        elif priority == "ignore_scud":
            order = ["IQ_AD_NETWORK", "IQ_BAGHDAD_C2", "IQ_RGFC_POSITIONS",
                     "IQ_LOGISTICS", "IQ_KUWAIT_OCC", "IQ_BASRA_BRIDGES",
                     "IQ_AIRBASE_NET", "IQ_SCUD_WEST"]
        else:  # balanced (歷史)
            order = ["IQ_AD_NETWORK", "IQ_BAGHDAD_C2", "IQ_SCUD_WEST",
                     "IQ_LOGISTICS", "IQ_RGFC_POSITIONS", "IQ_KUWAIT_OCC",
                     "IQ_BASRA_BRIDGES", "IQ_AIRBASE_NET"]

        remaining = strikes
        for fac_id in order:
            if remaining <= 0:
                break
            fac = state["facilities"][fac_id]
            if fac["hp"] <= 0.05:
                continue

            # 攔截檢查
            if self.rng.random() < intercept:
                events.append({"type": "intercept", "turn": turn,
                                "text": f"T{turn}: 伊軍防空攔截一波攻擊，本回合打擊效果降低"})
                remaining = max(0, remaining - 1)
                continue

            # 打擊傷害
            hardness = FACILITY_DATA[fac_id]["hardness"]
            base_dmg = self.rng.uniform(0.10, 0.22)
            dmg = base_dmg * (1.0 - hardness * 0.5)
            # 地面目標（占領軍/共衛陣地）在空戰階段最多削弱到 0.25，
            # 剩餘必須靠地面部隊打掉，符合歷史邏輯
            if fac_id in ("IQ_KUWAIT_OCC", "IQ_RGFC_POSITIONS") and state["phase"] == "AIR":
                fac["hp"] = max(0.25, fac["hp"] - dmg)
            else:
                fac["hp"] = max(0.0, fac["hp"] - dmg)
            remaining -= 1

            events.append({"type": "airstrike", "turn": turn, "target": fac_id,
                           "name": fac["name"], "hp_after": round(fac["hp"], 2),
                           "text": f"T{turn}: 空襲 [{fac['name']}] 傷害 -{dmg:.0%}，剩餘 {fac['hp']:.0%}"})

            # 防空網受損 → 攔截率下降（反映在AD strength）
            if fac_id == "IQ_AD_NETWORK":
                state["iraq_units"]["IQ_AD_NETWORK"]["strength"] = max(
                    0.0, state["iraq_units"]["IQ_AD_NETWORK"]["strength"] - 0.06)

        return events

    # ─────────────────────────────────────────────────────────────────────────
    def _scud_launch(self, state: dict, turn: int) -> list:
        """Scud發射 → 累積以色列政治壓力"""
        events = []
        scud = state["iraq_units"]["IQ_SCUD_WEST"]
        scud_fac = state["facilities"]["IQ_SCUD_WEST"]

        if scud_fac["hp"] <= 0.1:
            return events  # 陣地被摧毀

        # 每空戰回合有機會發射
        if self.rng.random() < 0.65:
            hit_israel = self.rng.random() < 0.30
            if hit_israel and not state["israel_intervened"]:
                state["scud_pressure"] = min(100, state["scud_pressure"] + 25)
                events.append({"type": "scud_hit", "turn": turn,
                               "scud_pressure": state["scud_pressure"],
                               "text": f"T{turn}: Scud命中以色列！政治壓力 {state['scud_pressure']}/100"})

                if state["scud_pressure"] >= 100:
                    state["israel_intervened"] = True
                    state["arab_coalition_intact"] = False
                    # Arab成員戰力-20%
                    for uid in ["EG_2ND_CORPS", "SA_JFC"]:
                        state["coalition_units"][uid]["strength"] *= 0.80
                    events.append({"type": "israel_intervenes", "turn": turn,
                                   "text": f"T{turn}: 以色列宣布反擊！阿拉伯聯盟動搖，埃及沙烏地戰力-20%"})
            else:
                events.append({"type": "scud_miss", "turn": turn,
                               "text": f"T{turn}: Scud發射但未命中目標，壓力維持 {state['scud_pressure']}/100"})

        return events

    # ─────────────────────────────────────────────────────────────────────────
    def _coastal_feint(self, state: dict, turn: int) -> list:
        """海岸佯攻：牽制伊軍，降低科威特城防禦"""
        if not state["coastal_feint_active"]:
            return []
        events = []
        # 只在地面戰前生效
        if turn <= self.AIR_PHASE_TURNS:
            coast = state["iraq_units"]["IQ_COASTAL"]
            fac = state["facilities"]["IQ_KUWAIT_OCC"]
            # 佯攻持續牽制海岸部隊，輕微削弱城內防禦
            fac["hp"] = max(fac["hp"] - 0.01, fac["hp"])
            events.append({"type": "coastal_feint", "turn": turn,
                           "text": f"T{turn}: 海岸佯攻持續牽制 {coast['name']}，科威特城防禦壓力分散"})
        return events

    # ─────────────────────────────────────────────────────────────────────────
    def _ground_assault(self, state: dict, turn: int, ground_turn: int,
                        flanking_speed: str) -> list:
        """地面戰：聯軍各部隊推進攻擊"""
        events = []

        # 速度modifier
        speed_mod = 1.3 if flanking_speed == "fast" else 1.0

        # 後勤風險（快速推進有機率出問題）
        if flanking_speed == "fast" and self.rng.random() < 0.20:
            speed_mod = 0.8
            events.append({"type": "logistics_risk", "turn": turn,
                           "text": f"T{turn}: 快速推進導致後勤延伸，本回合推進效率下降"})

        # 地面回合進度（ground_turn 1-12）
        progress_base = ground_turn / 12.0 * speed_mod

        # 各部隊攻擊可達區域目標
        assault_map = {
            "US_VII_CORPS":   ["IQ_RGFC_POSITIONS", "IQ_KUWAIT_OCC"],
            "US_XVIII_CORPS": ["IQ_SCUD_WEST", "IQ_LOGISTICS"],
            "US_MARINES":     ["IQ_KUWAIT_OCC"],
            "UK_1ST_ARMOR":   ["IQ_RGFC_POSITIONS"],
            "FR_6TH_ARMOR":   ["IQ_BASRA_BRIDGES", "IQ_LOGISTICS"],
            "EG_2ND_CORPS":   ["IQ_KUWAIT_OCC"],
            "SA_JFC":         ["IQ_KUWAIT_OCC"],
            "KW_EXILE":       ["IQ_KUWAIT_OCC"],
        }

        for unit_id, targets in assault_map.items():
            unit = state["coalition_units"][unit_id]
            if unit["strength"] < 0.2:
                continue

            for fac_id in targets:
                fac = state["facilities"][fac_id]
                if fac["hp"] <= 0.0:
                    continue

                # 伊拉克地面抵抗
                iraq_resistance = 0.0
                if fac_id in ("IQ_RGFC_POSITIONS",):
                    iraq_resistance = state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] * 0.30
                elif fac_id in ("IQ_KUWAIT_OCC",):
                    iraq_resistance = state["iraq_units"]["IQ_KUWAIT_OCC"]["strength"] * 0.15

                dmg = self.rng.uniform(0.08, 0.20) * unit["strength"] * speed_mod
                dmg = max(0.0, dmg - iraq_resistance)
                fac["hp"] = max(0.0, fac["hp"] - dmg)

                # 伊拉克單位損耗（RGFC 每回合只扣一次，避免多單位疊加）
                if fac_id == "IQ_RGFC_POSITIONS":
                    state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] = max(
                        0.0, state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] - 0.02)
                if fac_id == "IQ_KUWAIT_OCC":
                    state["iraq_units"]["IQ_KUWAIT_OCC"]["strength"] = max(
                        0.0, state["iraq_units"]["IQ_KUWAIT_OCC"]["strength"] - 0.05)

                if dmg > 0.01:
                    events.append({"type": "ground_assault", "turn": turn,
                                   "unit": unit["name"], "target": fac["name"],
                                   "hp_after": round(fac["hp"], 2),
                                   "text": f"T{turn}: {unit['name']} 突擊 [{fac['name']}] -{dmg:.0%}，剩餘 {fac['hp']:.0%}"})
                break  # 每回合每單位打一個目標

        # 更新科威特解放進度
        occ_hp = state["facilities"]["IQ_KUWAIT_OCC"]["hp"]
        north_hp = state["facilities"]["IQ_RGFC_POSITIONS"]["hp"]
        state["kuwait_liberation"] = round(
            ((1.0 - occ_hp) * 0.6 + (1.0 - north_hp) * 0.4), 3)

        # 73 Easting（第3天第1回合）
        if ground_turn == 7:
            rgfc_loss = self.rng.uniform(0.10, 0.18)
            state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] = max(
                0.0, state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] - rgfc_loss)
            state["facilities"]["IQ_RGFC_POSITIONS"]["hp"] = max(
                0.0, state["facilities"]["IQ_RGFC_POSITIONS"]["hp"] - 0.15)
            events.append({"type": "major_battle", "turn": turn, "battle": "73_EASTING",
                           "text": f"T{turn}: ⚔️ 73 Easting 戰鬥！第2裝甲騎兵團重創共和衛隊，坦克損失慘重"})

        # Medina Ridge（第4天第1回合）
        if ground_turn == 10:
            rgfc_loss = self.rng.uniform(0.12, 0.20)
            state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] = max(
                0.0, state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] - rgfc_loss)
            state["facilities"]["IQ_RGFC_POSITIONS"]["hp"] = max(
                0.0, state["facilities"]["IQ_RGFC_POSITIONS"]["hp"] - 0.18)
            events.append({"type": "major_battle", "turn": turn, "battle": "MEDINA_RIDGE",
                           "text": f"T{turn}: ⚔️ Medina Ridge 決戰！第1裝甲師對決共和衛隊精銳，伊軍損失慘重"})

        return events

    # ─────────────────────────────────────────────────────────────────────────
    def _ceasefire_decision(self, state: dict, turn: int, dp_ceasefire: str) -> list:
        """T31收到停火壓力"""
        events = []
        rgfc = state["iraq_units"]["IQ_RGFC_NORTH"]

        if dp_ceasefire == "accept":
            # 歷史：RGFC 殘存部隊大部分逃脫（橋梁未完全炸毀）
            escaped = min(0.85, rgfc["strength"] * 0.80 + 0.20)
            state["rgfc_escaped"] = round(escaped, 2)
            events.append({"type": "ceasefire", "turn": turn, "accepted": True,
                           "rgfc_escaped": state["rgfc_escaped"],
                           "text": f"T{turn}: 🕊️ 接受停火協議。共和國衛隊逃脫率 {state['rgfc_escaped']:.0%}，日後成隱患"})
        else:
            # 繼續追擊，爭取完整合圍
            extra_dmg = self.rng.uniform(0.12, 0.22)
            state["facilities"]["IQ_BASRA_BRIDGES"]["hp"] = max(
                0.0, state["facilities"]["IQ_BASRA_BRIDGES"]["hp"] - extra_dmg)
            escaped = rgfc["strength"] * 0.25
            state["rgfc_escaped"] = round(escaped, 2)
            events.append({"type": "ceasefire", "turn": turn, "accepted": False,
                           "rgfc_escaped": state["rgfc_escaped"],
                           "text": f"T{turn}: 🚀 拒絕停火，繼續追擊！炸毀巴士拉橋梁，共和國衛隊逃脫率降至 {state['rgfc_escaped']:.0%}"})

        return events

    # ─────────────────────────────────────────────────────────────────────────
    def _check_outcome(self, state: dict) -> Optional[dict]:
        """多級勝利條件判斷"""
        kw_lib = state["kuwait_liberation"]
        rgfc_str = state["iraq_units"]["IQ_RGFC_NORTH"]["strength"]
        c2_hp = state["facilities"]["IQ_BAGHDAD_C2"]["hp"]
        ad_hp = state["facilities"]["IQ_AD_NETWORK"]["hp"]
        bridge_hp = state["facilities"]["IQ_BASRA_BRIDGES"]["hp"]
        cas = state["coalition_casualties"]
        escaped = state["rgfc_escaped"]
        israel = state["israel_intervened"]
        arab = state["arab_coalition_intact"]
        turn = state["turn"]

        # ── 伊拉克勝利 ──────────────────────────────────────────────────────
        if israel and not arab:
            return {"outcome": "IRAQ_POLITICAL_WIN",
                    "grade": "伊拉克政治勝利",
                    "text": "以色列介入，阿拉伯聯盟瓦解。薩達姆達到最終目標。"}

        if cas >= 5000:
            return {"outcome": "IRAQ_ATTRIT_WIN",
                    "grade": "伊拉克消耗勝利",
                    "text": f"聯軍傷亡 {cas:,} 人，政治壓力迫使停戰。"}

        if turn >= self.TOTAL_TURNS and kw_lib < 0.50:
            return {"outcome": "IRAQ_TIME_WIN",
                    "grade": "伊拉克時間勝利",
                    "text": "超過100小時未能解放科威特，國際輿論壓力引發停火。"}

        # ── 聯軍勝利（需科威特解放，且必須已過停火決策點 ground_turn>=11）──
        # 在 state 中用 ceasefire_done 旗標標記
        ceasefire_done = state.get("ceasefire_done", False)
        in_ground = state["phase"] == "GROUND"
        if kw_lib >= 0.90 and (ceasefire_done or not in_ground):
            # 完全勝利：RGFC 幾乎殲滅 + 逃脫極少
            if escaped <= 0.15 and rgfc_str <= 0.15:
                return {"outcome": "COALITION_PERFECT_WIN",
                        "grade": "完全勝利（史瓦茲柯夫理想）",
                        "text": f"科威特解放，共和國衛隊殲滅，逃脫率僅 {escaped:.0%}。完美合圍，超越歷史結果。"}

            # 有限勝利：RGFC 大量逃脫（歷史Bush停火結果）
            if escaped >= 0.45:
                return {"outcome": "COALITION_LIMITED_WIN",
                        "grade": "有限勝利（Bush停火過早）",
                        "text": f"科威特解放，但共和國衛隊逃脫率 {escaped:.0%}，日後成禍根（1994年危機）。"}

            # 標準勝利：RGFC 大幅削弱，逃脫有限
            if rgfc_str <= 0.40 and cas < 2000 and arab:
                return {"outcome": "COALITION_FULL_WIN",
                        "grade": "標準勝利",
                        "text": f"科威特解放，共和國衛隊重創，聯盟維持完整，傷亡 {cas:,} 人。"}

            return {"outcome": "COALITION_POLITICAL_WIN",
                    "grade": "政治勝利",
                    "text": f"科威特解放，聯盟維持，傷亡 {cas:,} 人。軍事不完整但政治目標達成。"}

        return None  # 未結束

    # ─────────────────────────────────────────────────────────────────────────
    def auto_run_with_scenario(self, scenario: dict, seed: Optional[int] = None) -> dict:
        """直接傳入 scenario dict 執行（供 API overrides 使用）"""
        if seed is not None:
            self.rng = random.Random(seed)
        if not scenario.get("name"):
            scenario = dict(scenario)
            scenario.setdefault("name", "自定情景")

        state = self._init_state(scenario)
        all_events = []

        dp_scud = scenario["dp_scud_priority"]
        dp_speed = scenario["dp_flanking_speed"]
        dp_cease = scenario["dp_ceasefire"]

        # 空戰階段
        for t in range(1, self.AIR_PHASE_TURNS + 1):
            state["turn"] = t
            evts = self._air_strike(state, t, scenario["strikes_per_turn_air"], dp_scud)
            all_events.extend(evts)
            state["log"].extend([e["text"] for e in evts])
            if state["facilities"]["IQ_SCUD_WEST"]["hp"] > 0.1:
                evts = self._scud_launch(state, t)
                all_events.extend(evts)
                state["log"].extend([e["text"] for e in evts])
            if state["coastal_feint_active"]:
                evts = self._coastal_feint(state, t)
                all_events.extend(evts)
            if t >= 10:
                fac = state["facilities"]["IQ_RGFC_POSITIONS"]
                b52_dmg = self.rng.uniform(0.02, 0.04)
                fac["hp"] = max(0.25, fac["hp"] - b52_dmg)
                state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] = max(
                    0.0, state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] - 0.01)
            result = self._check_outcome(state)
            if result:
                state["outcome"] = result["outcome"]
                state["victory_grade"] = result["grade"]
                state["phase_ended"] = "AIR"
                return self._build_result(state, scenario, all_events)

        # 地面戰階段（與 auto_run 保持一致）
        for gt in range(1, self.GROUND_PHASE_TURNS + 1):
            t = self.AIR_PHASE_TURNS + gt
            state["turn"] = t
            state["phase"] = "GROUND"

            # 持續空中支援
            cas_strikes = max(2, scenario["strikes_per_turn_ground"])
            evts = self._air_strike(state, t, cas_strikes, "balanced")
            all_events.extend(evts)
            state["log"].extend([e["text"] for e in evts])

            # 地面突擊
            evts = self._ground_assault(state, t, gt, dp_speed)
            all_events.extend(evts)
            state["log"].extend([e["text"] for e in evts])

            # 聯軍傷亡（每回合累加）
            cas_this_turn = int(self.rng.uniform(30, 120))
            if state["israel_intervened"]:
                cas_this_turn = int(cas_this_turn * 1.5)
            state["coalition_casualties"] += cas_this_turn

            # 停火決策（僅 gt==11 觸發一次）
            if gt == 11:
                evts = self._ceasefire_decision(state, t, dp_cease)
                all_events.extend(evts)
                state["log"].extend([e["text"] for e in evts])
                state["ceasefire_done"] = True

            result = self._check_outcome(state)
            if result:
                state["outcome"] = result["outcome"]
                state["victory_grade"] = result["grade"]
                state["phase_ended"] = "GROUND"
                return self._build_result(state, scenario, all_events)

        # 強制結算
        if state["rgfc_escaped"] == 0.0:
            rgfc = state["iraq_units"]["IQ_RGFC_NORTH"]
            state["rgfc_escaped"] = round(rgfc["strength"] * 0.5, 2)
        state["ceasefire_done"] = True
        result = self._check_outcome(state)
        if result:
            state["outcome"] = result["outcome"]
            state["victory_grade"] = result["grade"]
        else:
            state["outcome"] = "STALEMATE"
            state["victory_grade"] = "膠著"
        state["phase_ended"] = "GROUND"
        return self._build_result(state, scenario, all_events)

    def _build_result(self, state, scenario, all_events):
        return {
            "outcome": state["outcome"],
            "victory_grade": state["victory_grade"],
            "scenario_name": scenario.get("name", ""),
            "phase_ended": state.get("phase_ended", ""),
            "total_turns": state["turn"],
            "kuwait_liberation": round(state.get("kuwait_liberation", 0), 3),
            "rgfc_escaped": round(state.get("rgfc_escaped", 0), 3),
            "scud_pressure": round(state["scud_pressure"], 1),
            "coalition_casualties": state["coalition_casualties"],
            "israel_intervened": state["israel_intervened"],
            "arab_coalition_intact": state.get("arab_coalition_intact", True),
            "facilities": {k: {"hp": v["hp"], "name": v["name"], "priority": v["priority"],
                               "region": v["region"]}
                           for k, v in state["facilities"].items()},
            "coalition_units": {k: {"strength": v["strength"], "name": v["name"],
                                    "type": v["type"], "region": v["region"]}
                                for k, v in state["coalition_units"].items()},
            "iraq_units": {k: {"strength": v["strength"], "name": v["name"],
                               "type": v["type"], "region": v["region"]}
                           for k, v in state["iraq_units"].items()},
            "events": all_events,
            "log": state["log"],
        }

    def run_monte_carlo_with_scenario(self, scenario: dict, n: int = 50) -> dict:
        """接受 scenario dict 的蒙地卡羅版本"""
        outcomes, grades = {}, {}
        kw_libs, escaped_list, scud_list, cas_list = [], [], [], []
        for i in range(n):
            r = self.auto_run_with_scenario(dict(scenario), seed=i)
            oc = r["outcome"]
            outcomes[oc] = outcomes.get(oc, 0) + 1
            grades[r["victory_grade"]] = grades.get(r["victory_grade"], 0) + 1
            kw_libs.append(r["kuwait_liberation"])
            escaped_list.append(r["rgfc_escaped"])
            scud_list.append(r["scud_pressure"])
            cas_list.append(r["coalition_casualties"])
        def avg(lst): return round(sum(lst) / len(lst), 3)
        return {
            "scenario_id": scenario.get("name", "自定"),
            "n": n,
            "outcome_counts": outcomes,
            "grade_counts": grades,
            "avg_kuwait_liberation": avg(kw_libs),
            "avg_rgfc_escaped": avg(escaped_list),
            "avg_scud_pressure": avg(scud_list),
            "avg_coalition_casualties": int(avg(cas_list)),
            "win_rate": round(
                sum(v for k, v in outcomes.items() if "COALITION" in k) / n, 3),
        }

    def auto_run(self, scenario_id: str, seed: Optional[int] = None) -> dict:
        """執行完整兵推模擬"""
        if seed is not None:
            self.rng = random.Random(seed)

        scenario = SCENARIO_DEFS.get(scenario_id)
        if not scenario:
            raise ValueError(f"未知情景: {scenario_id}")

        state = self._init_state(scenario)
        all_events = []

        dp_scud = scenario["dp_scud_priority"]
        dp_speed = scenario["dp_flanking_speed"]
        dp_cease = scenario["dp_ceasefire"]

        # ── 空戰階段 T1–T20 ─────────────────────────────────────────────────
        for t in range(1, self.AIR_PHASE_TURNS + 1):
            state["turn"] = t

            # 空襲
            evts = self._air_strike(state, t, scenario["strikes_per_turn_air"], dp_scud)
            all_events.extend(evts)
            state["log"].extend([e["text"] for e in evts])

            # Scud發射
            if state["facilities"]["IQ_SCUD_WEST"]["hp"] > 0.1:
                evts = self._scud_launch(state, t)
                all_events.extend(evts)
                state["log"].extend([e["text"] for e in evts])

            # 海岸佯攻
            if state["coastal_feint_active"]:
                evts = self._coastal_feint(state, t)
                all_events.extend(evts)

            # B-52地毯轟炸共和國衛隊（T10+）
            if t >= 10:
                fac = state["facilities"]["IQ_RGFC_POSITIONS"]
                b52_dmg = self.rng.uniform(0.02, 0.04)
                # 地面部隊HP在空戰階段有下限保護，B-52也受同樣限制
                fac["hp"] = max(0.25, fac["hp"] - b52_dmg)
                # B-52 對共和衛隊戰力削弱（每回合 -0.01，10回合共 -0.10）
                state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] = max(
                    0.0, state["iraq_units"]["IQ_RGFC_NORTH"]["strength"] - 0.01)

            # 勝負判斷
            result = self._check_outcome(state)
            if result:
                state["outcome"] = result["outcome"]
                state["victory_grade"] = result["grade"]
                state["log"].append(result["text"])
                break

        # ── 地面戰階段 T21–T32 ──────────────────────────────────────────────
        if state["outcome"] is None:
            for gt in range(1, self.GROUND_PHASE_TURNS + 1):
                t = self.AIR_PHASE_TURNS + gt
                state["turn"] = t
                state["phase"] = "GROUND"

                # 持續空中支援
                cas_strikes = max(2, scenario["strikes_per_turn_ground"])
                evts = self._air_strike(state, t, cas_strikes, "balanced")
                all_events.extend(evts)
                state["log"].extend([e["text"] for e in evts])

                # 地面突擊
                evts = self._ground_assault(state, t, gt, dp_speed)
                all_events.extend(evts)
                state["log"].extend([e["text"] for e in evts])

                # 聯軍傷亡（地面戰）
                cas_this_turn = int(self.rng.uniform(30, 120))
                if state["israel_intervened"]:
                    cas_this_turn = int(cas_this_turn * 1.5)
                state["coalition_casualties"] += cas_this_turn

                # 停火決策（T31 = ground_turn 11）
                if gt == 11:
                    evts = self._ceasefire_decision(state, t, dp_cease)
                    all_events.extend(evts)
                    state["log"].extend([e["text"] for e in evts])
                    state["ceasefire_done"] = True

                # 勝負判斷
                result = self._check_outcome(state)
                if result:
                    state["outcome"] = result["outcome"]
                    state["victory_grade"] = result["grade"]
                    state["log"].append(result["text"])
                    break

            # 強制結算
            if state["outcome"] is None:
                # ceasefire 未觸發時補算逃脫率
                if state["rgfc_escaped"] == 0.0:
                    rgfc = state["iraq_units"]["IQ_RGFC_NORTH"]
                    state["rgfc_escaped"] = round(rgfc["strength"] * 0.5, 2)
                state["ceasefire_done"] = True
                result = self._check_outcome(state)
                if result:
                    state["outcome"] = result["outcome"]
                    state["victory_grade"] = result["grade"]
                else:
                    state["outcome"] = "STALEMATE"
                    state["victory_grade"] = "膠著"

        return {
            "scenario_id": scenario_id,
            "scenario_name": scenario["name"],
            "outcome": state["outcome"],
            "victory_grade": state["victory_grade"],
            "total_turns": state["turn"],
            "phase_ended": state["phase"],
            "kuwait_liberation": state["kuwait_liberation"],
            "rgfc_escaped": state["rgfc_escaped"],
            "scud_pressure": state["scud_pressure"],
            "israel_intervened": state["israel_intervened"],
            "arab_coalition_intact": state["arab_coalition_intact"],
            "coalition_casualties": state["coalition_casualties"],
            "facilities": {k: {"hp": v["hp"], "name": v["name"], "priority": v["priority"],
                               "region": v["region"]}
                           for k, v in state["facilities"].items()},
            "coalition_units": {k: {"strength": v["strength"], "name": v["name"],
                                    "type": v["type"], "region": v["region"]}
                                for k, v in state["coalition_units"].items()},
            "iraq_units": {k: {"strength": v["strength"], "name": v["name"],
                               "type": v["type"], "region": v["region"]}
                           for k, v in state["iraq_units"].items()},
            "events": all_events,
            "log": state["log"],
        }

    # ─────────────────────────────────────────────────────────────────────────
    def run_monte_carlo(self, scenario_id: str, n: int = 50) -> dict:
        """蒙地卡羅多次模擬"""
        outcomes = {}
        grades = {}
        kw_libs = []
        escaped_list = []
        scud_list = []
        cas_list = []

        for i in range(n):
            r = self.auto_run(scenario_id, seed=i)
            oc = r["outcome"]
            outcomes[oc] = outcomes.get(oc, 0) + 1
            grades[r["victory_grade"]] = grades.get(r["victory_grade"], 0) + 1
            kw_libs.append(r["kuwait_liberation"])
            escaped_list.append(r["rgfc_escaped"])
            scud_list.append(r["scud_pressure"])
            cas_list.append(r["coalition_casualties"])

        def avg(lst): return round(sum(lst) / len(lst), 3)

        return {
            "scenario_id": scenario_id,
            "n": n,
            "outcome_counts": outcomes,
            "grade_counts": grades,
            "avg_kuwait_liberation": avg(kw_libs),
            "avg_rgfc_escaped": avg(escaped_list),
            "avg_scud_pressure": avg(scud_list),
            "avg_coalition_casualties": int(avg(cas_list)),
            "win_rate": round(
                sum(1 for k, v in outcomes.items()
                    if "COALITION" in k for _ in range(v)) / n, 3),
        }
