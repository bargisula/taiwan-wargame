"""PLA RL Agent — REINFORCE (Policy Gradient) with linear softmax policy.

模式B：PLA agent vs ROC 規則
目標：讓 AI 找出對付現有 ROC 規則策略的最優 PLA 指揮決策，揭露 ROC 的防禦漏洞。

不需要 PyTorch / TensorFlow，只用 numpy。
"""
from __future__ import annotations

import copy
import json
import random
from pathlib import Path
from typing import Optional

import numpy as np

from backend.core.simulation_engine import SimulationEngine
from backend.data.models.scenario import Scenario

# ── 狀態特徵定義（順序固定，用於歸一化）────────────────────────────────────
OBS_KEYS = [
    "turn", "day",
    "roc_air_defense", "roc_naval", "roc_ground", "roc_artillery",
    "pla_naval_count", "pla_transport_count",
    "beachhead", "pla_ammo_avg",
]
OBS_MAX = np.array([
    60.0, 30.0,        # turn, day
    3.0,  5.0, 8.0, 3.0,  # roc strengths
    12.0, 8.0,         # pla counts
    1.0,  1.0,         # beachhead, ammo
], dtype=np.float32)

N_OBS     = len(OBS_KEYS)
N_ACTIONS = 15


def obs_to_vec(obs: dict) -> np.ndarray:
    """將觀測 dict 轉為正規化 numpy 向量 (N_OBS,)。"""
    vec = np.array([obs.get(k, 0.0) for k in OBS_KEYS], dtype=np.float32)
    return np.clip(vec / (OBS_MAX + 1e-8), 0.0, 1.0)


class PLAPolicy:
    """線性 softmax 策略：π(a|s) = softmax(W @ s + b)。"""

    def __init__(self, seed: int = 42):
        rng = np.random.default_rng(seed)
        self.W = rng.normal(0, 0.1, (N_ACTIONS, N_OBS)).astype(np.float32)
        self.b = np.zeros(N_ACTIONS, dtype=np.float32)

    def logits(self, s: np.ndarray) -> np.ndarray:
        return self.W @ s + self.b

    def probs(self, s: np.ndarray, temperature: float = 1.0) -> np.ndarray:
        lg = self.logits(s) / max(temperature, 0.05)
        lg -= lg.max()
        p = np.exp(lg)
        return p / p.sum()

    def sample(self, s: np.ndarray, temperature: float = 1.0) -> int:
        p = self.probs(s, temperature)
        return int(np.random.choice(N_ACTIONS, p=p))

    def greedy(self, s: np.ndarray) -> int:
        return int(np.argmax(self.logits(s)))

    def update(self, states: list, actions: list, returns: list, lr: float = 0.01):
        """REINFORCE 更新：梯度上升 E[G_t * log π(a|s)]。"""
        for s, a, G in zip(states, actions, returns):
            p = self.probs(s)
            # ∇ log π(a|s) = e_a - p  （softmax 的 log-grad）
            grad_log = -p.copy()
            grad_log[a] += 1.0
            self.W += lr * G * np.outer(grad_log, s)
            self.b += lr * G * grad_log

    def to_dict(self) -> dict:
        return {"W": self.W.tolist(), "b": self.b.tolist()}

    @classmethod
    def from_dict(cls, d: dict) -> "PLAPolicy":
        p = cls.__new__(cls)
        p.W = np.array(d["W"], dtype=np.float32)
        p.b = np.array(d["b"], dtype=np.float32)
        return p


