"""Iterated Best Response (IBR) Trainer — 交替訓練 PLA 與 ROC RL agent。

流程：
  第1輪：PLA 訓練（對抗 ROC 預設規則）→ 凍結 PLA policy
  第2輪：ROC 訓練（對抗凍結的 PLA policy）→ 凍結 ROC policy
  第3輪：PLA 重新訓練（對抗凍結的 ROC policy）→ 凍結
  … 重複 n_rounds 輪

每輪結束後記錄雙方勝率，可觀察是否收斂或持續震盪。
不收斂也有意義（零和博弈本就可能震盪）。
"""
from __future__ import annotations

import copy
import random
from typing import Optional

import numpy as np

from backend.core.simulation_engine import SimulationEngine
from backend.data.models.scenario import Scenario
from backend.core.rl.pla_agent import PLAPolicy, PLATrainer, obs_to_vec, N_ACTIONS


class IteratedTrainer:
    """交替訓練 PLA / ROC agent，每輪 n_episodes_per_round 場。"""

    def __init__(
        self,
        scenario: Scenario,
        n_rounds: int = 4,
        n_episodes_per_round: int = 100,
        gamma: float = 0.95,
        lr: float = 0.02,
        seed: int = 0,
    ):
        self.scenario              = scenario
        self.n_rounds              = max(2, n_rounds)          # 至少2輪才有意義
        self.n_episodes_per_round  = n_episodes_per_round
        self.gamma                 = gamma
        self.lr                    = lr

        # 兩個獨立 policy（相同架構 PLAPolicy）
        self.pla_policy = PLAPolicy(seed=seed)
        self.roc_policy = PLAPolicy(seed=seed + 999)

    # ── 計算折扣回報 ──────────────────────────────────────────────────────────
    def _compute_returns(self, rewards: list[float]) -> list[float]:
        G, returns = 0.0, []
        for r in reversed(rewards):
            G = r + self.gamma * G
            returns.insert(0, G)
        arr = np.array(returns, dtype=np.float32)
        if arr.std() > 1e-8:
            arr = (arr - arr.mean()) / arr.std()
        return arr.tolist()

    # ── 訓練 PLA（ROC 使用凍結 policy 或預設規則）────────────────────────────
    def _train_pla_round(
        self,
        frozen_roc: Optional[PLAPolicy],
        temperature_start: float,
    ) -> dict:
        """訓練 PLA policy 一輪。
        frozen_roc=None 表示 ROC 使用預設規則（第1輪）。
        """
        pla_wins = roc_wins = 0
        all_rewards: list[float] = []
        win_action_by_day: dict[int, list[int]] = {}
        all_episodes: list[tuple[float, list[int]]] = []

        for ep in range(self.n_episodes_per_round):
            temperature = max(0.3, temperature_start - ep / (self.n_episodes_per_round * 0.6))
            ep_seed = random.randint(0, 2**31)
            engine  = SimulationEngine(scenario=self.scenario, seed=ep_seed)

            states, actions, rewards = [], [], []
            done = False
            info = {}

            while not done:
                obs = engine._get_observation()
                s   = obs_to_vec(obs)
                pla_a = self.pla_policy.sample(s, temperature)

                if frozen_roc is None:
                    # ROC 走預設規則，使用 step()
                    _, reward, done, info = engine.step(pla_a)
                else:
                    # ROC 使用凍結 policy greedy 選擇
                    roc_a = frozen_roc.greedy(s)
                    _, reward, _, done, info = engine.step_both(pla_a, roc_a)

                states.append(s)
                actions.append(pla_a)
                rewards.append(reward)

            returns = self._compute_returns(rewards)
            self.pla_policy.update(states, actions, returns, lr=self.lr)

            total_r = sum(rewards)
            all_rewards.append(total_r)
            all_episodes.append((total_r, actions[:]))

            outcome = info.get("outcome", "")
            if outcome and "PLA" in outcome:
                pla_wins += 1
                for t_idx, a in enumerate(actions):
                    day = (t_idx // 2) + 1
                    win_action_by_day.setdefault(day, []).append(a)
            elif outcome and "ROC" in outcome:
                roc_wins += 1

        # 若無勝利，fallback 前 25%
        if pla_wins == 0:
            cutoff = max(1, int(len(all_episodes) * 0.25))
            top_ep = sorted(all_episodes, key=lambda x: x[0], reverse=True)[:cutoff]
            for _, ep_actions in top_ep:
                for t_idx, a in enumerate(ep_actions):
                    day = (t_idx // 2) + 1
                    win_action_by_day.setdefault(day, []).append(a)

        best = _best_actions(win_action_by_day, SimulationEngine.PLA_ACTIONS)
        return {
            "training_side": "PLA",
            "pla_win_rate":  round(pla_wins / self.n_episodes_per_round, 3),
            "roc_win_rate":  round(roc_wins / self.n_episodes_per_round, 3),
            "pla_wins":      pla_wins,
            "roc_wins":      roc_wins,
            "best_action_per_day": best,
        }

    # ── 訓練 ROC（PLA 使用凍結 policy）──────────────────────────────────────
    def _train_roc_round(
        self,
        frozen_pla: PLAPolicy,
        temperature_start: float,
    ) -> dict:
        """訓練 ROC policy 一輪，PLA 使用凍結 policy greedy。"""
        pla_wins = roc_wins = 0
        all_rewards: list[float] = []
        win_action_by_day: dict[int, list[int]] = {}
        all_episodes: list[tuple[float, list[int]]] = []

        for ep in range(self.n_episodes_per_round):
            temperature = max(0.3, temperature_start - ep / (self.n_episodes_per_round * 0.6))
            ep_seed = random.randint(0, 2**31)
            engine  = SimulationEngine(scenario=self.scenario, seed=ep_seed)

            states, actions, rewards = [], [], []
            done = False
            info = {}

            while not done:
                obs = engine._get_observation()
                s   = obs_to_vec(obs)
                roc_a = self.roc_policy.sample(s, temperature)
                pla_a = frozen_pla.greedy(s)

                _, _, roc_reward, done, info = engine.step_both(pla_a, roc_a)

                states.append(s)
                actions.append(roc_a)
                rewards.append(roc_reward)

            returns = self._compute_returns(rewards)
            self.roc_policy.update(states, actions, returns, lr=self.lr)

            total_r = sum(rewards)
            all_rewards.append(total_r)
            all_episodes.append((total_r, actions[:]))

            outcome = info.get("outcome", "")
            if outcome and "ROC" in outcome:
                roc_wins += 1
                for t_idx, a in enumerate(actions):
                    day = (t_idx // 2) + 1
                    win_action_by_day.setdefault(day, []).append(a)
            elif outcome and "PLA" in outcome:
                pla_wins += 1

        if roc_wins == 0:
            cutoff = max(1, int(len(all_episodes) * 0.25))
            top_ep = sorted(all_episodes, key=lambda x: x[0], reverse=True)[:cutoff]
            for _, ep_actions in top_ep:
                for t_idx, a in enumerate(ep_actions):
                    day = (t_idx // 2) + 1
                    win_action_by_day.setdefault(day, []).append(a)

        best = _best_actions(win_action_by_day, SimulationEngine.ROC_ACTIONS)
        return {
            "training_side": "ROC",
            "pla_win_rate":  round(pla_wins / self.n_episodes_per_round, 3),
            "roc_win_rate":  round(roc_wins / self.n_episodes_per_round, 3),
            "pla_wins":      pla_wins,
            "roc_wins":      roc_wins,
            "best_action_per_day": best,
        }

    # ── 主訓練流程 ────────────────────────────────────────────────────────────
    def train(self) -> dict:
        """執行 n_rounds 輪交替訓練，回傳完整結果。"""
        rounds_result: list[dict] = []
        frozen_pla: Optional[PLAPolicy] = None
        frozen_roc: Optional[PLAPolicy] = None

        for round_idx in range(self.n_rounds):
            round_num = round_idx + 1
            # 奇數輪訓練 PLA，偶數輪訓練 ROC
            temperature_start = max(0.4, 1.0 - round_idx * 0.15)

            if round_idx % 2 == 0:
                # 訓練 PLA
                result = self._train_pla_round(frozen_roc, temperature_start)
                frozen_pla = copy.deepcopy(self.pla_policy)
            else:
                # 訓練 ROC
                result = self._train_roc_round(frozen_pla, temperature_start)
                frozen_roc = copy.deepcopy(self.roc_policy)

            result["round"] = round_num
            rounds_result.append(result)

        # ── 收斂判斷 ──────────────────────────────────────────────────────────
        # 比較最後兩輪同方的勝率差異 < 5% → 視為收斂
        converged = False
        if self.n_rounds >= 3:
            pla_rounds = [r for r in rounds_result if r["training_side"] == "PLA"]
            roc_rounds = [r for r in rounds_result if r["training_side"] == "ROC"]
            pla_conv = (
                len(pla_rounds) >= 2
                and abs(pla_rounds[-1]["pla_win_rate"] - pla_rounds[-2]["pla_win_rate"]) < 0.05
            )
            roc_conv = (
                len(roc_rounds) >= 2
                and abs(roc_rounds[-1]["roc_win_rate"] - roc_rounds[-2]["roc_win_rate"]) < 0.05
            )
            converged = pla_conv and roc_conv

        # 最終策略取最後一輪各方的 best_action_per_day
        last_pla = next(
            (r for r in reversed(rounds_result) if r["training_side"] == "PLA"), None
        )
        last_roc = next(
            (r for r in reversed(rounds_result) if r["training_side"] == "ROC"), None
        )

        return {
            "n_rounds":              self.n_rounds,
            "n_episodes_per_round":  self.n_episodes_per_round,
            "rounds":                rounds_result,
            "converged":             converged,
            "final_pla_strategy":    last_pla["best_action_per_day"] if last_pla else [],
            "final_roc_strategy":    last_roc["best_action_per_day"] if last_roc else [],
            "final_pla_win_rate":    rounds_result[-1]["pla_win_rate"],
            "final_roc_win_rate":    rounds_result[-1]["roc_win_rate"],
        }


# ── 工具函式 ──────────────────────────────────────────────────────────────────
def _best_actions(
    action_by_day: dict[int, list[int]],
    action_dict: dict,
) -> list[dict]:
    result = []
    for day in sorted(action_by_day.keys())[:14]:
        counts: dict[int, int] = {}
        for a in action_by_day[day]:
            counts[a] = counts.get(a, 0) + 1
        if not counts:
            continue
        top = max(counts, key=counts.get)
        total = sum(counts.values())
        result.append({
            "day":         day,
            "action_id":   top,
            "action_name": action_dict.get(top, {}).get("name", str(top)),
            "frequency":   round(counts[top] / total, 2),
        })
    return result
