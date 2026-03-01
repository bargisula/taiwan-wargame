import time
from copy import deepcopy
from backend.core.analysis.mc_adapter import MCRunner as MockMC

class CounterfactualAnalyzer:
    """反事實分析模組：比較「如果...會怎樣」的場景。"""

    def _set_nested_value(self, dic, path, value):
        """處理 dot notation 路徑設值 (例如: a.b.c)"""
        keys = path.split('.')
        for key in keys[:-1]:
            dic = dic.setdefault(key, {})
        dic[keys[-1]] = value

    def _extract_summary_stats(self, mc_result):
        """從 MC 結果中提取摘要格式"""
        stats = mc_result["stats"]
        return {
            "roc_win_rate": stats["win_rates"]["ROC_WIN"]["rate"],
            "roc_win_ci_95": stats["win_rates"]["ROC_WIN"].get("ci_95", [0, 0]),
            "pla_win_rate": stats["win_rates"]["PLA_WIN"]["rate"],
            "stalemate_rate": stats["win_rates"]["STALEMATE"]["rate"],
            "avg_survival_days": stats["survival_days"]["mean"],
            "end_reasons": {k: v["percentage"] for k, v in stats["end_reasons"].items()}
        }

    def run(self,
            scenario_dict: dict,
            modifications: list,
            mc_runs: int = 100,
            seed: int = 42) -> dict:
        """
        對基礎情境與多組修改進行比較。
        """
        start_time = time.time()
        
        # 1. 執行 Baseline
        baseline_raw = MockMC.run(scenario_dict, num_runs=mc_runs, seed=seed)
        baseline_data = self._extract_summary_stats(baseline_raw)
        baseline_data["scenario_id"] = scenario_dict.get("scenario_id", "baseline")
        
        # 2. 執行反事實情境
        counterfactuals = []
        ranking_list = []
        
        for mod in modifications:
            name = mod["name"]
            changes = mod["changes"]
            
            # 應用修改
            cf_scenario = deepcopy(scenario_dict)
            for path, val in changes.items():
                self._set_nested_value(cf_scenario, path, val)
            
            # 執行 MC (使用相同隨機種子以消除隨機誤差)
            cf_raw = MockMC.run(cf_scenario, num_runs=mc_runs, seed=seed)
            cf_res = self._extract_summary_stats(cf_raw)
            
            # 計算差異 (Delta)
            roc_change = cf_res["roc_win_rate"] - baseline_data["roc_win_rate"]
            
            # 顯著性檢查：變化量絕對值 > 基線 CI 寬度 (規格定義)
            ci_width = baseline_data["roc_win_ci_95"][1] - baseline_data["roc_win_ci_95"][0]
            is_sig = abs(roc_change) > ci_width

            cf_entry = {
                "name": name,
                "changes": changes,
                "results": cf_res,
                "delta": {
                    "roc_win_rate_change": round(roc_change, 1),
                    "pla_win_rate_change": round(cf_res["pla_win_rate"] - baseline_data["pla_win_rate"], 1),
                    "survival_days_change": round(cf_res["avg_survival_days"] - baseline_data["avg_survival_days"], 1),
                    "is_significant": is_sig
                }
            }
            counterfactuals.append(cf_entry)
            
            # 準備排序用的列表
            ranking_list.append({
                "name": name,
                "roc_win_rate_change": round(roc_change, 1)
            })

        # 按影響力大小 (絕對值) 排序
        ranking_list.sort(key=lambda x: abs(x["roc_win_rate_change"]), reverse=True)

        return {
            "analysis_type": "counterfactual",
            "mc_runs": mc_runs,
            "seed": seed,
            "elapsed_seconds": round(time.time() - start_time, 3),
            "baseline": baseline_data,
            "counterfactuals": counterfactuals,
            "ranking": ranking_list
        }