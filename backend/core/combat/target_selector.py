"""Target Selector — 加權目標選擇（所有參數從 behavior_config.yaml 讀取）。

取代 random.choice(targets)，讓每個單位根據指揮風格選擇攻擊對象。
"""
from __future__ import annotations
import random
import math
from typing import Optional

from backend.core.combat.unit import Unit


def select_target(
    attacker: Unit,
    candidates: list[Unit],
    behavior_cfg: dict,
    matchup_matrix: dict,
    context: dict | None = None,
) -> Optional[Unit]:
    """根據 behavior_config 的權重，加權隨機選擇目標。

    Args:
        attacker: 攻擊方單位
        candidates: 候選目標列表（已篩選過的 is_combat_effective 敵人）
        behavior_cfg: behavior_config.yaml 的內容
        matchup_matrix: combat_config.yaml 的 matchup_matrix
        context: 額外上下文（可選）

    Returns:
        選中的目標 Unit，或 None（無有效候選）
    """
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]

    ctx = context or {}
    ts_cfg = behavior_cfg.get("target_selection", {})
    weights = ts_cfg.get("weights", {})
    concentration = ts_cfg.get("concentration", 0.7)

    # 從 behavior_config 讀取戰略價值表
    strategic_values = behavior_cfg.get("strategic_value", {})

    # 對每個候選計算分數
    scores = []
    for target in candidates:
        score = 0.0

        # 1. Threat — effective_strength 越高越危險
        w_threat = weights.get("threat", 0.30)
        score += w_threat * target.effective_strength

        # 2. Vulnerability — strength 越低越容易打
        w_vuln = weights.get("vulnerability", 0.35)
        score += w_vuln * (1.0 - target.strength)

        # 3. Proximity — 同區域加分
        w_prox = weights.get("proximity", 0.20)
        if target.region == attacker.region:
            prox_score = 1.0
        else:
            # 用座標距離（歸一化到 0-1）
            dlat = attacker.latitude - target.latitude
            dlng = attacker.longitude - target.longitude
            dist = math.sqrt(dlat * dlat + dlng * dlng)
            prox_score = max(0.0, 1.0 - dist / 5.0)  # 5 度 ≈ ~500km
        score += w_prox * prox_score

        # 4. Matchup — 查對戰矩陣
        w_match = weights.get("matchup", 0.10)
        matchup_key = f"{attacker.unit_type.value}_vs_{target.unit_type.value}"
        matchup_bonus = matchup_matrix.get(matchup_key, 1.0)
        # 正規化到 0-1 範圍（1.0=無優勢, 2.0=最大優勢）
        score += w_match * min(1.0, (matchup_bonus - 0.5) / 1.5)

        # 5. Strategic — 目標的戰略價值
        w_strat = weights.get("strategic", 0.05)
        strat_val = strategic_values.get(target.unit_type.value, 0.3)
        score += w_strat * strat_val

        # Landing vulnerability bonus — 正在登陸的特別脆弱
        if hasattr(target, "landing_phase"):
            from backend.core.combat.unit import LandingPhase
            if target.landing_phase == LandingPhase.BEACH_ASSAULT:
                score += 0.15
            elif target.landing_phase == LandingPhase.AT_SEA:
                score += 0.10

        scores.append(max(0.01, score))

    # 用 concentration 控制確定性
    # concentration=0 → 完全隨機, concentration=1 → 幾乎確定選最高分
    if concentration > 0:
        # 溫度縮放：concentration 越高，分數差距越大
        temperature = max(0.1, 1.0 - concentration)
        powered = [s ** (1.0 / temperature) for s in scores]
    else:
        powered = [1.0] * len(scores)

    # 加權隨機選擇
    total = sum(powered)
    if total <= 0:
        return random.choice(candidates)

    r = random.random() * total
    cumulative = 0.0
    for i, w in enumerate(powered):
        cumulative += w
        if r <= cumulative:
            return candidates[i]

    return candidates[-1]
