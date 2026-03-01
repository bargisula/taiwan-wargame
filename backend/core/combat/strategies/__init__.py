from .attrition_combat import AttritionCombat
from .air_to_ground import AirToGroundCombat
from .air_defense import AirDefenseCombat
from .precision_strike import PrecisionStrike
from .rocket_artillery import RocketArtillery
from .amphibious_landing import AmphibiousLanding
from .naval_combat import NavalInterdiction
from .naval_surface_combat import NavalSurfaceCombat

# 順序重要：特化策略在前，AttritionCombat 最後作為 fallback
# CombatResolver 依序呼叫 can_handle()，第一個符合的策略勝出
ALL_STRATEGIES = [
    AirDefenseCombat(),     # ROC 防空 vs PLA 空軍（特化）
    AirToGroundCombat(),    # PLA 空軍 vs 地面目標（特化）
    PrecisionStrike(),      # PLA 飛彈 vs 設施（特化）
    RocketArtillery(),      # 火箭炮飽和打擊（特化）
    AmphibiousLanding(),    # 兩棲登陸三階段（特化）
    NavalInterdiction(),    # 海軍攔截渡海船團（AT_SEA/BEACH_ASSAULT，優先）
    NavalSurfaceCombat(),   # 海面艦艇對戰（雙向，涵蓋新艦型）
    AttritionCombat(),      # 地面消耗戰（fallback）
]

__all__ = [
    "AttritionCombat", "AirToGroundCombat", "AirDefenseCombat",
    "PrecisionStrike", "RocketArtillery", "AmphibiousLanding",
    "NavalInterdiction", "NavalSurfaceCombat",
    "ALL_STRATEGIES",
]
