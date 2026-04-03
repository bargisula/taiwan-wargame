"""Standalone Middle East combat engine.

完全獨立——不依賴、不修改台海 SimulationEngine 的任何程式碼。
"""
from __future__ import annotations

import random
import re
import yaml
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def _load_oob() -> dict:
    p = CONFIG_DIR / "middle_east_oob.yaml"
    if p.exists():
        with open(p, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def _clean_id(name: str) -> str:
    return re.sub(r"[^\w]", "_", name)[:28].strip("_")


# ── 伊朗核設施 / 戰略目標 ─────────────────────────────────────────────────
FACILITY_DATA: dict[str, dict] = {
    "IR_NATANZ_NUCLEAR":  {"name": "納坦茲鈾濃縮廠",   "hp": 1.0, "hardness": 0.75, "priority": 1, "region": "IRAN_CENTRAL"},
    "IR_FORDOW_NUCLEAR":  {"name": "福爾多地下設施",   "hp": 1.0, "hardness": 0.90, "priority": 1, "region": "IRAN_CENTRAL"},
    "IR_ISFAHAN_NUCLEAR": {"name": "伊斯法罕核研究",   "hp": 1.0, "hardness": 0.60, "priority": 2, "region": "IRAN_CENTRAL"},
    "IR_BUSHEHR_NUCLEAR": {"name": "布什爾核電廠",     "hp": 1.0, "hardness": 0.55, "priority": 2, "region": "IRAN_SOUTH"},
    "IR_TEHRAN_CMD":      {"name": "德黑蘭指揮中心",   "hp": 1.0, "hardness": 0.65, "priority": 2, "region": "IRAN_NORTH"},
    "IR_MISSILE_PARCHIN": {"name": "帕爾欽飛彈基地",   "hp": 1.0, "hardness": 0.70, "priority": 2, "region": "IRAN_CENTRAL"},
    "IR_BANDAR_ABBAS_NB": {"name": "班達爾阿巴斯海軍", "hp": 1.0, "hardness": 0.50, "priority": 3, "region": "IRAN_SOUTH"},
    "IR_KHARK_ISLAND":    {"name": "哈爾克島石油設施", "hp": 1.0, "hardness": 0.45, "priority": 3, "region": "IRAN_SOUTH"},
}

# 各區防空攔截機率（基準值，SEAD 後動態衰減）
IRAN_AD_BASE: dict[str, float] = {
    "IRAN_NORTH":   0.52,   # 原 0.65，美軍 SEAD 壓制後降低
    "IRAN_CENTRAL": 0.42,   # 原 0.55
    "IRAN_SOUTH":   0.28,   # 原 0.35
    "IRAN_WEST":    0.25,   # 原 0.30
    "IRAN_NW":      0.20,   # 原 0.25
}

# 美軍基地 / 航母（伊朗飛彈打擊目標）
US_BASE_DATA: dict[str, dict] = {
    "US_AL_UDEID_AB":            {"name": "烏代德空軍基地",   "hp": 1.0, "region": "QATAR",        "ad_cover": 0.72},
    "US_AL_DHAFRA_AB":           {"name": "阿爾達夫拉基地",   "hp": 1.0, "region": "UAE",          "ad_cover": 0.68},
    "US_5TH_FLEET_BAHRAIN":      {"name": "第五艦隊薩勒曼港", "hp": 1.0, "region": "BAHRAIN",      "ad_cover": 0.75},
    "USS_GERALD_FORD_CVN78":     {"name": "福特號航母打擊群",  "hp": 1.0, "region": "PERSIAN_GULF", "ad_cover": 0.88},
    "USS_ABRAHAM_LINCOLN_CVN72": {"name": "林肯號航母打擊群",  "hp": 1.0, "region": "ARABIAN_SEA",  "ad_cover": 0.85},
}

MAX_TURNS = 15
STRIKES_PER_TURN = 3

# ── 地面部隊地區鄰接表（從哪個部署地點可以打哪些設施區域）──────────────────
GROUND_ADJACENCY: dict[str, list[str]] = {
    "IRAQ":         ["IRAN_WEST", "IRAN_CENTRAL"],  # 從伊拉克推入西部 / 中部
    "KUWAIT":       ["IRAN_SOUTH", "IRAN_WEST"],    # 從科威特向南部 / 西部
    "PERSIAN_GULF": ["IRAN_SOUTH"],                 # 兩棲突擊南部海岸
    "ARABIAN_SEA":  ["IRAN_SOUTH"],                 # 兩棲
    "ISRAEL":       ["IRAN_WEST"],                  # 以色列方向（理論）
}

# ── 可新增單位目錄（force_overrides 用）────────────────────────────────────
# 每筆：unit 欄位進 us_units，如有 also_base=True 則同時進 us_bases
UNIT_CATALOG: dict[str, dict] = {
    # ── 航母打擊群 ────────────────────────────────────────────────────────
    "USS_GEORGE_WASHINGTON_CVN73": {
        "display_name":      "USS 喬治·華盛頓號 (CVN-73)",
        "category":          "CARRIER",
        "default_region":    "ARABIAN_SEA",
        "available_regions": ["ARABIAN_SEA", "PERSIAN_GULF", "RED_SEA"],
        "unit": {
            "id":        "USS_GEORGE_WASHINGTON_CVN73",
            "name":      "USS 喬治·華盛頓號 (CVN-73) 打擊群",
            "unit_type": "CARRIER_GROUP",
            "strength":  0.90,
            "firepower": 0.85,
            "defense":   0.70,
            "region":    "ARABIAN_SEA",
            "notes":     "Nimitz 級，F/A-18E/F × 44，第三艘部署航母",
        },
        "also_base": True,
        "base": {
            "name":     "華盛頓號航母打擊群",
            "hp":       1.0,
            "region":   "ARABIAN_SEA",
            "ad_cover": 0.85,
        },
    },
    "USS_DWIGHT_EISENHOWER_CVN69": {
        "display_name":      "USS 艾森豪號 (CVN-69)",
        "category":          "CARRIER",
        "default_region":    "RED_SEA",
        "available_regions": ["RED_SEA", "ARABIAN_SEA"],
        "unit": {
            "id":        "USS_DWIGHT_EISENHOWER_CVN69",
            "name":      "USS 艾森豪號 (CVN-69) 打擊群",
            "unit_type": "CARRIER_GROUP",
            "strength":  0.88,
            "firepower": 0.83,
            "defense":   0.70,
            "region":    "RED_SEA",
            "notes":     "Nimitz 級，紅海方向壓制胡塞武裝",
        },
        "also_base": True,
        "base": {
            "name":     "艾森豪號航母打擊群",
            "hp":       1.0,
            "region":   "RED_SEA",
            "ad_cover": 0.83,
        },
    },
    # ── 戰略轟炸機 ────────────────────────────────────────────────────────
    "B52H_EXTRA_SQUADRON": {
        "display_name":      "B-52H 額外中隊 (安德森)",
        "category":          "AIR",
        "default_region":    "GUAM",
        "available_regions": ["GUAM", "DIEGO_GARCIA"],
        "unit": {
            "id":        "B52H_EXTRA_SQUADRON",
            "name":      "B-52H 轟炸機中隊 (安德森空軍基地)",
            "unit_type": "AIR",
            "strength":  0.88,
            "firepower": 0.82,
            "defense":   0.15,
            "region":    "GUAM",
            "notes":     "ALCM 巡弋飛彈載台，防區外打擊",
        },
        "also_base": False,
    },
    # ── 地面 / 空降 ───────────────────────────────────────────────────────
    "US_82ND_AIRBORNE": {
        "display_name":      "第82空降師",
        "category":          "GROUND",
        "default_region":    "KUWAIT",
        "available_regions": ["KUWAIT", "QATAR", "IRAQ"],
        "unit": {
            "id":        "US_82ND_AIRBORNE",
            "name":      "第82空降師 (快速部署)",
            "unit_type": "GROUND",
            "strength":  0.85,
            "firepower": 0.70,
            "defense":   0.55,
            "region":    "KUWAIT",
            "notes":     "18小時全球部署，Turn 7+ 可執行空降作戰",
        },
        "also_base": False,
    },
    "US_MEF_AMPHIBIOUS": {
        "display_name":      "海軍陸戰隊遠征部隊 (MEF)",
        "category":          "GROUND",
        "default_region":    "PERSIAN_GULF",
        "available_regions": ["PERSIAN_GULF", "ARABIAN_SEA"],
        "unit": {
            "id":        "US_MEF_AMPHIBIOUS",
            "name":      "海軍陸戰隊遠征部隊 (兩棲)",
            "unit_type": "GROUND",
            "strength":  0.87,
            "firepower": 0.72,
            "defense":   0.50,
            "region":    "PERSIAN_GULF",
            "notes":     "兩棲突擊能力，配合航母打擊群行動",
        },
        "also_base": False,
    },
}

# ── 預設情景定義 ──────────────────────────────────────────────────────────
SCENARIO_DEFS: dict[str, dict] = {
    "ME_STANDARD": {
        "name":           "美軍精準突襲（標準）",
        "description":    "ISR 完整，3 次打擊/回合，伊朗防空正常。基準情景。",
        "strikes_per_turn": 3,
        "iran_ad_mult":   1.0,
        "iran_first_salvo": 0,
        "t1_only":        False,
    },
    "ME_MASS_STRIKE": {
        "name":           "全面空中作戰",
        "description":    "Day 1 大規模出擊，5 次打擊/回合，ISR 壓制降低伊朗防空 30%。",
        "strikes_per_turn": 5,
        "iran_ad_mult":   0.70,
        "iran_first_salvo": 0,
        "t1_only":        False,
    },
    "ME_IRAN_FIRST": {
        "name":           "伊朗先制打擊",
        "description":    "伊朗搶先發射 150 枚飛彈，美軍基地預先受損，再由美軍反擊。",
        "strikes_per_turn": 3,
        "iran_ad_mult":   1.0,
        "iran_first_salvo": 150,
        "t1_only":        False,
    },
    "ME_LIMITED": {
        "name":           "有限精準打擊（T1 核目標）",
        "description":    "只打 T1 核設施，減少升級風險，2 次打擊/回合。",
        "strikes_per_turn": 2,
        "iran_ad_mult":   1.0,
        "iran_first_salvo": 0,
        "t1_only":        True,
    },
    "ME_SOF": {
        "name":           "標準空戰 + 特種部隊滲透",
        "description":    "空戰削弱伊朗防空後，Turn 5 派遣 JSOC 滲透福爾多地下設施，繞過防空直接破壞。",
        "strikes_per_turn": 3,
        "iran_ad_mult":   1.0,
        "iran_first_salvo": 0,
        "t1_only":        False,
        "sof_turn":       5,
        "sof_target":     "IR_FORDOW_NUCLEAR",  # 最硬化目標，一般空襲難以摧毀
    },
}


# ── 狀態資料類別 ──────────────────────────────────────────────────────────
@dataclass
class MEState:
    turn: int = 0
    phase: str = "US_STRIKE"          # US_STRIKE | IRAN_RETALIATE | ENDED
    us_strikes_remaining: int = STRIKES_PER_TURN

    us_units:  dict = field(default_factory=dict)
    iran_units: dict = field(default_factory=dict)

    iran_facilities: dict = field(default_factory=dict)  # 伊朗目標 HP
    us_bases:        dict = field(default_factory=dict)  # 美軍基地 HP

    hormuz_open:  bool  = True
    hormuz_threat: float = 0.0

    outcome: Optional[str] = None
    outcome_reason: str = ""
    log: list = field(default_factory=list)


# ── 主引擎 ────────────────────────────────────────────────────────────────
class MECombatEngine:
    """完全獨立的中東戰鬥模擬引擎，不依賴台海引擎任何程式碼。"""

    def __init__(self) -> None:
        self._state: Optional[MEState] = None
        self._oob: dict = _load_oob()

    # ── 公開介面 ──────────────────────────────────────────────────────────
    def get_default_units(self) -> list:
        """回傳預設美軍兵力清單（不影響手動模擬狀態，供前端兵力調整面板使用）。"""
        s = self._init_state()
        return [
            {
                "unit_id":   uid,
                "name":      u["name"],
                "unit_type": u["unit_type"],
                "region":    u["region"],
                "strength":  u["strength"],
            }
            for uid, u in s.us_units.items()
        ]

    def get_state(self) -> dict:
        if self._state is None:
            self._state = self._init_state()
        return self._serialize(self._state)

    def reset(self) -> dict:
        self._state = self._init_state()
        return self._serialize(self._state)

    def us_strike(self, target_id: str, attacker_id: str,
                  seed: Optional[int] = None) -> dict:
        s = self._ensure_state()
        if s.outcome:
            return {"error": "模擬已結束", "state": self._serialize(s)}
        if s.phase != "US_STRIKE":
            return {"error": "現在是伊朗回合，請先結束回合", "state": self._serialize(s)}
        if s.us_strikes_remaining <= 0:
            return {"error": "本回合打擊次數已用完，請點【結束回合】", "state": self._serialize(s)}
        if target_id not in s.iran_facilities:
            return {"error": f"目標不存在: {target_id}", "state": self._serialize(s)}
        if attacker_id not in s.us_units:
            return {"error": f"部隊不存在: {attacker_id}", "state": self._serialize(s)}

        target   = s.iran_facilities[target_id]
        attacker = s.us_units[attacker_id]

        if target["hp"] <= 0:
            return {"error": "目標已被摧毀", "state": self._serialize(s)}
        if attacker["strength"] < 0.05:
            return {"error": "部隊戰力不足（受損過重）", "state": self._serialize(s)}

        if seed is not None:
            random.seed(seed)

        # ── 伊朗防空攔截計算 ────────────────────────────────────────────
        region     = target["region"]
        base_ad    = IRAN_AD_BASE.get(region, 0.40)
        ad_health  = self._iran_ad_avg(s)
        eff_ad     = base_ad * ad_health

        # 匿蹤機體削減防空效果
        name = attacker["name"]
        if any(k in name for k in ("B-2", "F-22", "F-35")):
            eff_ad *= 0.45

        intercepted = random.random() < eff_ad

        result: dict = {
            "attacker":     attacker["name"],
            "target_name":  target["name"],
            "target_id":    target_id,
            "intercepted":  intercepted,
            "ad_prob":      round(eff_ad, 2),
        }

        if intercepted:
            loss = random.uniform(0.01, 0.06)
            attacker["strength"] = max(0.0, attacker["strength"] - loss)
            result["damage_dealt"]   = 0.0
            result["attacker_loss"]  = round(loss, 3)
            s.log.append({
                "turn": s.turn, "phase": "US_STRIKE", "type": "intercepted",
                "msg": f"❌ 攔截 | {attacker['name']} → {target['name']} | 防空成功",
            })
        else:
            hardness = target["hardness"]
            fp       = attacker["firepower"] * attacker["strength"]
            # B-2 掛 GBU-57 鑽地彈，對高硬化目標加成
            if "B-2" in name:
                hardness *= 0.42
            raw   = fp * random.uniform(0.22, 0.42)   # 原 0.18-0.35，提升打擊效果
            dmg   = min(raw * (1.0 - hardness * 0.50), 0.55)
            target["hp"] = max(0.0, target["hp"] - dmg)
            attacker["strength"] = max(0.0, attacker["strength"] - random.uniform(0.004, 0.018))

            result["damage_dealt"]      = round(dmg, 3)
            result["target_hp_after"]   = round(target["hp"], 3)
            result["attacker_loss"]     = round(attacker["strength"], 3)

            tag = "💥 摧毀" if target["hp"] <= 0 else f"⚠ 受損 {target['hp']:.0%}"
            s.log.append({
                "turn": s.turn, "phase": "US_STRIKE", "type": "strike_hit",
                "msg": f"✈ 打擊 | {attacker['name']} → {target['name']} | {tag} | 傷害 {dmg:.0%}",
            })

        s.us_strikes_remaining -= 1
        self._check_outcome(s)
        result["state"] = self._serialize(s)
        return result

    def end_turn(self) -> dict:
        """結束美軍回合，觸發伊朗自動反擊，然後進入下一回合。"""
        s = self._ensure_state()
        if s.outcome:
            return {"error": "模擬已結束", "state": self._serialize(s)}

        s.phase = "IRAN_RETALIATE"
        iran_events = self._iran_retaliate(s)

        if not s.outcome:
            s.turn += 1
            s.us_strikes_remaining = STRIKES_PER_TURN
            s.phase = "US_STRIKE"
            self._check_outcome(s)

        return {"iran_events": iran_events, "state": self._serialize(s)}

    # ── 內部：伊朗自動反擊 ────────────────────────────────────────────────
    def _iran_retaliate(self, s: MEState) -> list:
        events: list = []
        targets = [bid for bid, b in s.us_bases.items() if b["hp"] > 0]
        if not targets:
            return events

        # ── 飛彈部隊反擊 ────────────────────────────────────────────────
        for uid, unit in s.iran_units.items():
            if unit["unit_type"] != "MISSILE":
                continue
            if unit["strength"] < 0.1:
                continue
            mr = unit.get("missiles_remaining")
            if mr is not None and mr <= 0:
                continue

            salvos = random.randint(1, 2)
            for _ in range(salvos):
                tid  = random.choice(targets)
                base = s.us_bases[tid]

                us_ad   = self._us_ad_avg(s)
                eff_ad  = base["ad_cover"] * us_ad
                blocked = random.random() < eff_ad

                if mr is not None:
                    unit["missiles_remaining"] = max(0, mr - random.randint(5, 18))
                    mr = unit["missiles_remaining"]

                if blocked:
                    s.log.append({
                        "turn": s.turn, "phase": "IRAN_RETALIATE", "type": "intercepted",
                        "msg": f"🛡 攔截 | 伊朗飛彈 → {base['name']} | 美軍防空成功",
                    })
                    events.append({"intercepted": True, "target": base["name"]})
                else:
                    dmg = random.uniform(0.04, 0.13)   # 原 0.06-0.22，降低單枚傷害
                    base["hp"] = max(0.0, base["hp"] - dmg)
                    s.log.append({
                        "turn": s.turn, "phase": "IRAN_RETALIATE", "type": "iran_strike",
                        "msg": f"🚀 命中 | 伊朗飛彈 → {base['name']} | 傷害 {dmg:.0%} ▸ 剩 {base['hp']:.0%}",
                    })
                    events.append({"intercepted": False, "target": base["name"], "damage": round(dmg, 3)})

        # ── 無人機部隊反擊 ───────────────────────────────────────────────
        for uid, unit in s.iran_units.items():
            if unit["unit_type"] != "DRONE":
                continue
            if unit["strength"] < 0.1:
                continue
            dr = unit.get("drone_remaining")
            if dr is not None and dr <= 0:
                continue

            swarms = random.randint(2, 4)
            for _ in range(swarms):
                tid  = random.choice(targets)
                base = s.us_bases[tid]

                # 無人機：美軍防空略低（量大難以全部攔截）
                us_ad   = self._us_ad_avg(s)
                eff_ad  = base["ad_cover"] * us_ad * 0.82
                blocked = random.random() < eff_ad

                if dr is not None:
                    unit["drone_remaining"] = max(0, dr - random.randint(15, 30))
                    dr = unit["drone_remaining"]

                if blocked:
                    s.log.append({
                        "turn": s.turn, "phase": "IRAN_RETALIATE", "type": "intercepted",
                        "msg": f"🛡 攔截 | 伊朗無人機群 → {base['name']} | 防空成功",
                    })
                    events.append({"intercepted": True, "target": base["name"], "type": "drone"})
                else:
                    dmg = random.uniform(0.01, 0.05)   # 單架損傷低
                    base["hp"] = max(0.0, base["hp"] - dmg)
                    s.log.append({
                        "turn": s.turn, "phase": "IRAN_RETALIATE", "type": "iran_strike",
                        "msg": f"🤖 命中 | 伊朗無人機 → {base['name']} | 傷害 {dmg:.0%} ▸ 剩 {base['hp']:.0%}",
                    })
                    events.append({"intercepted": False, "target": base["name"], "damage": round(dmg, 3), "type": "drone"})

        # ── IRGC 海軍推進霍爾木茲威脅 ──────────────────────────────────
        irgc = next(
            (u for u in s.iran_units.values()
             if "IRGC 海軍" in u["name"] and u["strength"] > 0.25),
            None
        )
        if irgc:
            inc = irgc["strength"] * random.uniform(0.03, 0.07)   # 原 0.06-0.12，降速
            s.hormuz_threat = min(1.0, s.hormuz_threat + inc)
            if s.hormuz_threat > 0.82 and s.hormuz_open:           # 原門檻 0.65 → 0.82
                s.hormuz_open = False
                s.log.append({
                    "turn": s.turn, "phase": "IRAN_RETALIATE", "type": "event",
                    "msg": "🚢 霍爾木茲海峽封鎖！伊朗海軍切斷石油航道",
                })

        return events

    # ── 內部：勝負判斷 ────────────────────────────────────────────────────
    def _check_outcome(self, s: MEState) -> None:
        t1_fids = [fid for fid, f in FACILITY_DATA.items() if f["priority"] == 1]
        t2_fids = [fid for fid, f in FACILITY_DATA.items() if f["priority"] == 2]
        t1_destroyed = sum(1 for fid in t1_fids if s.iran_facilities[fid]["hp"] <= 0)
        t2_destroyed = sum(1 for fid in t2_fids if s.iran_facilities[fid]["hp"] <= 0)

        # 美軍勝利：所有 T1 摧毀 + 至少 3/4 T2 摧毀（原需全 6 個，現在 5 個即可）
        if t1_destroyed >= len(t1_fids) and t2_destroyed >= 3:
            s.outcome        = "US_WIN"
            s.outcome_reason = "核心設施摧毀，伊朗核武與飛彈計畫瓦解"
            s.phase = "ENDED"
            s.log.append({
                "turn": s.turn, "phase": "ENDED", "type": "outcome",
                "msg": "🇺🇸 美軍勝利 ｜ 核心目標摧毀，任務達成",
            })
            return

        # 伊朗勝利：霍爾木茲封鎖（門檻 0.82）+ 航母 HP < 0.45 + 已過 Turn 7
        if not s.hormuz_open and s.turn >= 7:
            carrier_keys = [k for k in s.us_bases if "CVN" in k]
            if any(s.us_bases[c]["hp"] < 0.45 for c in carrier_keys):
                s.outcome        = "IRAN_WIN"
                s.outcome_reason = "霍爾木茲封鎖成功，航母重損，美軍撤退"
                s.phase = "ENDED"
                s.log.append({
                    "turn": s.turn, "phase": "ENDED", "type": "outcome",
                    "msg": "🇮🇷 伊朗勝利 ｜ 封鎖成功，航母重損，美軍撤退",
                })
                return

        # 回合上限：平手
        if s.turn >= MAX_TURNS:
            s.outcome        = "STALEMATE"
            s.outcome_reason = "雙方消耗殆盡，國際調停停火"
            s.phase = "ENDED"
            s.log.append({
                "turn": s.turn, "phase": "ENDED", "type": "outcome",
                "msg": "🤝 停火 ｜ 雙方消耗殆盡，國際調停停火",
            })

    # ── 內部：初始化 ──────────────────────────────────────────────────────
    def _init_state(self) -> MEState:
        s = MEState()

        for u in self._oob.get("us_forces", []):
            uid = _clean_id(u["name"])
            s.us_units[uid] = {
                "id":        uid,
                "name":      u["name"],
                "unit_type": u.get("unit_type", "UNKNOWN"),
                "strength":  float(u.get("strength", 0.8)),
                "firepower": float(u.get("firepower", 0.7)),
                "defense":   float(u.get("defense", 0.5)),
                "region":    u.get("region", ""),
                "notes":     u.get("notes", ""),
            }

        for u in self._oob.get("iran_forces", []):
            uid = _clean_id(u["name"])
            ms  = u.get("max_salvos", {})
            s.iran_units[uid] = {
                "id":                  uid,
                "name":                u["name"],
                "unit_type":           u.get("unit_type", "UNKNOWN"),
                "strength":            float(u.get("strength", 0.8)),
                "firepower":           float(u.get("firepower", 0.7)),
                "defense":             float(u.get("defense", 0.5)),
                "region":              u.get("region", ""),
                "missiles_remaining":  int(ms.get("ballistic_missile", 0)) or None,
                "drone_remaining":     int(ms.get("drone", 0)) or None,
                "notes":               u.get("notes", ""),
            }

        s.iran_facilities = {k: dict(v) for k, v in FACILITY_DATA.items()}
        s.us_bases        = {k: dict(v) for k, v in US_BASE_DATA.items()}

        s.log.append({
            "turn": 0, "phase": "INIT", "type": "info",
            "msg": "⚡ 衝突爆發 ｜ 美軍發動第一波精確打擊",
        })
        return s

    # ── 內部：兵力覆寫 ────────────────────────────────────────────────────
    def _apply_overrides(self, s: MEState, overrides: dict) -> None:
        """在 _init_state 之後套用 force_overrides，不修改 OOB 原始設定。"""

        # 新增單位（從 UNIT_CATALOG 查詢）
        for uo in overrides.get("add_units", []):
            uid     = uo.get("unit_id", "")
            catalog = UNIT_CATALOG.get(uid)
            if not catalog:
                continue
            unit = dict(catalog["unit"])
            # 若玩家指定部署地點，覆蓋預設 region
            if uo.get("region"):
                unit["region"] = uo["region"]
            if uo.get("strength") is not None:
                unit["strength"] = float(uo["strength"])
            s.us_units[uid] = unit
            # 若此單位同時是飛彈打擊目標（如航母），加入 us_bases
            if catalog.get("also_base"):
                base = dict(catalog["base"])
                if uo.get("region"):
                    base["region"] = uo["region"]
                s.us_bases[uid] = base
            s.log.append({
                "turn": 0, "phase": "INIT", "type": "info",
                "msg": f"➕ 增援部署：{unit['name']} → {unit['region']}",
            })

        # 移除單位（停用某基地或單位）
        for uid in overrides.get("remove_units", []):
            removed = s.us_units.pop(uid, None)
            s.us_bases.pop(uid, None)
            if removed:
                s.log.append({
                    "turn": 0, "phase": "INIT", "type": "info",
                    "msg": f"➖ 撤除部署：{removed['name']}",
                })

        # 重新部署位置
        for uid, new_region in overrides.get("relocate", {}).items():
            if uid in s.us_units:
                old = s.us_units[uid]["region"]
                s.us_units[uid]["region"] = new_region
                s.log.append({
                    "turn": 0, "phase": "INIT", "type": "info",
                    "msg": f"🔀 重新部署：{s.us_units[uid]['name']} {old} → {new_region}",
                })
            if uid in s.us_bases:
                s.us_bases[uid]["region"] = new_region

        # 調整初始戰力
        for uid, strength in overrides.get("strength", {}).items():
            if uid in s.us_units:
                s.us_units[uid]["strength"] = max(0.05, min(1.0, float(strength)))

    # ── 內部：工具 ────────────────────────────────────────────────────────
    def _ensure_state(self) -> MEState:
        if self._state is None:
            self._state = self._init_state()
        return self._state

    def _iran_ad_avg(self, s: MEState) -> float:
        units = [u for u in s.iran_units.values() if u["unit_type"] == "AIR_DEFENSE"]
        return (sum(u["strength"] for u in units) / len(units)) if units else 0.30

    def _us_ad_avg(self, s: MEState) -> float:
        units = [u for u in s.us_units.values() if u["unit_type"] == "AIR_DEFENSE"]
        return (sum(u["strength"] for u in units) / len(units)) if units else 0.50

    # ── 自動情景執行 ──────────────────────────────────────────────────────
    def auto_run(self, scenario_id: str, seed: Optional[int] = None,
                 force_overrides: Optional[dict] = None) -> dict:
        """選擇預設情景，自動跑完全部回合並回傳完整結果。不影響手動模擬的 _state。"""
        if scenario_id not in SCENARIO_DEFS:
            return {"error": f"情景不存在: {scenario_id}，可用: {list(SCENARIO_DEFS.keys())}"}

        spec = SCENARIO_DEFS[scenario_id]
        if seed is not None:
            random.seed(seed)

        s = self._init_state()  # 獨立狀態，不寫回 self._state

        # 套用兵力覆寫（在任何模擬邏輯啟動前）
        if force_overrides:
            self._apply_overrides(s, force_overrides)

        # 套用情景參數：伊朗防空削弱
        if spec["iran_ad_mult"] != 1.0:
            for u in s.iran_units.values():
                if u["unit_type"] == "AIR_DEFENSE":
                    u["strength"] = max(0.05, u["strength"] * spec["iran_ad_mult"])

        # 伊朗先制：先發射飛彈再讓美軍出手
        if spec["iran_first_salvo"] > 0:
            s.log.append({
                "turn": 0, "phase": "IRAN_FIRST", "type": "event",
                "msg": f"🚀 伊朗先制！發射 {spec['iran_first_salvo']} 枚飛彈",
            })
            self._iran_first_strike(s, spec["iran_first_salvo"])

        spt         = spec["strikes_per_turn"]
        t1_only     = spec.get("t1_only", False)
        sof_turn    = spec.get("sof_turn")       # None 表示此情景無 SOF
        sof_target  = spec.get("sof_target", "IR_FORDOW_NUCLEAR")
        sof_event   = None
        total_strikes = 0

        while not s.outcome and s.turn < MAX_TURNS:
            # 排序目標：優先摧毀 priority 低（T1最重要）的目標
            candidates = sorted(
                [(fid, f) for fid, f in s.iran_facilities.items() if f["hp"] > 0],
                key=lambda x: (x[1]["priority"], -x[1]["hp"]),
            )
            if t1_only:
                candidates = [(fid, f) for fid, f in candidates if f["priority"] == 1]

            # 最佳攻擊單位（依綜合攻擊力排序）
            strikers = sorted(
                [(uid, u) for uid, u in s.us_units.items()
                 if u["unit_type"] in ("AIR", "CARRIER_GROUP", "MISSILE") and u["strength"] > 0.05],
                key=lambda x: x[1]["firepower"] * x[1]["strength"],
                reverse=True,
            )

            for i in range(spt):
                if not candidates or not strikers:
                    break
                fid, _  = candidates[i % len(candidates)]
                uid, _  = strikers[i % len(strikers)]
                self._strike_once(s, fid, uid)
                total_strikes += 1
                self._check_outcome(s)
                if s.outcome:
                    break
                # 若目標被摧毀，下一次跳過已摧毀目標
                candidates = [(f, d) for f, d in candidates if s.iran_facilities[f]["hp"] > 0]

            if s.outcome:
                break

            # SOF 觸發：在指定回合，於空襲之後、伊朗反擊之前插入
            if sof_turn is not None and s.turn == sof_turn and sof_event is None:
                sof_event = self._sof_strike(s, sof_target)
                self._check_outcome(s)
                if s.outcome:
                    break

            # 地面部隊攻擊（每回合自動執行，有 GROUND 單位才會有動作）
            ground_hits = self._ground_assault(s)
            total_strikes += ground_hits
            self._check_outcome(s)
            if s.outcome:
                break

            # SEAD 累積效果：每回合伊朗防空衰減 8%（模擬壓制作戰）
            for u in s.iran_units.values():
                if u["unit_type"] == "AIR_DEFENSE":
                    u["strength"] = max(0.05, u["strength"] * 0.92)

            # 伊朗自動反擊
            s.phase = "IRAN_RETALIATE"
            self._iran_retaliate(s)

            s.turn += 1
            s.phase = "US_STRIKE"
            self._check_outcome(s)

        return self._build_auto_result(s, scenario_id, spec, total_strikes, sof_event)

    def _strike_once(self, s: MEState, target_id: str, attacker_id: str) -> None:
        """內部打擊執行（不檢查 phase / remaining，供 auto_run 使用）。"""
        target   = s.iran_facilities.get(target_id)
        attacker = s.us_units.get(attacker_id)
        if not target or not attacker:
            return
        if target["hp"] <= 0 or attacker["strength"] < 0.05:
            return

        region    = target["region"]
        base_ad   = IRAN_AD_BASE.get(region, 0.40)
        ad_health = self._iran_ad_avg(s)
        eff_ad    = base_ad * ad_health
        name      = attacker["name"]
        if any(k in name for k in ("B-2", "F-22", "F-35")):
            eff_ad *= 0.45

        intercepted = random.random() < eff_ad

        if intercepted:
            attacker["strength"] = max(0.0, attacker["strength"] - random.uniform(0.01, 0.05))
            s.log.append({
                "turn": s.turn, "phase": "US_STRIKE", "type": "intercepted",
                "msg": f"❌ 攔截 | {attacker['name']} → {target['name']}",
            })
        else:
            hardness = target["hardness"]
            fp = attacker["firepower"] * attacker["strength"]
            if "B-2" in name:
                hardness *= 0.42
            dmg = min(fp * random.uniform(0.22, 0.42) * (1.0 - hardness * 0.50), 0.55)
            target["hp"] = max(0.0, target["hp"] - dmg)
            attacker["strength"] = max(0.0, attacker["strength"] - random.uniform(0.004, 0.015))
            tag = "💥 摧毀" if target["hp"] <= 0 else f"⚠ {target['hp']:.0%}"
            s.log.append({
                "turn": s.turn, "phase": "US_STRIKE", "type": "strike_hit",
                "msg": f"✈ {attacker['name']} → {target['name']} | {tag} 傷害 {dmg:.0%}",
            })

    def _ground_assault(self, s: MEState) -> int:
        """地面部隊攻擊回合（在空襲之後執行）。
        - 不受伊朗防空攔截（AD 打飛機，不打地面部隊）
        - 由伊朗 IRGC 地面部隊抵抗
        - 只能打鄰接地區的目標
        回傳本回合地面攻擊次數。
        """
        assault_count = 0

        ground_units = [
            u for u in s.us_units.values()
            if u["unit_type"] == "GROUND" and u["strength"] > 0.1
        ]
        if not ground_units:
            return 0

        # 伊朗地面部隊抵抗強度
        iran_ground = [
            u for u in s.iran_units.values()
            if u["unit_type"] == "GROUND" and u["strength"] > 0.1
        ]
        iran_ground_str = (
            sum(u["strength"] for u in iran_ground) / len(iran_ground)
            if iran_ground else 0.10
        )

        for unit in ground_units:
            region = unit.get("region", "")
            reachable = GROUND_ADJACENCY.get(region, [])
            if not reachable:
                s.log.append({
                    "turn": s.turn, "phase": "GROUND", "type": "event",
                    "msg": f"🚶 {unit['name']} 位於 {region}，無鄰接目標，待命",
                })
                continue

            # 選出本回合可攻擊的目標（鄰接 + 未摧毀）
            targets = [
                (fid, f) for fid, f in s.iran_facilities.items()
                if f["hp"] > 0 and FACILITY_DATA.get(fid, {}).get("region") in reachable
            ]
            # 優先攻擊低 priority（T3 → T2，地面部隊打不了深地下核設施）
            targets = [
                (fid, f) for fid, f in targets
                if FACILITY_DATA.get(fid, {}).get("priority", 9) >= 2  # 不打 T1 核設施
            ]
            if not targets:
                # 所有可達目標已摧毀，改打伊朗地面部隊
                for ig in iran_ground:
                    if ig["strength"] > 0.05:
                        dmg = unit["strength"] * random.uniform(0.04, 0.10)
                        ig["strength"] = max(0.0, ig["strength"] - dmg)
                        unit["strength"] = max(0.0, unit["strength"] - random.uniform(0.02, 0.06))
                        s.log.append({
                            "turn": s.turn, "phase": "GROUND", "type": "strike_hit",
                            "msg": f"🪖 地面交戰 | {unit['name']} vs {ig['name']} | 伊朗損耗 {dmg:.0%}",
                        })
                        assault_count += 1
                        break
                continue

            # 攻擊優先目標
            targets.sort(key=lambda x: (FACILITY_DATA[x[0]]["priority"], -x[1]["hp"]))
            fid, target = targets[0]
            target_name = FACILITY_DATA[fid]["name"]

            # 伊朗地面部隊抵抗（非防空攔截）
            contest_prob = iran_ground_str * 0.45
            contested = random.random() < contest_prob

            if contested:
                # 被阻擊：雙方都受損，目標未被打擊
                unit["strength"]      = max(0.0, unit["strength"] - random.uniform(0.04, 0.10))
                for ig in iran_ground[:1]:
                    ig["strength"]    = max(0.0, ig["strength"] - random.uniform(0.02, 0.06))
                s.log.append({
                    "turn": s.turn, "phase": "GROUND", "type": "intercepted",
                    "msg": f"💢 阻擊 | {unit['name']} → {target_name} | IRGC 地面抵抗，攻勢受阻",
                })
            else:
                # 突破防線，打擊設施
                fp  = unit["strength"] * unit["firepower"]
                dmg = fp * random.uniform(0.12, 0.28)  # 地面打擊傷害低於空襲
                target["hp"] = max(0.0, target["hp"] - dmg)
                unit["strength"] = max(0.0, unit["strength"] - random.uniform(0.02, 0.07))
                tag = "💥 摧毀" if target["hp"] <= 0 else f"⚠ {target['hp']:.0%}"
                s.log.append({
                    "turn": s.turn, "phase": "GROUND", "type": "strike_hit",
                    "msg": f"🪖 地面突擊 | {unit['name']} → {target_name} | {tag} 傷害 {dmg:.0%}",
                })
                assault_count += 1

        return assault_count

    def _iran_first_strike(self, s: MEState, total_missiles: int) -> None:
        """伊朗先制：直接發射指定數量飛彈，不計回合。"""
        salvos = total_missiles // 20
        for _ in range(salvos):
            targets = [bid for bid, b in s.us_bases.items() if b["hp"] > 0]
            if not targets:
                break
            tid  = random.choice(targets)
            base = s.us_bases[tid]
            blocked = random.random() < base["ad_cover"] * 0.8  # AD 未完全就緒，略低
            if not blocked:
                dmg = random.uniform(0.04, 0.16)
                base["hp"] = max(0.0, base["hp"] - dmg)
                s.log.append({
                    "turn": 0, "phase": "IRAN_FIRST", "type": "iran_strike",
                    "msg": f"🚀 先制命中 | 伊朗飛彈 → {base['name']} 傷害 {dmg:.0%}",
                })

    def _sof_strike(self, s: MEState, target_id: str) -> dict:
        """特種部隊滲透行動：繞過防空，直接破壞地下硬化設施。"""
        # 若指定目標已摧毀，改打存活 T1 目標
        if s.iran_facilities.get(target_id, {}).get("hp", 0) <= 0:
            fallback = next(
                (fid for fid, f in s.iran_facilities.items()
                 if FACILITY_DATA.get(fid, {}).get("priority") == 1 and f["hp"] > 0),
                None,
            )
            if fallback:
                target_id = fallback
            else:
                s.log.append({
                    "turn": s.turn, "phase": "SOF", "type": "event",
                    "msg": "🪖 JSOC：所有 T1 目標已摧毀，行動取消",
                })
                return {"success": False, "reason": "no_valid_target"}

        target = s.iran_facilities[target_id]
        target_name = FACILITY_DATA[target_id]["name"]

        # SOF 小隊戰力
        sof_unit = next(
            (u for u in s.us_units.values() if u["unit_type"] == "SOF"),
            None,
        )
        if sof_unit and sof_unit["strength"] < 0.2:
            s.log.append({
                "turn": s.turn, "phase": "SOF", "type": "event",
                "msg": "🪖 JSOC：特種部隊戰力不足，行動中止",
            })
            return {"success": False, "reason": "sof_depleted"}

        # 成功機率：基礎 0.65，伊朗防空越弱越高（防空部隊已被 SEAD 壓制）
        ad_health  = self._iran_ad_avg(s)
        success_p  = min(0.90, 0.65 + (1.0 - ad_health) * 0.30)
        success    = random.random() < success_p

        if success:
            # 繞過防空與目標硬化，直接內部破壞
            dmg = random.uniform(0.38, 0.62)
            target["hp"] = max(0.0, target["hp"] - dmg)
            if sof_unit:
                sof_unit["strength"] = max(0.0, sof_unit["strength"] - random.uniform(0.05, 0.15))
            tag = "💥 摧毀" if target["hp"] <= 0 else f"⚠ 受損 {target['hp']:.0%}"
            s.log.append({
                "turn": s.turn, "phase": "SOF", "type": "strike_hit",
                "msg": (
                    f"🪖 JSOC 滲透成功！→ {target_name} | {tag} | "
                    f"傷害 {dmg:.0%}（繞過防空與硬化）"
                ),
            })
            return {
                "success": True,
                "target_id":   target_id,
                "target_name": target_name,
                "damage":      round(dmg, 3),
                "hp_after":    round(target["hp"], 3),
            }
        else:
            # 行動失敗：小隊傷亡，提升伊朗警戒
            if sof_unit:
                sof_unit["strength"] = max(0.0, sof_unit["strength"] - random.uniform(0.20, 0.35))
            s.log.append({
                "turn": s.turn, "phase": "SOF", "type": "event",
                "msg": f"💀 JSOC 行動失敗！→ {target_name} | 小隊遭伊朗 IRGC 伏擊，緊急撤退",
            })
            return {
                "success":     False,
                "target_id":   target_id,
                "target_name": target_name,
                "reason":      "compromised",
            }

    def _build_auto_result(self, s: MEState, scenario_id: str, spec: dict, total_strikes: int,
                           sof_event: Optional[dict] = None) -> dict:
        """將自動執行結果轉為 API 回傳格式（盡量與台海格式對齊）。"""
        us_all   = list(s.us_units.values())
        iran_all = list(s.iran_units.values())
        us_alive   = [u for u in us_all   if u["strength"] > 0.1]
        iran_alive = [u for u in iran_all if u["strength"] > 0.1]
        us_avg   = sum(u["strength"] for u in us_alive)   / max(len(us_alive),   1)
        iran_avg = sum(u["strength"] for u in iran_alive) / max(len(iran_alive), 1)

        destroyed = sum(1 for f in s.iran_facilities.values() if f["hp"] <= 0)
        t1_t2 = sum(1 for f in FACILITY_DATA.values() if f["priority"] <= 2)
        t1_t2_destroyed = sum(
            1 for fid, f in s.iran_facilities.items()
            if FACILITY_DATA.get(fid, {}).get("priority", 9) <= 2 and f["hp"] <= 0
        )

        # 事件格式（對齊台海的 events 結構）
        events = [
            {"turn": e["turn"], "type": e["type"].upper(), "message": e["msg"], "effects": {}}
            for e in s.log
        ]
        combat_log = [
            {"turn": e["turn"], "combat_type": e["phase"], "summary": e["msg"]}
            for e in s.log if e["type"] in ("strike_hit", "intercepted", "iran_strike")
        ]

        # 部隊列表（對齊台海 UnitList 結構）
        def to_unit_row(u):
            mr = u.get("missiles_remaining")
            ammo = (mr / 500.0) if mr is not None else u["strength"]
            return {
                "name":      u["name"],
                "echelon":   u["unit_type"],
                "is_active": u["strength"] > 0.05,
                "strength":  u["strength"],
                "morale":    u["strength"],
                "ammo":      max(0.0, min(1.0, ammo)),
            }

        return {
            # ── 基本資訊 ──
            "scenario_id":   scenario_id,
            "scenario_name": spec["name"],
            "is_me_scenario": True,
            # ── 結果（對齊台海欄位）──
            "outcome":       s.outcome or "STALEMATE",
            "end_reason":    s.outcome_reason or "回合上限停火",
            "survival_days": s.turn // 2,
            "total_turns":   s.turn,
            "combat_engagements": total_strikes,
            # ── 兵力（對齊台海欄位）──
            "roc_units_remaining":  len(us_alive),
            "pla_units_remaining":  len(iran_alive),
            "roc_total_strength":   round(us_avg, 3),
            "pla_total_strength":   round(iran_avg, 3),
            "roc_units":  [to_unit_row(u) for u in us_all],
            "pla_units":  [to_unit_row(u) for u in iran_all],
            # ── 事件 ──
            "events":      events,
            "combat_log":  combat_log,
            # ── 中東特有 ──
            "hormuz_open":       s.hormuz_open,
            "hormuz_threat":     round(s.hormuz_threat, 2),
            "facilities_destroyed": destroyed,
            "t1_t2_destroyed":   t1_t2_destroyed,
            "t1_t2_total":       t1_t2,
            "iran_facilities":   s.iran_facilities,
            "us_bases":          s.us_bases,
            # ── 地面行動 ──
            "sof_event":         sof_event,  # None 表示此情景無 SOF
        }

    def _serialize(self, s: MEState) -> dict:
        return {
            "turn":                s.turn,
            "max_turns":           MAX_TURNS,
            "phase":               s.phase,
            "us_strikes_remaining": s.us_strikes_remaining,
            "us_units":            s.us_units,
            "iran_units":          s.iran_units,
            "iran_facilities":     s.iran_facilities,
            "us_bases":            s.us_bases,
            "hormuz_open":         s.hormuz_open,
            "hormuz_threat":       round(s.hormuz_threat, 2),
            "outcome":             s.outcome,
            "outcome_reason":      s.outcome_reason,
            "log":                 s.log[-25:],  # 最近 25 條
        }
