import numpy as np
import time
from copy import deepcopy
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from backend.core.analysis.mc_adapter import MCRunner as MockMC

class MLAnalyzer:
    """
    軍事模擬機器學習分析模組
    功能：
    1. 失敗模式聚類 (K-Means)
    2. 關鍵因素分析 (Random Forest)
    """

    PARAM_LIST = [
        "roc_preparation.mine_density",
        "roc_preparation.ammo_stockpile_days",
        "roc_preparation.fuel_reserve_days",
        "roc_preparation.intelligence.quality",
        "pla_initial.intelligence.quality",
        "events.typhoon_probability"
    ]

    def _set_nested_value(self, dic, path, value):
        keys = path.split('.')
        for key in keys[:-1]:
            dic = dic.setdefault(key, {})
        dic[keys[-1]] = value

    def analyze_failure_modes(self, mc_result: dict, k: int = 3):
        """
        對 PLA 獲勝的模擬進行聚類，找出 ROC 失敗的典型模式。
        """
        # 1. 篩選 PLA 獲勝的樣本
        failure_runs = [r for r in mc_result["runs"] if r["outcome"] == "PLA_WIN"]
        if len(failure_runs) < k:
            return []

        # 2. 準備特徵向量 [存活天數, ROC殘餘兵力, PLA殘餘兵力]
        features = np.array([
            [r["survival_days"], r["roc_total_strength"], r["pla_total_strength"]]
            for r in failure_runs
        ])

        # 3. 數據標準化 (重要：天數 0-30 與兵力 0-1 需統一量綱)
        scaler = StandardScaler()
        features_scaled = scaler.fit_transform(features)

        # 4. 執行 K-Means
        kmeans = KMeans(n_clusters=k, init='k-means++', n_init=10, random_state=42)
        labels = kmeans.fit_predict(features_scaled)
        
        # 5. 計算各類中心點 (原數據空間)
        centroids = scaler.inverse_transform(kmeans.cluster_centers_)
        
        clusters = []
        for i in range(k):
            cluster_samples = [failure_runs[j] for j in range(len(labels)) if labels[j] == i]
            size = len(cluster_samples)
            
            # 根據中心點特徵自動命名標籤
            c = centroids[i]
            if c[0] < 10: label = "快速突破潰敗"
            elif c[1] < 0.1: label = "兵力消耗殆盡"
            else: label = "防禦體系瓦解"

            clusters.append({
                "cluster_id": i,
                "pattern_name": label,
                "size": size,
                "percentage": round((size / len(failure_runs)) * 100, 1),
                "centroid": {
                    "survival_days": round(float(c[0]), 1),
                    "roc_total_strength": round(float(c[1]), 3),
                    "pla_total_strength": round(float(c[2]), 3)
                }
            })
        return clusters

    def analyze_feature_importance(self, scenario_dict: dict, n_samples: int = 20, mc_runs_per_sample: int = 50):
        """
        透過隨機擾動參數，利用隨機森林評估各參數對 ROC 勝率的影響力。
        """
        X = []
        y = []

        # 1. 數據採樣：生成多組隨機參數組合
        for i in range(n_samples):
            current_scenario = deepcopy(scenario_dict)
            row_x = []
            
            # 對每個參數進行隨機擾動
            for path in self.PARAM_LIST:
                # 這裡假設參數範圍：density(0-100), days(0-100), quality/prob(0-1)
                if "density" in path or "days" in path:
                    val = int(np.random.uniform(0, 100))
                else:
                    val = round(float(np.random.uniform(0, 1)), 2)
                
                self._set_nested_value(current_scenario, path, val)
                row_x.append(val)
            
            # 執行 MC 取得該組合下的勝率
            res = MockMC.run(current_scenario, num_runs=mc_runs_per_sample, seed=42+i)
            win_rate = res["stats"]["win_rates"]["ROC_WIN"]["rate"]
            
            X.append(row_x)
            y.append(win_rate)

        # 2. 訓練隨機森林
        rf = RandomForestRegressor(n_estimators=100, random_state=42)
        rf.fit(X, y)

        # 3. 提取重要性
        importances = rf.feature_importances_
        
        rankings = []
        for idx, score in enumerate(importances):
            rankings.append({
                "param_path": self.PARAM_LIST[idx],
                "importance_score": round(float(score), 4),
                "impact_direction": "positive" # 簡化判斷，進階版可加入相關係數判定方向
            })
        
        # 按得分排序
        rankings.sort(key=lambda x: x["importance_score"], reverse=True)
        return rankings

    def run_full_ml_analysis(self, scenario_dict: dict, mc_result: dict):
        """
        一鍵執行完整 ML 分析並輸出資料庫相容 JSON。
        """
        start_time = time.time()
        
        clusters = self.analyze_failure_modes(mc_result)
        rankings = self.analyze_feature_importance(scenario_dict)

        return {
            "analysis_metadata": {
                "timestamp": int(time.time()),
                "algorithm_version": "v1.0-sklearn",
                "sample_size": len(mc_result["runs"])
            },
            "failure_clusters": clusters,
            "influence_rankings": rankings,
            "elapsed_seconds": round(time.time() - start_time, 2)
        }