class PLATrainer:
    """訓練迴圈。每個 episode = 一場完整模擬（直到終局）。"""

    def __init__(self, scenario: Scenario, n_episodes: int = 200,
                 gamma: float = 0.95, lr: float = 0.02, seed: int = 0):
        self.scenario     = scenario
        self.n_episodes   = n_episodes
        self.gamma        = gamma
        self.lr           = lr
        self.seed         = seed
        self.policy       = PLAPolicy(seed=seed)

    # ── 單場模擬 ─────────────────────────────────────────────────────────────
    def _run_episode(self, temperature: float = 1.0) -> tuple[list, list, list, dict]:
        """跑一場模擬，回傳 (states, actions, rewards, info)。"""
        # 每場使用不同隨機種子，讓訓練更穩健
        ep_seed = random.randint(0, 2**31)
        engine  = SimulationEngine(scenario=self.scenario, seed=ep_seed)

        states, actions, rewards = [], [], []
        done = False
        info = {}

        while not done:
            obs  = engine._get_observation()
            s    = obs_to_vec(obs)
            a    = self.policy.sample(s, temperature)

            _, reward, done, info = engine.step(a)

            states.append(s)
            actions.append(a)
            rewards.append(reward)

        return states, actions, rewards, info

    # ── 計算折扣回報 ──────────────────────────────────────────────────────────
    def _compute_returns(self, rewards: list) -> list:
        G, returns = 0.0, []
        for r in reversed(rewards):
            G = r + self.gamma * G
            returns.insert(0, G)
        # 標準化
        arr = np.array(returns, dtype=np.float32)
        if arr.std() > 1e-8:
            arr = (arr - arr.mean()) / arr.std()
        return arr.tolist()

    # ── 主訓練流程 ────────────────────────────────────────────────────────────
    def train(self) -> dict:
        """訓練並回傳結果摘要。"""
        episode_rewards: list[float] = []
        pla_wins  = 0
        roc_wins  = 0
        n_turns_per_day = 2

        win_action_by_day: dict[int, list[int]] = {}
        all_episodes: list[tuple[float, list[int]]] = []

        for ep in range(self.n_episodes):
            temperature = max(0.3, 1.0 - ep / (self.n_episodes * 0.6))
            states, actions, rewards, info = self._run_episode(temperature)
            returns = self._compute_returns(rewards)
            self.policy.update(states, actions, returns, lr=self.lr)

            total_r = sum(rewards)
            episode_rewards.append(total_r)
            all_episodes.append((total_r, actions[:]))

            outcome = info.get("outcome", "")
            if outcome and "PLA" in outcome:
                pla_wins += 1
                for t_idx, a in enumerate(actions):
                    day = (t_idx // n_turns_per_day) + 1
                    win_action_by_day.setdefault(day, []).append(a)
            elif outcome and "ROC" in outcome:
                roc_wins += 1

        # ── 決定統計來源 ──────────────────────────────────────────────────────
        if pla_wins > 0:
            action_by_day = win_action_by_day
            data_source   = "wins"
            data_label    = f"統計來源：PLA 勝利場次（共 {pla_wins} 場）"
        else:
            cutoff = max(1, int(len(all_episodes) * 0.25))
            top_ep = sorted(all_episodes, key=lambda x: x[0], reverse=True)[:cutoff]
            fallback: dict[int, list[int]] = {}
            for _, ep_actions in top_ep:
                for t_idx, a in enumerate(ep_actions):
                    day = (t_idx // n_turns_per_day) + 1
                    fallback.setdefault(day, []).append(a)
            action_by_day = fallback
            data_source   = "top_episodes"
            data_label    = (
                f"PLA 在 {self.n_episodes} 場中全數落敗。"
                f"以下統計來源：累計 reward 前 25%（{cutoff} 場）的決策分布。"
            )

        # ── 統計最終策略 ──────────────────────────────────────────────────────
        best_action_per_day: list[dict] = []
        for day in sorted(action_by_day.keys())[:14]:
            counts: dict[int, int] = {}
            for a in action_by_day[day]:
                counts[a] = counts.get(a, 0) + 1
            top_action = max(counts, key=counts.get)
            total      = sum(counts.values())
            best_action_per_day.append({
                "day":         day,
                "action_id":   top_action,
                "action_name": SimulationEngine.PLA_ACTIONS[top_action]["name"],
                "frequency":   round(counts[top_action] / total, 2),
                "count":       counts[top_action],
            })

        all_acts: list[int] = [a for acts in action_by_day.values() for a in acts]
        freq: dict[int, int] = {}
        for a in all_acts:
            freq[a] = freq.get(a, 0) + 1
        total_acts = max(1, len(all_acts))
        action_importance = sorted(
            [
                {
                    "action_id":   a,
                    "action_name": SimulationEngine.PLA_ACTIONS[a]["name"],
                    "usage_rate":  round(freq.get(a, 0) / total_acts, 3),
                    "count":       freq.get(a, 0),
                }
                for a in range(N_ACTIONS)
            ],
            key=lambda x: x["usage_rate"],
            reverse=True,
        )

        window = 20
        win_rate_curve = []
        for i in range(0, self.n_episodes, window):
            chunk = episode_rewards[i: i + window]
            win_rate_curve.append(round(sum(1 for r in chunk if r > 5.0) / len(chunk), 2))

        return {
            "n_episodes":          self.n_episodes,
            "pla_wins":            pla_wins,
            "roc_wins":            roc_wins,
            "other":               self.n_episodes - pla_wins - roc_wins,
            "pla_win_rate":        round(pla_wins / self.n_episodes, 3),
            "best_action_per_day": best_action_per_day,
            "action_importance":   action_importance,
            "win_rate_curve":      win_rate_curve,
            "data_source":         data_source,
            "data_label":          data_label,
            "policy":              self.policy.to_dict(),
        }
