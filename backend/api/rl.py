"""FastAPI routes for RL analysis: PLA red-team & ROC blue-team training."""
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from backend.data.repositories.scenario_repository import ScenarioRepository
from backend.data import DEFAULT_DB_PATH
from backend.core.rl.pla_agent import PLATrainer
from backend.core.rl.roc_agent import ROCTrainer
from backend.core.rl.iterated_trainer import IteratedTrainer
from backend.core.simulation_engine import SimulationEngine

router = APIRouter(prefix="/api/rl", tags=["rl"])
_repo  = ScenarioRepository(DEFAULT_DB_PATH)


class RLTrainRequest(BaseModel):
    scenario_id: str
    n_episodes:  int = Field(default=200, ge=10, le=1000)
    gamma:       float = Field(default=0.95, ge=0.8, le=1.0)
    lr:          float = Field(default=0.02, ge=0.001, le=0.1)
    seed:        int   = Field(default=42)


@router.post("/train/pla")
def train_pla_agent(req: RLTrainRequest):
    """模式B：PLA RL agent vs ROC 規則，找出 ROC 防禦漏洞。"""
    scenario = _repo.get_by_id(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    trainer = PLATrainer(
        scenario   = scenario,
        n_episodes = req.n_episodes,
        gamma      = req.gamma,
        lr         = req.lr,
        seed       = req.seed,
    )
    result = trainer.train()
    result.pop("policy", None)
    return result


@router.post("/train/roc")
def train_roc_agent(req: RLTrainRequest):
    """模式A：ROC RL agent vs PLA 規則，找出最優防禦策略。"""
    scenario = _repo.get_by_id(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    trainer = ROCTrainer(
        scenario   = scenario,
        n_episodes = req.n_episodes,
        gamma      = req.gamma,
        lr         = req.lr,
        seed       = req.seed,
    )
    result = trainer.train()
    result.pop("policy", None)
    return result


@router.get("/actions/pla")
def get_pla_actions():
    """回傳 15 個 PLA 作戰決策定義。"""
    return {str(k): v for k, v in SimulationEngine.PLA_ACTIONS.items()}


@router.get("/actions/roc")
def get_roc_actions():
    """回傳 15 個 ROC 作戰決策定義。"""
    return {str(k): v for k, v in SimulationEngine.ROC_ACTIONS.items()}


class IBRTrainRequest(BaseModel):
    scenario_id:          str
    n_rounds:             int   = Field(default=4,   ge=2,  le=10)
    n_episodes_per_round: int   = Field(default=100, ge=10, le=500)
    gamma:                float = Field(default=0.95, ge=0.8, le=1.0)
    lr:                   float = Field(default=0.02, ge=0.001, le=0.1)
    seed:                 int   = Field(default=0)


@router.post("/train/iterated")
def train_iterated(req: IBRTrainRequest):
    """模式C：交替訓練 PLA / ROC agent（Iterated Best Response）。

    奇數輪訓練 PLA（對抗凍結的 ROC policy），
    偶數輪訓練 ROC（對抗凍結的 PLA policy）。
    觀察雙方勝率是否收斂。
    """
    scenario = _repo.get_by_id(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    trainer = IteratedTrainer(
        scenario             = scenario,
        n_rounds             = req.n_rounds,
        n_episodes_per_round = req.n_episodes_per_round,
        gamma                = req.gamma,
        lr                   = req.lr,
        seed                 = req.seed,
    )
    return trainer.train()


# 向下相容舊端點
@router.post("/train")
def train_pla_agent_legacy(req: RLTrainRequest):
    return train_pla_agent(req)
