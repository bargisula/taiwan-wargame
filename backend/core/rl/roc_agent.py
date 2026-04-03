"""ROC RL Agent — REINFORCE (Policy Gradient)

模式A：ROC agent vs PLA 規則
目標：讓 AI 學出對付 PLA 固定規則的最優 ROC 防禦指揮決策。

無勝利 Fallback：
  若所有場次 ROC 皆未勝利，改用「累計 reward 前 25% 場次」的決策分布，
  代表「雖然輸了，但這些場次表現最好的打法」，仍有參考價值。
"""
from __future__ import annotations

import random

import numpy as np

from backend.core.simulation_engine import SimulationEngine
from backend.data.models.scenario import Scenario
from backend.core.rl.pla_agent import PLAPolicy, obs_to_vec

N_ACTIONS = 15


class ROCTrainer:
    """ROC REINFORCE 訓練迴圈。每個 episode = 一場完整模擬。"""

    def __init__(self, scenario: Scenario, n_episodes: int = 200,
                 gamma: float = 0.95, lr: float = 0.02, seed: int = 42):
        self.scenario     = scenario
        self.n_episodes   = n_episodes
        self.gamma        = gamma
        self.lr           = lr
        self.seed         = seed
        self.policy       = PLAPolicy(seed=seed)

    def _run_episode(self, temperature: float = 1.0):
        ep_seed = random.randint(0, 2**31)
        engine  = SimulationEngine(scenario=self.scenario, seed=ep_seed)

        states, actions, rewards = [], [], []
        done = False
        info = {}

        while not done:
            obs  = engine._get_observation()
            s    = obs_to_vec(obs)
            a    = self.policy.sample(s, temperature)
            _, reward, done, info = engine.step_roc(a)
            states.append(s)
            actions.append(a)
            rewards.append(reward)

        return states, actions, rewards, info

    def _compute_returns(self, rewards: list) -> list:
        G, returns = 0.0, []
        for r in reversed(rewards):
            G = r + self.gamma * G
            returns.insert(0, G)
        arr = np.array(returns, dtype=np.float32)
        if arr.std() > 1e-8:
            arr = (arr - arr.mean()) / arr.std()
        return arr.tolist()

    @staticmethod
    def _build_action_stats(
        action_by_day: dict[int, list[int]],
        action_cls: dict,
    ) -> tuple[list[dict], list[dict]]:
        """從 action_by_day 統計每天最佳決策與全局使用率。"""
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
                "action_name": action_cls[top_action]["name"],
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
                    "action_name": action_cls[a]["name"],
                    "usage_rate":  round(freq.get(a, 0) / total_acts, 3),
                    "count":       freq.get(a, 0),
                }
                for a in range(N_ACTIONS)
            ],
            key=lambda x: x["usage_rate"],
            reverse=True,
        )
        return best_action_per_day, action_importance

    def train(self) -> dict:
        episode_rewards: list[float] = []
        roc_wins = 0
        pla_wins = 0

        # 勝利場次的 action 分布
        win_action_by_day:  dict[int, list[int]] = {}
        # 所有場次的 (total_reward, actions_by_turn)
        all_episodes: list[tuple[float, list[int]]] = []

        n_turns_per_day = 2

        for ep in range(self.n_episodes):
            temperature = max(0.3, 1.0 - ep / (self.n_episodes * 0.6))
            states, actions, rewards, info = self._run_episode(temperature)
            returns = self._compute_returns(rewards)
            self.policy.update(states, actions, returns, lr=self.lr)

            total_r = sum(rewards)
            episode_rewards.append(total_r)
            all_episodes.append((total_r, actions[:]))   # 記錄每場的 action 序列

            outcome = info.get("outcome", "")
            if outcome and "ROC" in outcome:
                roc_wins += 1
                for t_idx, a in enumerate(actions):
                    day = (t_idx // n_turns_per_day) + 1
                    win_action_by_day.setdefault(day, []).append(a)
            elif outcome and "PLA" in outcome:
                pla_wins += 1

        # ── 決定用哪批資料統計 ────────────────────────────────────────────────
        if roc_wins > 0:
            # 有勝利：用勝利場次
            action_by_day = win_action_by_day
            data_source   = "wins"
            data_label    = f"統計來源：ROC 勝利場次（共 {roc_wins} 場）"
        else:
            # 無勝利：用累計 reward 前 25% 場次（表現最好的輸法）
            cutoff = max(1, int(len(all_episodes) * 0.25))
            top_episodes = sorted(all_episodes, key=lambda x: x[0], reverse=True)[:cutoff]
            fallback_by_day: dict[int, list[int]] = {}
            for _, ep_actions in top_episodes:
                for t_idx, a in enumerate(ep_actions):
                    day = (t_idx // n_turns_per_day) + 1
                    fallback_by_day.setdefault(day, []).append(a)
            action_by_day = fallback_by_day
            data_source   = "top_episodes"
            data_label    = (
                f"ROC 在 {self.n_episodes} 場中全數落敗。"
                f"以下統計來源：累計 reward 前 25%（{cutoff} 場）的決策分布，"
                f"代表「雖然輸了、但表現相對較佳」的打法，仍可作為改善方向的參考。"
            )

        best_action_per_day, action_importance = self._build_action_stats(
            action_by_day, SimulationEngine.ROC_ACTIONS
        )

        # 移動平均勝率
        window = 20
        win_rate_curve = []
        for i in range(0, self.n_episodes, window):
            chunk = episode_rewards[i: i + window]
            roc_chunk = sum(1 for r in chunk if r > 5.0)
            win_rate_curve.append(round(roc_chunk / len(chunk), 2))

        return {
            "n_episodes":          self.n_episodes,
            "roc_wins":            roc_wins,
            "pla_wins":            pla_wins,
            "other":               self.n_episodes - roc_wins - pla_wins,
            "roc_win_rate":        round(roc_wins / self.n_episodes, 3),
            "best_action_per_day": best_action_per_day,
            "action_importance":   action_importance,
            "win_rate_curve":      win_rate_curve,
            "data_source":         data_source,
            "data_label":          data_label,
        }
