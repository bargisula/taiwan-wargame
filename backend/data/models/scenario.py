"""Pydantic models for scenario configuration."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator


# ── Enums ──────────────────────────────────────────────────────────────────
class MineType(str, Enum):
    ANTI_TANK = "ANTI_TANK"
    ANTI_PERSONNEL = "ANTI_PERSONNEL"
    MIXED = "MIXED"


class SurpriseLevel(str, Enum):
    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PLALeadership(str, Enum):
    CONSERVATIVE = "CONSERVATIVE"   # 保守：飛彈強度低、只打一波
    CALCULATED = "CALCULATED"       # 算計（預設）
    AGGRESSIVE = "AGGRESSIVE"       # 強硬：飛彈強度高、後續波次多


class ROCLeadership(str, Enum):
    WEAK = "WEAK"           # 弱勢：士氣低、未及動員
    MODERATE = "MODERATE"   # 中等（預設）
    STRONG = "STRONG"       # 強硬：士氣高、提前動員


class InternationalSanctions(str, Enum):
    NONE = "NONE"           # 無制裁
    MODERATE = "MODERATE"   # 中度：PLA 補給乘 0.80
    SEVERE = "SEVERE"       # 嚴厲：PLA 補給乘 0.50、武器庫存 × 0.80


class PLAStrategy(str, Enum):
    AMPHIBIOUS_ASSAULT = "AMPHIBIOUS_ASSAULT"
    BLOCKADE = "BLOCKADE"
    MISSILE_COERCION = "MISSILE_COERCION"
    MISSILE_STRIKE = "MISSILE_STRIKE"
    DECAPITATION = "DECAPITATION"
    HYBRID = "HYBRID"


class CampaignPlan(str, Enum):
    DIRECT_NORTH = "DIRECT_NORTH"
    DIRECT_CENTRAL = "DIRECT_CENTRAL"   # 台中／布袋正面強攻
    DIRECT_SOUTH = "DIRECT_SOUTH"
    PINCER = "PINCER"
    ENVELOPMENT = "ENVELOPMENT"


class SupportLevel(str, Enum):
    NONE = "NONE"
    SYMBOLIC = "SYMBOLIC"
    LIGHT = "LIGHT"
    MEDIUM = "MEDIUM"
    HEAVY = "HEAVY"
    DIRECT = "DIRECT"


class WeatherType(str, Enum):
    CLEAR = "CLEAR"
    CLOUDY = "CLOUDY"
    RAIN = "RAIN"
    STORM = "STORM"
    TYPHOON = "TYPHOON"


class Season(str, Enum):
    SPRING = "SPRING"
    SUMMER = "SUMMER"
    AUTUMN = "AUTUMN"
    WINTER = "WINTER"


class Outcome(str, Enum):
    ROC_WIN = "ROC_WIN"
    PLA_WIN = "PLA_WIN"
    STALEMATE = "STALEMATE"
    POLITICAL_COLLAPSE = "POLITICAL_COLLAPSE"   # 斬首成功：政治瓦解（PLA wins）
    ECONOMIC_SURRENDER = "ECONOMIC_SURRENDER"   # 封鎖能源耗盡：政府談判（PLA wins）
    NUCLEAR_COERCION = "NUCLEAR_COERCION"       # 核威懾停火（ambiguous）
    NEGOTIATED_CEASEFIRE = "NEGOTIATED_CEASEFIRE"  # 外交停火（STALEMATE variant）


# ── New System Models ──────────────────────────────────────────────────────

class TyphoonEntry(str, Enum):
    """颱風進入台灣的方位"""
    EAST = "EAST"       # 東部（太平洋）入台
    NORTHEAST = "NORTHEAST"
    SOUTHEAST = "SOUTHEAST"
    NORTH = "NORTH"


class TyphoonPath(BaseModel):
    """颱風動態路徑設定"""
    enabled: bool = False
    entry_point: TyphoonEntry = TyphoonEntry.EAST
    entry_lat: float = Field(23.8, ge=20.0, le=28.0, description="進入緯度")
    entry_lon: float = Field(122.5, ge=118.0, le=126.0, description="進入經度")
    direction_deg: float = Field(270.0, ge=0.0, lt=360.0, description="移動方向（度，0=北）")
    speed_km_per_turn: float = Field(40.0, ge=10.0, le=120.0, description="每回合移動距離（km）")
    radius_km: float = Field(150.0, ge=50.0, le=400.0, description="風雨影響半徑（km）")
    intensity: float = Field(0.8, ge=0.0, le=1.0, description="颱風強度（0-1）")
    duration_days: int = Field(3, ge=1, le=5, description="颱風持續天數（最多5天）")
    trigger_day: int = Field(1, ge=1, description="颱風生成的遊戲天")


class DecapitationConfig(BaseModel):
    """斬首作戰進階設定"""
    ew_success_base: float = Field(0.60, ge=0.0, le=1.0, description="EW 壓制基礎成功率")
    sf_insertion_prob_per_turn: float = Field(0.25, ge=0.0, le=1.0, description="特種部隊每回合插入成功率")
    disruption_threshold: float = Field(0.75, ge=0.0, le=1.0, description="政治崩潰所需的指揮瓦解分數")
    phase1_duration: int = Field(2, ge=1, le=5, description="EW壓制階段（天）")
    phase2_duration: int = Field(4, ge=1, le=10, description="精確打擊階段（天）")
    phase3_max_duration: int = Field(6, ge=1, le=12, description="特種部隊階段最大持續（天）")


class BlockadeConfig(BaseModel):
    """封鎖作戰能源設定"""
    energy_reserve_days: int = Field(30, ge=0, le=180, description="台灣初始能源儲備（天），實際約14-28天")
    blockade_drain_rate: float = Field(1.0, ge=0.0, le=5.0, description="每回合消耗天數（無封鎖=0）")
    # 美國介入解封鎖比例
    us_light_relief: float = Field(0.30, ge=0.0, le=1.0)
    us_medium_relief: float = Field(0.50, ge=0.0, le=1.0)
    us_heavy_relief: float = Field(0.80, ge=0.0, le=1.0)


class NuclearConfig(BaseModel):
    """核武選項設定"""
    allowed: bool = False
    trigger_pla_total_strength_ratio: float = Field(0.40, ge=0.0, le=1.0,
        description="PLA 全體存活兵力/初始兵力 < 此值時可能觸發（避免剛登陸就觸發的 bug）")
    hit_probability: float = Field(0.40, ge=0.0, le=1.0, description="命中航母艦隊機率")
    carrier_hp_damage_on_miss: float = Field(0.30, ge=0.0, le=1.0, description="未命中時艦隊受損比例")
    trigger_probability: float = Field(0.35, ge=0.0, le=1.0, description="條件達成時的觸發機率")


# ── Sub-models ─────────────────────────────────────────────────────────────
class IntelligenceSources(BaseModel):
    own_capability: float = Field(0.5, ge=0.0, le=1.0)
    us_satellite: bool = False
    us_awacs: bool = False


class PLAIntelligenceSources(BaseModel):
    own_capability: float = Field(0.6, ge=0.0, le=1.0)
    cyber_warfare: bool = False


class Intelligence(BaseModel):
    quality: float = Field(0.5, ge=0.0, le=1.0)
    sources: IntelligenceSources = Field(default_factory=IntelligenceSources)


class PLAIntelligence(BaseModel):
    quality: float = Field(0.6, ge=0.0, le=1.0)
    sources: PLAIntelligenceSources = Field(default_factory=PLAIntelligenceSources)


class ROCPreparation(BaseModel):
    mine_density: int = Field(40, ge=0, le=100, description="佈雷密度 0-100")
    mine_type: MineType = MineType.MIXED
    reserve_mobilized: bool = False
    ammo_stockpile_days: int = Field(30, ge=0, le=365)
    fuel_reserve_days: int = Field(60, ge=0, le=365)
    intelligence: Intelligence = Field(default_factory=Intelligence)
    leadership: ROCLeadership = ROCLeadership.MODERATE


class PLAInitial(BaseModel):
    strategy: PLAStrategy = PLAStrategy.AMPHIBIOUS_ASSAULT
    campaign_plan: CampaignPlan = CampaignPlan.DIRECT_NORTH
    surprise_level: SurpriseLevel = SurpriseLevel.NONE
    intelligence: PLAIntelligence = Field(default_factory=PLAIntelligence)
    leadership: PLALeadership = PLALeadership.CALCULATED
    decapitation: DecapitationConfig = Field(default_factory=DecapitationConfig,
        description="斬首作戰進階參數（僅在 strategy=DECAPITATION 時生效）")
    nuclear: NuclearConfig = Field(default_factory=NuclearConfig,
        description="核武選項（預設關閉）")


class USJapanSupport(BaseModel):
    level: SupportLevel = SupportLevel.NONE
    intervention_day: Optional[int] = Field(None, ge=1)
    enabled_items: list[str] = Field(default_factory=list)

    @field_validator("intervention_day")
    @classmethod
    def validate_intervention(cls, v, info):
        return v


class ThirdParty(BaseModel):
    us_japan_support: USJapanSupport = Field(default_factory=USJapanSupport)
    international_sanctions: InternationalSanctions = InternationalSanctions.NONE
    blockade: BlockadeConfig = Field(default_factory=BlockadeConfig,
        description="封鎖能源設定（僅在 strategy=BLOCKADE 時生效）")


class Environment(BaseModel):
    weather_initial: WeatherType = WeatherType.CLEAR
    season: Season = Season.SPRING


class Events(BaseModel):
    random_events_enabled: bool = True
    typhoon_probability: float = Field(0.15, ge=0.0, le=1.0)
    fifth_column_enabled: bool = False
    typhoon_path: TyphoonPath = Field(default_factory=TyphoonPath,
        description="動態颱風路徑（enabled=True 時取代隨機颱風）")


# ── Main Scenario Model ───────────────────────────────────────────────────
class Scenario(BaseModel):
    scenario_id: str = Field(..., min_length=1, max_length=100)
    scenario_name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    roc_preparation: ROCPreparation = Field(default_factory=ROCPreparation)
    pla_initial: PLAInitial = Field(default_factory=PLAInitial)
    third_party: ThirdParty = Field(default_factory=ThirdParty)
    environment: Environment = Field(default_factory=Environment)
    events: Events = Field(default_factory=Events)
    extensions: dict = Field(default_factory=dict)
    created_at: Optional[datetime] = None


class ScenarioCreate(BaseModel):
    """Request model for creating a scenario."""
    scenario_id: str = Field(..., min_length=1, max_length=100)
    scenario_name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    roc_preparation: ROCPreparation = Field(default_factory=ROCPreparation)
    pla_initial: PLAInitial = Field(default_factory=PLAInitial)
    third_party: ThirdParty = Field(default_factory=ThirdParty)
    environment: Environment = Field(default_factory=Environment)
    events: Events = Field(default_factory=Events)
    extensions: dict = Field(default_factory=dict)


class ScenarioUpdate(BaseModel):
    """Request model for updating a scenario (all fields optional)."""
    scenario_name: Optional[str] = None
    description: Optional[str] = None
    roc_preparation: Optional[ROCPreparation] = None
    pla_initial: Optional[PLAInitial] = None
    third_party: Optional[ThirdParty] = None
    environment: Optional[Environment] = None
    events: Optional[Events] = None
    extensions: Optional[dict] = None


# ── Support Item Model ─────────────────────────────────────────────────────
class SupportItemEffect(BaseModel):
    """Key-value effects of a support item."""
    # Dynamic effects stored as dict
    pass


class SupportItem(BaseModel):
    item_id: str
    name: str
    category: str
    effects: dict[str, float]
    description: str = ""


class SupportItemLibrary(BaseModel):
    support_items: dict[str, SupportItem]


# ── Validation Result ──────────────────────────────────────────────────────
class ValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
