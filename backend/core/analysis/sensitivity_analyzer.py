import math
import time
from copy import deepcopy
from backend.core.analysis.mc_adapter import MCRunner as MockMC

class SensitivityAnalyzer:
    """單一參數敏感度分析模組。"""

    PARAM_NAMES = {
        "roc_preparation.mine_density": "佈雷密度",
        "roc_preparation.ammo_stockpile_days": "彈藥庫存天數",
        "roc_preparation.fuel_reserve_days": "燃料儲備天數",
        "roc_preparation.intelligence.quality": "ROC情報品質",
        "pla_initial.intelligence.quality": "PLA情報品質",
        "events.typhoon_probability": "颱風機率",
    }

    def _set_nested_value(self, dic, path, value):
        """處理 dot notation 路徑設值 (例如: a.b.c)"""
        keys = path.split('.')
        for key in keys[:-1]:
            dic = dic.setdefault(key, {})
        dic[keys[-1]] = value

    def _get_nested_value(self, dic, path):
        """處理 dot notation 路徑取值"""
        keys = path.split('.')
        for key in keys:
            dic = dic.get(key)
            if dic is None: break
        return dic

    def _calculate_correlation(self, x, y):
        """計算 Pearson 相關係數"""
        n = len(x)
        if n < 2: return 0
        mu_x = sum(x) / n
        mu_y = sum(y) / n
        
        ss_xx = sum((xi - mu_x) ** 2 for xi in x)
        ss_yy = sum((yi - mu_y) ** 2 for yi in y)
        ss_xy = sum((xi - mu_x) * (yi - mu_y) for xi, yi in zip(x, y))
        
        if ss_xx == 0 or ss_yy == 0: return 0
        return round(ss_xy / math.sqrt(ss_xx * ss_yy), 4)

    def run(self,
            scenario_dict: dict,
            param_path: str,
            param_values: list,
            mc_runs_per_point: int = 50,
            seed: int = 42) -> dict:
        """
        執行單一參數掃描。
        """
        start_time = time.time()
        points = []
        base_value = self._get_nested_value(scenario_dict, param_path)
        
        # 逐一執行參數掃描
        for i, val in enumerate(param_values):
            # 建立獨立副本並修改參數
            current_scenario = deepcopy(scenario_dict)
            self._set_nested_value(current_scenario, param_path, val)
            
            # 跑 MC (seed 隨 index 遞增以確保結果穩定且可重現)
            result = MockMC.run(current_scenario, num_runs=mc_runs_per_point, seed=seed + i)
            stats = result["stats"]
            
            # 收集結果點
            points.append({
                "param_value": val,
                "roc_win_rate": stats["win_rates"]["ROC_WIN"]["rate"],
                "roc_win_ci_95": stats["win_rates"]["ROC_WIN"].get("ci_95", [0, 0]),
                "pla_win_rate": stats["win_rates"]["PLA_WIN"]["rate"],
                "stalemate_rate": stats["win_rates"]["STALEMATE"]["rate"],
                "avg_survival_days": stats["survival_days"]["mean"],
                "avg_survival_std": stats["survival_days"]["std"],
            })

        # --- 額外分析 Summary ---
        roc_rates = [p["roc_win_rate"] for p in points]
        
        # 1. 轉折點 (勝率變化最大的 param_value)
        inflection_val = None
        if len(points) >= 2:
            max_diff = -1
            inflection_idx = 0
            for i in range(len(roc_rates) - 1):
                diff = abs(roc_rates[i+1] - roc_rates[i])
                if diff > max_diff:
                    max_diff = diff
                    inflection_idx = i
            inflection_val = points[inflection_idx]["param_value"]

        # 2. 達到 50% 勝率的最小值
        min_for_50 = next((p["param_value"] for p in points if p["roc_win_rate"] >= 50.0), None)

        # 3. 相關係數
        corr = self._calculate_correlation(param_values, roc_rates)

        return {
            "analysis_type": "sensitivity",
            "param_path": param_path,
            "param_name": self.PARAM_NAMES.get(param_path, param_path),
            "base_value": base_value,
            "mc_runs_per_point": mc_runs_per_point,
            "total_simulations": len(param_values) * mc_runs_per_point,
            "elapsed_seconds": round(time.time() - start_time, 3),
            "points": points,
            "summary": {
                "inflection_point": inflection_val,
                "min_for_50pct_win": min_for_50,
                "correlation": corr,
                "max_roc_rate": max(roc_rates) if roc_rates else 0,
                "min_roc_rate": min(roc_rates) if roc_rates else 0,
            }
        }